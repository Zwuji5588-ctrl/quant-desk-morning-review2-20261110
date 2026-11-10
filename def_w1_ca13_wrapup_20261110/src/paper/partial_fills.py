"""Partial-fill lifecycle helpers (WP-P).

An order tracks requested_qty, filled_qty (cumulative) and remaining_qty
(= requested - filled). PARTIALLY_FILLED is a working state: the remainder
may receive later fill events, a cancel, or a reject. Replay of a fill
is keyed by fill_event_id and never re-applies cash or positions.

SQLite is authoritative. JSONL remains an outbox-backed sidecar and is
not claimed to share one atomic disk transaction with the database.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Optional

from paper.idempotency import FILLED, PARTIALLY_FILLED, cols_of, table_names, _utc


class FillOversizeError(ValueError):
    """A fill event would exceed the order's remaining quantity."""

    error_type = "FillOversizeError"


class FillReplayConflict(ValueError):
    """Same fill_event_id submitted with different quantity or price."""

    error_type = "FillReplayConflict"


class OrderNotCancellable(ValueError):
    """Cancel refused because the order may already have an unknown venue fill."""

    error_type = "OrderNotCancellable"


def qty_state(order: dict[str, Any]) -> tuple[float, float, float]:
    requested = order.get("requested_qty")
    if requested is None:
        requested = order.get("qty") or 0
    requested = float(requested)
    filled = float(order.get("filled_qty") or 0)
    remaining = max(0.0, requested - filled)
    return requested, filled, remaining


def make_fill_event_id(order: dict[str, Any], fill_seq: int, explicit: Optional[str] = None) -> str:
    if explicit is not None:
        text = str(explicit).strip()
        if not text:
            raise ValueError("fill_event_id must be non-empty")
        return text
    key = order.get("idempotency_key") or f"oid:{order.get('id')}"
    aid = order.get("account_id") or "_"
    market = order.get("market") or "_"
    return f"FEVT:{market}:{aid}:{key}:{int(fill_seq)}"


def enrich_order(order: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not order:
        return order
    out = dict(order)
    requested, filled, remaining = qty_state(out)
    out["requested_qty"] = requested
    out["filled_qty"] = filled
    out["remaining_qty"] = remaining
    return out


def _add_column(conn: sqlite3.Connection, table: str, name: str, decl: str, result: dict[str, Any]) -> None:
    if name in cols_of(conn, table):
        return
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
        result["added"].append(f"{table}.{name}")
    except sqlite3.OperationalError as exc:
        if "duplicate column" not in str(exc).lower():
            raise


def migrate_partial_fills(conn: sqlite3.Connection) -> dict[str, Any]:
    """Additive columns/indexes. Does not rewrite historical economics. Re-entrant.

    DEF-W1 (t44ua8): the official desk.sqlite (path, hardlink alias, official -wal/-shm, uncertain identity,
    latched startup failure) is refused via account_isolation.refuse_official_db before any statement of
    this function (one PRAGMA database_list + file-system metadata; fails closed). Deliberately no
    caller-transaction rule here: the order entries call this inside their own BEGIN IMMEDIATE
    (e.g. _persist_new_fill), where it joins that transaction and does not commit it.
    Imported lazily (account_isolation imports paper.idempotency, which this module also imports).
    """
    from paper.account_isolation import refuse_official_db

    refuse_official_db(conn)
    result: dict[str, Any] = {"status": "ok", "added": []}
    names = table_names(conn)
    if "paper_orders" not in names:
        result["status"] = "skipped"
        return result
    started = False
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
        started = True
    try:
        _add_column(conn, "paper_orders", "remaining_qty", "REAL", result)
        if "remaining_qty" in cols_of(conn, "paper_orders"):
            conn.execute(
                """UPDATE paper_orders
                   SET remaining_qty = MAX(0.0,
                       COALESCE(requested_qty, qty, 0) - COALESCE(filled_qty, 0))
                   WHERE remaining_qty IS NULL"""
            )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS paper_fills (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               order_id INTEGER NOT NULL,
               fill_seq INTEGER NOT NULL,
               qty REAL NOT NULL,
               price REAL NOT NULL,
               fee REAL NOT NULL,
               spread_cost REAL NOT NULL,
               slippage_cost REAL NOT NULL,
               cash_applied INTEGER NOT NULL DEFAULT 0,
               created_at_utc TEXT NOT NULL,
               fill_hash TEXT NOT NULL,
               fill_event_id TEXT,
               UNIQUE(order_id, fill_seq),
               UNIQUE(fill_hash)
           )"""
        )
        _add_column(conn, "paper_fills", "fill_event_id", "TEXT", result)
        conn.execute(
            """UPDATE paper_fills
               SET fill_event_id = 'FEVT:' || order_id || ':' || fill_seq
               WHERE fill_event_id IS NULL OR trim(fill_event_id) = ''"""
        )
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS uq_paper_fills_event_id
               ON paper_fills(fill_event_id)"""
        )
        if started:
            conn.commit()
    except Exception:
        if started and conn.in_transaction:
            conn.rollback()
        raise
    result["migrated_at_utc"] = _utc()
    return result


def lookup_fill_event(conn: sqlite3.Connection, fill_event_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM paper_fills WHERE fill_event_id=?", (fill_event_id,)
    ).fetchone()
    return dict(row) if row else None


def fills_sum(conn: sqlite3.Connection, order_id: int) -> float:
    row = conn.execute(
        "SELECT COALESCE(SUM(qty), 0) AS s FROM paper_fills WHERE order_id=?",
        (order_id,),
    ).fetchone()
    return float(row["s"])


def next_fill_seq(conn: sqlite3.Connection, order_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(fill_seq), 0) AS s FROM paper_fills WHERE order_id=?",
        (order_id,),
    ).fetchone()
    return int(row["s"]) + 1
