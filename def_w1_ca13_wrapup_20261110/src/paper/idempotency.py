"""PaperEngine logical-order identity, lifecycle, and SQLite migrations (WP-M).

Compatibility: existing paper_orders columns and lowercase status values are kept.
New columns/tables are additive. JSONL journal is derived from DB after commit
via a durable outbox; the database is the source of truth.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

# Public lifecycle names requested by WP-K (stored in lifecycle column).
CREATED = "CREATED"
SUBMITTED = "SUBMITTED"
ACKNOWLEDGED = "ACKNOWLEDGED"
PARTIALLY_FILLED = "PARTIALLY_FILLED"
FILLED = "FILLED"
REJECTED = "REJECTED"
CANCELLED = "CANCELLED"
UNKNOWN = "UNKNOWN"
PERSISTENCE_ERROR = "PERSISTENCE_ERROR"

# Persist existing paper_orders.status strings for old tests/readers.
STATUS_MAP = {
    CREATED: "created",
    SUBMITTED: "submitted",
    ACKNOWLEDGED: "acknowledged",
    PARTIALLY_FILLED: "partial",
    FILLED: "filled",
    REJECTED: "rejected",
    CANCELLED: "canceled",  # historical US spelling in schema comment
    UNKNOWN: "unknown",
    PERSISTENCE_ERROR: "persistence_error",
}

# PARTIALLY_FILLED is a working state (WP-P): remainder may still fill/cancel/reject.
# UNKNOWN remains terminal for blind resubmit — it is not "unfilled".
TERMINAL_NO_RESUBMIT = {FILLED, REJECTED, CANCELLED, UNKNOWN, PERSISTENCE_ERROR}
WORKING_MAY_CONTINUE = {CREATED, SUBMITTED, PARTIALLY_FILLED}

GENESIS_HASH = "0" * 64

DERIVE_FIELDS = ("strategy_version", "run_instance", "signal_ts", "logical_seq")
CONTENT_FIELDS = (
    "market",
    "account_id",
    "strategy_id",
    "strategy_version",
    "symbol",
    "signal_ts",
    "side",
    "qty",
    "order_type",
    "limit_price",
)


class SimulatedCrash(Exception):
    """Test hook: process died after a named checkpoint."""


class IdempotencyConflict(Exception):
    """Same idempotency key submitted with different logical content."""

    error_type = "IdempotencyConflict"

    def __init__(
        self,
        message: str,
        *,
        existing: Optional[dict] = None,
        attempted: Optional[dict] = None,
        conflict_id: Any = None,
        diff: Optional[dict] = None,
    ):
        super().__init__(message)
        self.existing_order = existing or {}
        self.attempted_content = attempted or {}
        self.conflict_id = conflict_id
        self.diff = diff or {}


class InvalidIdempotencyKey(ValueError):
    """NULL, empty, or whitespace-only key is not a legal caller identity."""

    error_type = "InvalidIdempotencyKey"


class JournalSyncError(OSError):
    """JSONL/outbox I/O failed. Must not be disguised as success or WAITING_DATA."""

    error_type = "JournalSyncError"


class CallerTransactionOpen(RuntimeError):
    """The caller already holds an open transaction on this connection.

    Raised (DEF-W1 CA-3, t44ua8) by migrate_paper_idempotency and the four paper order entries
    (submit_idempotent, cancel_remaining, apply_fill_event, consistency_report) before their first own
    statement: they never join, commit or roll back a transaction they did not create. The caller's
    transaction is left open and untouched; the caller decides to commit or roll back.
    Deliberately NOT a subclass of OfficialDatabaseForbidden: it says nothing about database identity.
    """

    error_type = "CallerTransactionOpen"


class MigrationBlocked(Exception):
    """Additive columns may exist, but uniqueness/NOT NULL constraints were not applied."""

    error_type = "MigrationBlocked"


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def canonical_dumps(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canon_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def normalize_explicit_key(value: Any) -> str:
    """Return a usable key or raise InvalidIdempotencyKey.

    None is not accepted here — callers distinguish 'omitted' from 'blank'.
    Non-empty values are stripped (safe normalization).
    """
    if value is None:
        raise InvalidIdempotencyKey("idempotency key is NULL")
    text = str(value)
    stripped = text.strip()
    if not stripped:
        raise InvalidIdempotencyKey("idempotency key is empty or whitespace-only")
    return stripped


def make_logical_order_id(
    *,
    strategy_version: Any = "",
    run_instance: Any = "",
    symbol: str,
    signal_ts: Any = "",
    side: str,
    logical_seq: Any = 0,
    extra: Any = None,
    account_id: Any = "",
    strategy_id: Any = "",
) -> str:
    payload = {
        "account_id": canon_text(account_id),
        "strategy_id": canon_text(strategy_id),
        "strategy_version": canon_text(strategy_version),
        "run_instance": canon_text(run_instance),
        "symbol": str(symbol),
        "signal_ts": canon_text(signal_ts),
        "side": str(side),
        "logical_seq": canon_text(logical_seq),
        "extra": extra,
    }
    return "LORD:" + sha256_text(canonical_dumps(payload))


def resolve_idempotency_key(
    client_order_id: Optional[str],
    meta: Optional[dict],
    *,
    symbol: str,
    side: str,
    account_id: Any = "",
    strategy_id: Any = "",
) -> str:
    """Stable key if caller provided identity; otherwise a unique non-idempotent key.

    Empty / whitespace explicit keys are errors, not anonymous identities.
    """
    if client_order_id is not None:
        return normalize_explicit_key(client_order_id)
    meta = meta or {}
    for k in ("idempotency_key", "client_order_id", "logical_order_id"):
        if k in meta and meta[k] is not None:
            return normalize_explicit_key(meta[k])
    if all(k in meta for k in DERIVE_FIELDS):
        return make_logical_order_id(
            strategy_version=meta.get("strategy_version"),
            run_instance=meta.get("run_instance"),
            symbol=symbol,
            signal_ts=meta.get("signal_ts"),
            side=side,
            logical_seq=meta.get("logical_seq"),
            extra=meta.get("key_extra"),
            account_id=account_id,
            strategy_id=strategy_id if strategy_id is not None else meta.get("strategy_id"),
        )
    return f"noidemp:{uuid.uuid4().hex}"


def content_payload(
    *,
    market: str,
    account_id: Any,
    strategy_id: Any,
    strategy_version: Any,
    symbol: str,
    signal_ts: Any,
    side: str,
    qty: float,
    order_type: str,
    limit_price: Any,
) -> dict[str, Any]:
    return {
        "market": market,
        "account_id": canon_text(account_id),
        "strategy_id": canon_text(strategy_id),
        "strategy_version": canon_text(strategy_version),
        "symbol": str(symbol),
        "signal_ts": canon_text(signal_ts),
        "side": str(side),
        "qty": float(qty),
        "order_type": str(order_type),
        "limit_price": None if limit_price is None else float(limit_price),
    }


def content_hash_from_payload(payload: dict) -> str:
    trimmed = {k: payload.get(k) for k in CONTENT_FIELDS}
    return sha256_text(canonical_dumps(trimmed))


def content_hash(
    *,
    market: str,
    symbol: str,
    side: str,
    order_type: str,
    qty: float,
    limit_price: Any,
    strategy_id: Any,
    account_id: Any = "",
    strategy_version: Any = "",
    signal_ts: Any = "",
) -> str:
    return content_hash_from_payload(
        content_payload(
            market=market,
            account_id=account_id,
            strategy_id=strategy_id,
            strategy_version=strategy_version,
            symbol=symbol,
            signal_ts=signal_ts,
            side=side,
            qty=qty,
            order_type=order_type,
            limit_price=limit_price,
        )
    )


def parse_meta(row_or_meta: Any) -> dict:
    if row_or_meta is None:
        return {}
    if isinstance(row_or_meta, dict) and "meta_json" in row_or_meta and len(row_or_meta) > 3:
        raw = row_or_meta.get("meta_json")
    elif isinstance(row_or_meta, dict) and set(row_or_meta.keys()) <= {
        "meta_json",
    }:
        raw = row_or_meta.get("meta_json")
    else:
        raw = row_or_meta
    if isinstance(raw, dict) and "meta_json" not in raw:
        # could be a full order row without going through meta_json-only
        if "symbol" in raw and "meta_json" in raw:
            raw = raw.get("meta_json")
        elif "symbol" not in raw and "side" not in raw:
            return dict(raw)
    if not raw:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        return json.loads(raw)
    except Exception:
        return {}


def extract_stored_content(existing: dict) -> dict[str, Any]:
    """Rebuild content payload from a stored row without writing back."""
    raw = existing.get("content_json")
    if raw:
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else dict(raw)
            if all(k in parsed for k in ("symbol", "side", "qty", "market")):
                return content_payload(
                    market=parsed.get("market") or existing.get("market"),
                    account_id=parsed.get("account_id") or existing.get("account_id") or existing.get("market"),
                    strategy_id=parsed.get("strategy_id", existing.get("strategy_id")),
                    strategy_version=parsed.get("strategy_version", existing.get("strategy_version")),
                    symbol=parsed.get("symbol") or existing.get("symbol"),
                    signal_ts=parsed.get("signal_ts", existing.get("signal_ts")),
                    side=parsed.get("side") or existing.get("side"),
                    qty=parsed.get("qty", existing.get("requested_qty") or existing.get("qty") or 0),
                    order_type=parsed.get("order_type") or existing.get("order_type") or "market",
                    limit_price=parsed.get("limit_price", existing.get("limit_price")),
                )
        except Exception:
            pass
    meta = {}
    if existing.get("meta_json"):
        try:
            meta = json.loads(existing["meta_json"]) if isinstance(existing["meta_json"], str) else dict(existing["meta_json"])
        except Exception:
            meta = {}
    qty = existing.get("requested_qty")
    if qty is None:
        qty = existing.get("qty") or 0
    return content_payload(
        market=existing.get("market"),
        account_id=existing.get("account_id") or meta.get("account_id") or existing.get("market"),
        strategy_id=existing.get("strategy_id") if existing.get("strategy_id") is not None else meta.get("strategy_id"),
        strategy_version=existing.get("strategy_version") or meta.get("strategy_version") or "",
        symbol=existing.get("symbol"),
        signal_ts=existing.get("signal_ts") if existing.get("signal_ts") not in (None, "") else meta.get("signal_ts") or "",
        side=existing.get("side"),
        qty=float(qty),
        order_type=existing.get("order_type") or "market",
        limit_price=existing.get("limit_price"),
    )


def content_diff(stored: dict, attempted: dict) -> dict[str, Any]:
    diff = {}
    for k in CONTENT_FIELDS:
        if stored.get(k) != attempted.get(k):
            diff[k] = {"stored": stored.get(k), "attempted": attempted.get(k)}
    return diff


def ledger_hash(prev: str, payload: dict) -> str:
    return sha256_text((prev or GENESIS_HASH) + canonical_dumps(payload))


def table_names(conn) -> set[str]:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def cols_of(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def inspect_idempotency_migration(conn) -> dict[str, Any]:
    """Read-only scan. Never deletes, merges, or rewrites historical orders."""
    issues: list[dict[str, Any]] = []
    if "paper_orders" not in table_names(conn):
        return {"can_constrain": True, "issues": [], "n_orders": 0, "note": "no paper_orders table"}
    cols = cols_of(conn, "paper_orders")
    n_orders = conn.execute("SELECT COUNT(*) AS c FROM paper_orders").fetchone()[0]
    if "idempotency_key" not in cols:
        return {
            "can_constrain": n_orders == 0,
            "issues": [] if n_orders == 0 else [{
                "type": "pre_migration_rows",
                "count": n_orders,
                "detail": "rows exist before idempotency_key column; after ADD COLUMN keys will be NULL",
            }],
            "n_orders": n_orders,
            "note": "column not present yet",
        }

    has_acct = "account_id" in cols
    acct_expr = "account_id" if has_acct else "NULL"

    null_ids = [r[0] for r in conn.execute(
        "SELECT id FROM paper_orders WHERE idempotency_key IS NULL"
    ).fetchall()]
    empty_ids = [r[0] for r in conn.execute(
        "SELECT id FROM paper_orders WHERE idempotency_key IS NOT NULL AND trim(idempotency_key) = ''"
    ).fetchall()]
    if null_ids:
        issues.append({"type": "null_key", "count": len(null_ids), "ids": null_ids[:50]})
    if empty_ids:
        issues.append({"type": "empty_key", "count": len(empty_ids), "ids": empty_ids[:50]})

    if has_acct:
        null_acct = [r[0] for r in conn.execute(
            "SELECT id FROM paper_orders WHERE account_id IS NULL OR trim(account_id) = ''"
        ).fetchall()]
        if null_acct:
            issues.append({"type": "null_or_empty_account_id", "count": len(null_acct), "ids": null_acct[:50]})

    dup_sql = f"""
        SELECT market, {acct_expr} AS account_id, idempotency_key, COUNT(*) AS c,
               GROUP_CONCAT(id) AS ids
        FROM paper_orders
        WHERE idempotency_key IS NOT NULL AND trim(idempotency_key) != ''
        GROUP BY market, {acct_expr}, idempotency_key
        HAVING c > 1
    """
    dups = [dict(r) if not isinstance(r, sqlite3.Row) else dict(r) for r in conn.execute(dup_sql).fetchall()]
    # sqlite3.Row vs tuple
    if dups and not isinstance(dups[0], dict):
        dups = [{"market": r[0], "account_id": r[1], "idempotency_key": r[2], "c": r[3], "ids": r[4]} for r in dups]
    else:
        # ensure dict
        nd = []
        for r in conn.execute(dup_sql).fetchall():
            try:
                nd.append(dict(r))
            except Exception:
                nd.append({"market": r[0], "account_id": r[1], "idempotency_key": r[2], "c": r[3], "ids": r[4]})
        dups = nd
    if dups:
        issues.append({"type": "duplicate_key", "count": len(dups), "rows": dups[:50]})

    return {
        "can_constrain": not issues,
        "issues": issues,
        "n_orders": n_orders,
        "note": "no historical rows rewritten; constraints apply only when can_constrain",
    }


def _ensure_trigger(conn, name: str, sql: str) -> None:
    try:
        conn.execute(f"DROP TRIGGER IF EXISTS {name}")
        conn.execute(sql)
    except sqlite3.OperationalError as e:
        # Concurrent migrators may create the same trigger; IF NOT EXISTS-style tolerate.
        if "already exists" not in str(e):
            raise


def _refuse_before_migration(conn) -> None:
    """DEF-W1 CA-1 / CA-3 preflight; runs before the migration's first statement of its own.

    1. Official desk.sqlite (path, hardlink alias, official -wal/-shm, uncertain identity, latched startup
       failure) is refused via ``account_isolation.refuse_official_db`` (one ``PRAGMA database_list`` plus
       file-system metadata; fails closed).
    2. A caller transaction that is already open is refused with CallerTransactionOpen: the migration never
       runs inside, joins, commits or rolls back a transaction it did not create.
    Imported lazily because account_isolation imports this module.
    """
    from paper.account_isolation import refuse_official_db

    refuse_official_db(conn)
    if conn.in_transaction:
        raise CallerTransactionOpen(
            "refusing: the caller already holds an open transaction; migrate_paper_idempotency only runs "
            "in its own BEGIN IMMEDIATE transaction and never commits a caller's transaction"
        )


def migrate_paper_idempotency(conn) -> dict[str, Any]:
    """Additive migration. Safe to run repeatedly.

    If historical conflicts exist, additive columns/tables are still created, but
    UNIQUE / NOT NULL triggers are NOT applied and no rows are deleted or rewritten.

    DEF-W1 CA-1 / CA-3: the official-database refusal and the open-caller-transaction refusal run before
    any statement of the migration; all DDL / DML / audit writes happen inside one BEGIN IMMEDIATE
    transaction that this function creates, re-checks identity under the write lock, and either commits
    (only that transaction) or rolls back on any exception, which is re-raised.
    """
    def cols(table: str) -> set[str]:
        return cols_of(conn, table)

    _refuse_before_migration(conn)

    result: dict[str, Any] = {"status": "ok", "constraints_applied": False, "issues": []}

    if "paper_orders" not in table_names(conn):
        result["status"] = "skipped"
        result["note"] = "no paper_orders"
        return result

    conn.execute("BEGIN IMMEDIATE")
    try:
        _migrate_paper_idempotency_locked(conn, cols, result)
        conn.commit()           # commits only the transaction opened above
    except BaseException:
        if conn.in_transaction:
            conn.rollback()     # rolls back only the transaction opened above
        raise
    return result


def _migrate_paper_idempotency_locked(conn, cols, result: dict[str, Any]) -> None:
    """Body of migrate_paper_idempotency; caller holds the migration's own BEGIN IMMEDIATE transaction."""
    from paper.account_isolation import refuse_official_db

    refuse_official_db(conn)    # TOCTOU re-check while holding the write lock, before the first write
    if "paper_orders" not in table_names(conn):
        result["status"] = "skipped"
        result["note"] = "no paper_orders"
        return

    order_cols = cols("paper_orders")
    additions = {
        "idempotency_key": "TEXT",
        "lifecycle": "TEXT",
        "content_hash": "TEXT",
        "content_json": "TEXT",
        "ledger_prev_hash": "TEXT",
        "ledger_hash": "TEXT",
        "sim_ack": "TEXT",
        "requested_qty": "REAL",
        "account_id": "TEXT",
        "strategy_version": "TEXT",
        "signal_ts": "TEXT",
        "run_instance": "TEXT",
        "logical_seq": "TEXT",
    }
    for name, decl in additions.items():
        if name not in order_cols:
            conn.execute(f"ALTER TABLE paper_orders ADD COLUMN {name} {decl}")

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
               UNIQUE(order_id, fill_seq),
               UNIQUE(fill_hash)
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS paper_ledger_tips (
               market TEXT PRIMARY KEY,
               tip_hash TEXT NOT NULL,
               updated_at_utc TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS paper_outbox (
               event_id TEXT PRIMARY KEY,
               order_id INTEGER,
               payload_json TEXT NOT NULL,
               payload_hash TEXT NOT NULL,
               created_at_utc TEXT NOT NULL,
               jsonl_sync_status TEXT NOT NULL,
               jsonl_offset INTEGER,
               attempts INTEGER NOT NULL DEFAULT 0,
               last_error TEXT
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS paper_idempotency_conflicts (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               created_at_utc TEXT NOT NULL,
               market TEXT NOT NULL,
               account_id TEXT NOT NULL,
               idempotency_key TEXT NOT NULL,
               existing_order_id INTEGER,
               existing_content_json TEXT,
               attempted_content_json TEXT,
               diff_json TEXT,
               error_type TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS paper_migration_audit (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               created_at_utc TEXT NOT NULL,
               status TEXT NOT NULL,
               report_json TEXT NOT NULL
           )"""
    )

    inspect = inspect_idempotency_migration(conn)
    result["issues"] = inspect["issues"]
    result["inspect"] = inspect

    if not inspect["can_constrain"]:
        result["status"] = "blocked"
        result["constraints_applied"] = False
        conn.execute(
            """INSERT INTO paper_migration_audit(created_at_utc, status, report_json)
               VALUES (?,?,?)""",
            (_utc(), "blocked", canonical_dumps(inspect)),
        )
        return

    # Replace WP-K partial unique index with a complete uniqueness barrier.
    # DDL is serialized by the migration's own BEGIN IMMEDIATE (see migrate_paper_idempotency).
    conn.execute("DROP INDEX IF EXISTS uq_paper_orders_idemp")
    conn.execute(
        """CREATE UNIQUE INDEX IF NOT EXISTS uq_paper_orders_idemp
           ON paper_orders(market, account_id, idempotency_key)"""
    )
    _ensure_trigger(
        conn,
        "trg_paper_orders_idemp_ins",
        """CREATE TRIGGER trg_paper_orders_idemp_ins
           BEFORE INSERT ON paper_orders
           BEGIN
             SELECT CASE
               WHEN NEW.idempotency_key IS NULL OR trim(NEW.idempotency_key) = ''
                 THEN RAISE(ABORT, 'idempotency_key must be non-empty')
               WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                 THEN RAISE(ABORT, 'account_id must be non-empty')
             END;
           END""",
    )
    _ensure_trigger(
        conn,
        "trg_paper_orders_idemp_upd",
        """CREATE TRIGGER trg_paper_orders_idemp_upd
           BEFORE UPDATE ON paper_orders
           BEGIN
             SELECT CASE
               WHEN NEW.idempotency_key IS NULL OR trim(NEW.idempotency_key) = ''
                 THEN RAISE(ABORT, 'idempotency_key must be non-empty')
               WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                 THEN RAISE(ABORT, 'account_id must be non-empty')
             END;
           END""",
    )
    result["constraints_applied"] = True
    conn.execute(
        """INSERT INTO paper_migration_audit(created_at_utc, status, report_json)
           VALUES (?,?,?)""",
        (_utc(), "ok", canonical_dumps(inspect)),
    )


def row_to_dict(row) -> dict[str, Any]:
    return dict(row) if row is not None else {}
