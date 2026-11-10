"""Transactional idempotent paper order submission (WP-K).

DB unique constraint + BEGIN IMMEDIATE is the persistence barrier.
JSONL journal is written only AFTER a successful commit and can be rebuilt
from SQLite; success of both writes is not claimed as one atomic operation.
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Optional

from paper.idempotency import (
    CallerTransactionOpen,
    ACKNOWLEDGED,
    CANCELLED,
    CREATED,
    FILLED,
    PARTIALLY_FILLED,
    PERSISTENCE_ERROR,
    REJECTED,
    STATUS_MAP,
    SUBMITTED,
    TERMINAL_NO_RESUBMIT,
    UNKNOWN,
    WORKING_MAY_CONTINUE,
    IdempotencyConflict,
    InvalidIdempotencyKey,
    JournalSyncError,
    SimulatedCrash,
    canonical_dumps,
    content_diff,
    content_hash_from_payload,
    content_payload,
    extract_stored_content,
    ledger_hash,
    GENESIS_HASH,
    migrate_paper_idempotency,
    resolve_idempotency_key,
    row_to_dict,
    _utc as _idemp_utc,
)
from paper.journal_outbox import (
    enqueue_outbox,
    flush_outbox,
    journal_path,
    rebuild_journal,
    reconcile_journal,
)
from paper.account_isolation import (
    AccountNotFound,
    available_cash,
    adjust_reserved,
    apply_settled_cash,
    fetch_account,
    migrate_account_isolation,
    normalize_account_id,
    refuse_official_db,
)
from paper.partial_fills import (
    FillOversizeError,
    FillReplayConflict,
    OrderNotCancellable,
    enrich_order,
    lookup_fill_event,
    make_fill_event_id,
    migrate_partial_fills,
    next_fill_seq,
    qty_state,
)


def _utc():
    from paper.idempotency import _utc as u
    return u()


def _entry_preflight(conn) -> None:
    """DEF-W1 CA-1 / CA-3 preflight for the four public entries (submit_idempotent, cancel_remaining,
    apply_fill_event, consistency_report); runs before their migrations and before any write.

    - the official desk.sqlite (path, hardlink alias, sidecars, uncertain identity) is refused;
    - an already-open caller transaction is refused with CallerTransactionOpen: the entry neither joins
      nor commits it, so the caller's uncommitted work stays uncommitted and the caller can roll it back.
    """
    refuse_official_db(conn)
    if conn.in_transaction:
        raise CallerTransactionOpen(
            "refusing: the caller already holds an open transaction on this connection; paper order entries "
            "run their own BEGIN IMMEDIATE transactions and never commit a caller's transaction"
        )


def _hook(eng, name: str) -> None:
    hooks = getattr(eng, "test_hooks", None) or {}
    extra = hooks.get(name)
    if callable(extra):
        extra(eng)
    if hooks.get("commit_after") == name and eng.conn.in_transaction:
        eng.conn.commit()
    if hooks.get("crash_after") == name:
        raise SimulatedCrash(name)


def _status_of(life: str) -> str:
    return STATUS_MAP.get(life, life.lower())




def tip_hash(conn, market: str, account_id: Optional[str] = None) -> str:
    if account_id is None:
        row = conn.execute(
            "SELECT tip_hash FROM paper_ledger_tips WHERE market=? ORDER BY updated_at_utc DESC LIMIT 1",
            (market,),
        ).fetchone()
        return row["tip_hash"] if row else GENESIS_HASH
    row = conn.execute(
        "SELECT tip_hash FROM paper_ledger_tips WHERE market=? AND account_id=?",
        (market, account_id),
    ).fetchone()
    return row["tip_hash"] if row else GENESIS_HASH


def append_journal(eng, rec: dict) -> None:
    """Enqueue+flush a single record. Prefer flush_outbox after commit."""
    if eng.conn.in_transaction:
        enqueue_outbox(eng.conn, rec)
        return
    enqueue_outbox(eng.conn, rec)
    eng.conn.commit()
    flush_outbox(eng)


def order_by_key(conn, market: str, key: str, account_id: Optional[str] = None) -> Optional[dict]:
    if account_id is None:
        row = conn.execute(
            "SELECT * FROM paper_orders WHERE market=? AND idempotency_key=?",
            (market, key),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM paper_orders WHERE market=? AND account_id=? AND idempotency_key=?",
            (market, account_id, key),
        ).fetchone()
    return enrich_order(dict(row)) if row else None


def fetch_order(conn, order_id: int) -> dict:
    return enrich_order(dict(conn.execute("SELECT * FROM paper_orders WHERE id=?", (order_id,)).fetchone()))


def recover_unapplied_fills(eng) -> int:
    """Apply cash/position for fills persisted with cash_applied=0. Idempotent."""
    conn = eng.conn
    rows = conn.execute(
        """SELECT f.* FROM paper_fills f
           JOIN paper_orders o ON o.id=f.order_id
           WHERE o.market=? AND f.cash_applied=0 ORDER BY f.id""",
        (eng.market,),
    ).fetchall()
    n = 0
    for r in rows:
        order = fetch_order(conn, r["order_id"])
        fill_cost = float(r["price"]) * float(r["qty"]) + float(r["fee"])
        _release_fill_reserve(eng, order, fill_cost, fully_done=qty_state(order)[2] <= 1e-12)
        order = fetch_order(conn, r["order_id"])
        _apply_fill_economics(eng, dict(r), order)
        conn.execute("UPDATE paper_fills SET cash_applied=1 WHERE id=?", (r["id"],))
        n += 1
    if n:
        conn.commit()
    return n


def _set_lifecycle(conn, order_id: int, life: str, **extra) -> None:
    sets = ["lifecycle=?", "status=?"]
    args: list[Any] = [life, _status_of(life)]
    for k, v in extra.items():
        sets.append(f"{k}=?")
        args.append(v)
    args.append(order_id)
    conn.execute(f"UPDATE paper_orders SET {', '.join(sets)} WHERE id=?", args)


def _quote_costs(eng, side: str, raw: float, qty: float) -> dict:
    costs = eng.mcfg["costs"]
    slip = float(costs["slippage_bps"]) / 10000.0
    spread = float(costs["spread_bps"]) / 10000.0 / 2.0
    fee_bps = float(costs["fee_bps"]) / 10000.0
    if side == "buy":
        px = raw * (1 + slip + spread)
    else:
        px = raw * (1 - slip - spread)
    notional = px * qty
    return {
        "px": px,
        "notional": notional,
        "fee": notional * fee_bps,
        "spread_cost": notional * spread,
        "slippage_cost": notional * slip,
    }


def _order_account_id(eng, order: dict) -> str:
    raw = order.get("account_id") if order else None
    if raw is None or (isinstance(raw, str) and not str(raw).strip()):
        return eng.account_id
    return normalize_account_id(raw)


def _apply_fill_economics(eng, fill: dict, order: dict) -> None:
    """Mutate cash/position from one fill row. Caller wraps the transaction."""
    conn = eng.conn
    side = order["side"]
    symbol = order["symbol"]
    qty = float(fill["qty"])
    px = float(fill["price"])
    fee = float(fill["fee"])
    notional = px * qty
    aid = _order_account_id(eng, order)
    acct = fetch_account(conn, eng.market, aid)
    cash = float(acct["cash"])
    now = _utc()
    pos = conn.execute(
        "SELECT * FROM paper_positions WHERE market=? AND account_id=? AND symbol=?",
        (eng.market, aid, symbol),
    ).fetchone()
    if side == "buy":
        cash_delta = -(notional + fee)
        if pos:
            new_qty = float(pos["qty"]) + qty
            new_avg = (float(pos["avg_price"]) * float(pos["qty"]) + px * qty) / new_qty
            conn.execute(
                "UPDATE paper_positions SET qty=?, avg_price=? WHERE market=? AND account_id=? AND symbol=?",
                (new_qty, new_avg, eng.market, aid, symbol),
            )
        else:
            conn.execute(
                """INSERT INTO paper_positions
                   (market, account_id, symbol, qty, avg_price, opened_at_utc, strategy_id)
                   VALUES (?,?,?,?,?,?,?)""",
                (eng.market, aid, symbol, qty, px, now, order.get("strategy_id")),
            )
    else:
        cash_delta = notional - fee
        held = float(pos["qty"]) if pos else 0.0
        avg = float(pos["avg_price"]) if pos else px
        pnl_pct = (px / avg - 1.0) if avg else 0.0
        meta = {}
        if order.get("meta_json"):
            try:
                meta = json.loads(order["meta_json"])
            except Exception:
                meta = {}
        meta["pnl_pct"] = pnl_pct
        conn.execute("UPDATE paper_orders SET meta_json=? WHERE id=?", (json.dumps(meta), order["id"]))
        new_qty = held - qty
        if new_qty <= 1e-12:
            conn.execute(
                "DELETE FROM paper_positions WHERE market=? AND account_id=? AND symbol=?",
                (eng.market, aid, symbol),
            )
        else:
            conn.execute(
                "UPDATE paper_positions SET qty=? WHERE market=? AND account_id=? AND symbol=?",
                (new_qty, eng.market, aid, symbol),
            )
    positions = conn.execute(
        "SELECT qty, avg_price FROM paper_positions WHERE market=? AND account_id=?",
        (eng.market, aid),
    ).fetchall()
    new_cash = cash + cash_delta
    equity = new_cash + sum(float(p["qty"]) * float(p["avg_price"]) for p in positions)
    peak = max(float(acct["peak_equity"]), equity)
    apply_settled_cash(
        conn, eng.market, aid, cash_delta,
        order_id=order.get("id"), event_type=f"fill_{side}",
        equity=equity, peak_equity=peak,
    )
    conn.execute(
        """UPDATE paper_accounts SET status='active', updated_at_utc=?
           WHERE market=? AND account_id=?""",
        (now, eng.market, aid),
    )
    dd = (peak - equity) / peak if peak else 0.0
    conn.execute(
        """INSERT INTO paper_equity_curve (market, account_id, ts_utc, cash, equity, drawdown_pct)
           VALUES (?,?,?,?,?,?)""",
        (eng.market, aid, now, new_cash, equity, dd),
    )


def _release_order_reserve(eng, order: dict) -> None:
    reserved = float(order.get("reserved_cash") or 0)
    if reserved <= 1e-15:
        return
    aid = _order_account_id(eng, order)
    adjust_reserved(
        eng.conn, eng.market, aid, -reserved,
        order_id=order.get("id"), event_type="release",
    )
    eng.conn.execute(
        "UPDATE paper_orders SET reserved_cash=0 WHERE id=?", (order["id"],)
    )


def _release_fill_reserve(eng, order: dict, fill_cost: float, *, fully_done: bool) -> None:
    """Release the reserved slice consumed by this fill; release leftovers when done."""
    reserved = float(order.get("reserved_cash") or 0)
    if reserved <= 1e-15:
        return
    if fully_done:
        release = reserved
    else:
        release = min(reserved, max(0.0, float(fill_cost)))
    if release <= 1e-15:
        return
    aid = _order_account_id(eng, order)
    adjust_reserved(
        eng.conn, eng.market, aid, -release,
        order_id=order.get("id"), event_type="release_fill",
    )
    eng.conn.execute(
        "UPDATE paper_orders SET reserved_cash=? WHERE id=?",
        (max(0.0, reserved - release), order["id"]),
    )


def _reserve_for_buy(eng, order: dict, amount: float) -> None:
    if amount <= 1e-15:
        return
    already = float(order.get("reserved_cash") or 0)
    if already > 1e-15:
        return
    aid = _order_account_id(eng, order)
    adjust_reserved(
        eng.conn, eng.market, aid, amount,
        order_id=order.get("id"), event_type="reserve",
    )
    eng.conn.execute(
        "UPDATE paper_orders SET reserved_cash=? WHERE id=?", (amount, order["id"])
    )


def _sim_decision(eng, requested: float) -> dict:
    hooks = getattr(eng, "test_hooks", None) or {}
    behavior = hooks.get("sim", "full")
    if behavior == "reject":
        return {"action": "reject", "reason": hooks.get("sim_reason", "sim_rejected")}
    if behavior == "cancel":
        return {"action": "cancel", "reason": hooks.get("sim_reason", "sim_cancelled")}
    if behavior == "timeout":
        return {"action": "unknown", "reason": "sim_timeout"}
    if behavior == "drop_ack":
        return {"action": "unknown", "reason": "sim_accepted_unconfirmed", "sim_ack": "accepted_unconfirmed"}
    fill_qty = requested
    if behavior == "partial":
        frac = float(hooks.get("partial_frac", 0.4))
        fill_qty = requested * frac
    if hooks.get("fill_qty") is not None:
        fill_qty = float(hooks["fill_qty"])
    return {"action": "fill", "fill_qty": fill_qty, "sim_ack": "accepted"}


def _insert_created(eng, fields: dict) -> int:
    cur = eng.conn.execute(
        """INSERT INTO paper_orders
           (market, symbol, side, order_type, qty, requested_qty, limit_price,
            fill_price, filled_qty, status, fee, spread_cost, slippage_cost,
            strategy_id, reason, created_at_utc, filled_at_utc, meta_json,
            idempotency_key, lifecycle, content_hash, content_json, sim_ack,
            account_id, strategy_version, signal_ts, run_instance, logical_seq)
           VALUES (?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            fields["market"], fields["symbol"], fields["side"], fields["order_type"],
            fields["qty"], fields["requested_qty"], fields["limit_price"],
            None, _status_of(CREATED), 0, 0, 0,
            fields["strategy_id"], fields["reason"], fields["now"], None,
            json.dumps(fields["meta"]), fields["key"], CREATED, fields["chash"],
            fields.get("content_json") or "", "",
            fields["account_id"], fields.get("strategy_version") or "",
            fields.get("signal_ts") or "", fields.get("run_instance") or "",
            fields.get("logical_seq") if fields.get("logical_seq") is not None else "",
        ),
    )
    return int(cur.lastrowid)


def _persist_new_fill(eng, order: dict, fill_qty: float, raw: float, fill_event_id: str | None = None) -> dict:
    """Insert one fill event and update cumulative order quantities. Does not apply cash."""
    conn = eng.conn
    migrate_partial_fills(conn)
    requested, already, remaining = qty_state(order)
    fill_qty = float(fill_qty)
    if fill_qty <= 1e-15:
        raise FillOversizeError("fill qty must be positive")
    if fill_qty > remaining + 1e-9:
        raise FillOversizeError(
            f"fill qty {fill_qty} exceeds remaining {remaining} on order {order.get('id')}"
        )
    # cap tiny float overshoot
    fill_qty = min(fill_qty, remaining)
    q = _quote_costs(eng, order["side"], raw, fill_qty)
    now = _utc()
    seq = next_fill_seq(conn, order["id"])
    event_id = make_fill_event_id(order, seq, fill_event_id)
    existing_evt = lookup_fill_event(conn, event_id)
    if existing_evt:
        if abs(float(existing_evt["qty"]) - fill_qty) > 1e-9 or abs(float(existing_evt["price"]) - q["px"]) > 1e-8:
            raise FillReplayConflict(
                f"fill_event_id {event_id} already exists with different qty/price"
            )
        return {"fill": existing_evt, "journal": None, "life": order.get("lifecycle"), "replayed": True}
    payload = {
        "order_id": order["id"],
        "fill_seq": seq,
        "fill_event_id": event_id,
        "qty": fill_qty,
        "price": q["px"],
        "fee": q["fee"],
        "key": order.get("idempotency_key"),
    }
    fhash = ledger_hash(str(order["id"]), payload)
    try:
        conn.execute(
            """INSERT INTO paper_fills
               (order_id, fill_seq, qty, price, fee, spread_cost, slippage_cost,
                cash_applied, created_at_utc, fill_hash, fill_event_id)
               VALUES (?,?,?,?,?,?,?,0,?,?,?)""",
            (order["id"], seq, fill_qty, q["px"], q["fee"], q["spread_cost"],
             q["slippage_cost"], now, fhash, event_id),
        )
    except sqlite3.IntegrityError:
        # concurrent writer won the same seq or event id
        existing_evt = lookup_fill_event(conn, event_id)
        if existing_evt:
            return {"fill": existing_evt, "journal": None, "life": order.get("lifecycle"), "replayed": True}
        raise
    fill = dict(conn.execute(
        "SELECT * FROM paper_fills WHERE order_id=? AND fill_seq=?",
        (order["id"], seq),
    ).fetchone())
    new_filled = already + fill_qty
    remaining_after = max(0.0, requested - new_filled)
    life = FILLED if remaining_after <= 1e-12 else PARTIALLY_FILLED
    prev_px = order.get("fill_price")
    if prev_px is None or already <= 1e-15:
        vwap = q["px"]
        fee_tot = q["fee"]
        spread_tot = q["spread_cost"]
        slip_tot = q["slippage_cost"]
    else:
        vwap = (float(prev_px) * already + q["px"] * fill_qty) / new_filled
        fee_tot = float(order.get("fee") or 0) + q["fee"]
        spread_tot = float(order.get("spread_cost") or 0) + q["spread_cost"]
        slip_tot = float(order.get("slippage_cost") or 0) + q["slippage_cost"]
    aid = _order_account_id(eng, order)
    prev = tip_hash(conn, eng.market, aid)
    rec = {
        "order_id": order["id"],
        "idempotency_key": order.get("idempotency_key"),
        "lifecycle": life,
        "fill_id": fill["id"],
        "fill_event_id": event_id,
        "fill_seq": seq,
        "qty": fill_qty,
        "price": q["px"],
        "symbol": order.get("symbol"),
        "side": order.get("side"),
        "filled_qty": new_filled,
        "remaining_qty": remaining_after,
        "requested_qty": requested,
        "fill_price": vwap,
        "account_id": aid,
        "market": eng.market,
    }
    h = ledger_hash(prev, rec)
    conn.execute(
        """UPDATE paper_orders SET fill_price=?, filled_qty=?, remaining_qty=?, status=?, lifecycle=?,
           fee=?, spread_cost=?, slippage_cost=?, filled_at_utc=?,
           ledger_prev_hash=?, ledger_hash=?, sim_ack=?
           WHERE id=?""",
        (vwap, new_filled, remaining_after, _status_of(life), life, fee_tot, spread_tot,
         slip_tot, now, prev, h, "accepted", order["id"]),
    )
    conn.execute(
        """INSERT INTO paper_ledger_tips(market, account_id, tip_hash, updated_at_utc)
           VALUES(?,?,?,?)
           ON CONFLICT(market, account_id) DO UPDATE SET tip_hash=excluded.tip_hash,
             updated_at_utc=excluded.updated_at_utc""",
        (eng.market, aid, h, now),
    )
    rec.update({"ledger_prev_hash": prev, "ledger_hash": h, "status": _status_of(life)})
    enqueue_outbox(conn, rec)
    _hook(eng, "after_outbox")
    return {"fill": fill, "journal": rec, "life": life, "replayed": False, "quote": q}


def _record_conflict(eng, existing: dict, attempted: dict, diff: dict) -> int:
    cur = eng.conn.execute(
        """INSERT INTO paper_idempotency_conflicts
           (created_at_utc, market, account_id, idempotency_key, existing_order_id,
            existing_content_json, attempted_content_json, diff_json, error_type)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            _idemp_utc(),
            existing.get("market") or eng.market,
            existing.get("account_id") or attempted.get("account_id") or eng.market,
            existing.get("idempotency_key"),
            existing.get("id"),
            canonical_dumps(extract_stored_content(existing)),
            canonical_dumps(attempted),
            canonical_dumps(diff),
            "IdempotencyConflict",
        ),
    )
    return int(cur.lastrowid)


def _finish_existing(eng, existing: dict, chash: str, attempted: Optional[dict] = None) -> dict:
    stored = extract_stored_content(existing)
    if attempted is None:
        attempted = stored
    diff = content_diff(stored, attempted)
    # Prefer payload compare so legacy rows (old hash algorithm) are not false-conflicted
    # and so signal_ts / account / version changes are not silent replays.
    if diff:
        cid = _record_conflict(eng, existing, attempted, diff)
        if eng.conn.in_transaction:
            eng.conn.commit()
        raise IdempotencyConflict(
            "same idempotency key with different content",
            existing=dict(existing),
            attempted=attempted,
            conflict_id=cid,
            diff=diff,
        )
    recover_unapplied_fills(eng)
    existing = fetch_order(eng.conn, existing["id"])
    life = existing.get("lifecycle") or ""
    requested, filled, remaining = qty_state(existing)
    # ACK without fill → UNKNOWN; do not resubmit to simulator
    if life == ACKNOWLEDGED:
        fill_n = eng.conn.execute(
            "SELECT COUNT(*) AS c FROM paper_fills WHERE order_id=?", (existing["id"],)
        ).fetchone()["c"]
        if fill_n == 0:
            _set_lifecycle(eng.conn, existing["id"], UNKNOWN, reason="ack_unconfirmed_on_recover")
            eng.conn.commit()
            existing = fetch_order(eng.conn, existing["id"])
            return existing
        # ACK with persisted fills: treat like the post-fill lifecycle
        life = FILLED if remaining <= 1e-12 else PARTIALLY_FILLED
        _set_lifecycle(eng.conn, existing["id"], life)
        existing = fetch_order(eng.conn, existing["id"])
    if life == PARTIALLY_FILLED:
        if remaining > 1e-12:
            return {"_continue": True, "order": existing}
        _set_lifecycle(eng.conn, existing["id"], FILLED)
        return fetch_order(eng.conn, existing["id"])
    if life in TERMINAL_NO_RESUBMIT:
        return existing
    if life in (CREATED, SUBMITTED) and not existing.get("sim_ack"):
        # unfinished local work: continue this attempt
        return {"_continue": True, "order": existing}
    return existing


def submit_idempotent(eng, **kwargs) -> dict[str, Any]:
    _entry_preflight(eng.conn)
    migrate_paper_idempotency(eng.conn)
    migrate_account_isolation(eng.conn)
    migrate_partial_fills(eng.conn)
    symbol = kwargs["symbol"]
    side = kwargs["side"]
    qty = float(kwargs["qty"])
    order_type = kwargs.get("order_type") or "market"
    limit_price = kwargs.get("limit_price")
    fill_price = kwargs.get("fill_price")
    strategy_id = kwargs.get("strategy_id")
    reason = kwargs.get("reason") or ""
    meta = dict(kwargs.get("meta") or {})
    data_stale = bool(kwargs.get("data_stale"))
    slippage_spike = bool(kwargs.get("slippage_spike"))
    client_order_id = kwargs.get("client_order_id")
    account_id = kwargs.get("account_id")
    if account_id is None:
        account_id = meta.get("account_id")
    if account_id is None or (isinstance(account_id, str) and not str(account_id).strip()):
        account_id = getattr(eng, "account_id", None) or eng.market
    account_id = normalize_account_id(account_id)
    try:
        fetch_account(eng.conn, eng.market, account_id)
    except AccountNotFound:
        raise AccountNotFound(
            f"no paper account for market={eng.market} account_id={account_id}; "
            "call ensure_paper_account with explicit capital (no implicit transfer)"
        )
    strategy_version = kwargs.get("strategy_version")
    if strategy_version is None:
        strategy_version = meta.get("strategy_version") or ""
    signal_ts = kwargs.get("signal_ts")
    if signal_ts is None:
        signal_ts = meta.get("signal_ts") or ""
    run_instance = kwargs.get("run_instance")
    if run_instance is None:
        run_instance = meta.get("run_instance") or ""
    logical_seq = kwargs.get("logical_seq")
    if logical_seq is None:
        logical_seq = meta.get("logical_seq") if "logical_seq" in meta else ""

    key = resolve_idempotency_key(
        client_order_id, meta, symbol=symbol, side=side,
        account_id=account_id, strategy_id=strategy_id,
    )
    meta.setdefault("idempotency_key", key)
    meta.setdefault("account_id", account_id)
    attempted = content_payload(
        market=eng.market, account_id=account_id, strategy_id=strategy_id,
        strategy_version=strategy_version, symbol=symbol, signal_ts=signal_ts,
        side=side, qty=qty, order_type=order_type, limit_price=limit_price,
    )
    chash = content_hash_from_payload(attempted)
    content_json = canonical_dumps(attempted)
    ident_extra = {
        "account_id": account_id,
        "strategy_version": strategy_version,
        "signal_ts": signal_ts,
        "run_instance": run_instance,
        "logical_seq": logical_seq,
        "content_json": content_json,
    }

    try:
        eng.conn.execute("BEGIN IMMEDIATE")
        existing = order_by_key(eng.conn, eng.market, key, account_id)
        if existing:
            result = _finish_existing(eng, existing, chash, attempted)
            if not result.get("_continue"):
                if eng.conn.in_transaction:
                    eng.conn.commit()
                out = result if "id" in result else existing
                return enrich_order(dict(out)) if out else out
            order = result["order"]
            if not eng.conn.in_transaction:
                eng.conn.execute("BEGIN IMMEDIATE")
        else:
            # risk gates only for brand-new logical orders
            ks = eng.check_kill_switches(data_stale=data_stale, slippage_spike=slippage_spike, account_id=account_id)
            if ks.status in ("kill_switch", "stopped_drawdown", "paused_daily_loss"):
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, f"blocked:{ks.status}:{ks.reason}", meta, ident_extra,
                )
            daily = eng._daily_pnl_pct(account_id)
            if daily <= -float(eng.risk["daily_loss_pause_pct"]) / 100.0:
                eng._set_status("paused_daily_loss", f"daily pnl {daily:.2%}", account_id=account_id)
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:daily_loss_pause", meta, ident_extra,
                )
            if side == "sell" and not eng.cfg["risk"].get("allow_short", False):
                pos = eng.conn.execute(
                    "SELECT qty FROM paper_positions WHERE market=? AND account_id=? AND symbol=?",
                    (eng.market, account_id, symbol),
                ).fetchone()
                held = float(pos["qty"]) if pos else 0.0
                if qty > held + 1e-12:
                    return _reject_new(
                        eng, key, chash, symbol, side, qty, order_type, limit_price,
                        strategy_id, "blocked:no_short", meta,
                    )
            if qty <= 0:
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:zero_qty", meta, ident_extra,
                )
            raw = fill_price if fill_price is not None else limit_price
            if raw is None:
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:no_price", meta, ident_extra,
                )
            try:
                raw = float(raw)
            except (TypeError, ValueError):
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:invalid_price", meta, ident_extra,
                )
            if (not math.isfinite(raw)) or raw <= 0:
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:invalid_price", meta, ident_extra,
                )
            q0 = _quote_costs(eng, side, raw, qty)
            acct = fetch_account(eng.conn, eng.market, account_id)
            if side == "buy" and available_cash(acct) < q0["notional"] + q0["fee"]:
                return _reject_new(
                    eng, key, chash, symbol, side, qty, order_type, limit_price,
                    strategy_id, "blocked:insufficient_cash", meta, ident_extra,
                )
            now = _utc()
            try:
                oid = _insert_created(eng, {
                    "market": eng.market, "symbol": symbol, "side": side,
                    "order_type": order_type, "qty": qty, "requested_qty": qty,
                    "limit_price": limit_price, "strategy_id": strategy_id,
                    "reason": reason, "now": now, "meta": meta, "key": key,
                    "chash": chash, **ident_extra,
                })
            except sqlite3.IntegrityError:
                if eng.conn.in_transaction:
                    eng.conn.rollback()
                eng.conn.execute("BEGIN IMMEDIATE")
                existing = order_by_key(eng.conn, eng.market, key, account_id)
                if not existing:
                    raise
                result = _finish_existing(eng, existing, chash, attempted)
                if not result.get("_continue"):
                    if eng.conn.in_transaction:
                        eng.conn.commit()
                    return enrich_order(dict(result)) if result and "id" in result else existing
                order = result["order"]
                if not eng.conn.in_transaction:
                    eng.conn.execute("BEGIN IMMEDIATE")
            else:
                _hook(eng, "after_insert")
                _set_lifecycle(eng.conn, oid, SUBMITTED)
                order = fetch_order(eng.conn, oid)
                if side == "buy":
                    _reserve_for_buy(eng, order, q0["notional"] + q0["fee"])
                    order = fetch_order(eng.conn, oid)
                _hook(eng, "after_submit")
                order = fetch_order(eng.conn, oid)

        # shared path: new order or remainder of a PARTIALLY_FILLED order
        raw = fill_price if fill_price is not None else limit_price
        raw = float(raw)
        order = fetch_order(eng.conn, order["id"])
        requested, filled_so_far, remaining = qty_state(order)
        if remaining <= 1e-12:
            if order.get("lifecycle") != FILLED:
                _set_lifecycle(eng.conn, order["id"], FILLED)
            if eng.conn.in_transaction:
                eng.conn.commit()
            return fetch_order(eng.conn, order["id"])
        if order.get("side") == "buy" and float(order.get("reserved_cash") or 0) <= 1e-15:
            q_res = _quote_costs(eng, "buy", raw, remaining)
            _reserve_for_buy(eng, order, q_res["notional"] + q_res["fee"])
            order = fetch_order(eng.conn, order["id"])
        _hook(eng, "before_sim")
        decision = _sim_decision(eng, remaining)
        if decision["action"] in ("reject", "cancel", "unknown"):
            life = {"reject": REJECTED, "cancel": CANCELLED, "unknown": UNKNOWN}[decision["action"]]
            extra = {"reason": decision.get("reason") or reason, "sim_ack": decision.get("sim_ack") or ""}
            if decision["action"] == "unknown":
                extra["sim_ack"] = decision.get("sim_ack") or "unknown"
            if decision["action"] in ("reject", "cancel"):
                _release_order_reserve(eng, fetch_order(eng.conn, order["id"]))
            _set_lifecycle(eng.conn, order["id"], life, **extra)
            _hook(eng, "after_ack")
            out_pre = fetch_order(eng.conn, order["id"])
            enqueue_outbox(eng.conn, {
                "order_id": out_pre["id"], "lifecycle": life,
                "idempotency_key": key, "status": out_pre["status"],
                "symbol": out_pre.get("symbol"), "side": out_pre.get("side"),
                "filled_qty": out_pre.get("filled_qty"),
                "fill_price": out_pre.get("fill_price"),
                "account_id": out_pre.get("account_id") or account_id,
                "ledger_hash": out_pre.get("ledger_hash"),
                "ledger_prev_hash": out_pre.get("ledger_prev_hash"),
            })
            _hook(eng, "after_outbox")
            eng.conn.commit()
            _hook(eng, "after_commit")
            out = fetch_order(eng.conn, order["id"])
            try:
                jrep = flush_outbox(eng)
                out = dict(out)
                out["journal_sync"] = "needs_review" if jrep.get("needs_review") else "ok"
                out["journal_report"] = jrep
            except JournalSyncError as je:
                out = dict(out)
                out["journal_sync"] = "failed"
                out["journal_error"] = str(je)
                out["journal_error_type"] = "JournalSyncError"
            return out

        # accepted by simulator — fill at most the remaining quantity
        _set_lifecycle(eng.conn, order["id"], ACKNOWLEDGED, sim_ack="accepted")
        _hook(eng, "after_ack")
        persisted = _persist_new_fill(eng, fetch_order(eng.conn, order["id"]), decision["fill_qty"], raw)
        _hook(eng, "after_fill_persist")
        live = fetch_order(eng.conn, order["id"])
        if not persisted.get("replayed"):
            q = persisted.get("quote") or {}
            fill_cost = float(q.get("notional") or 0) + float(q.get("fee") or 0)
            if fill_cost <= 1e-15:
                fq = persisted["fill"]
                fill_cost = float(fq["price"]) * float(fq["qty"]) + float(fq["fee"])
            _release_fill_reserve(
                eng, live, fill_cost, fully_done=persisted.get("life") == FILLED,
            )
            live = fetch_order(eng.conn, order["id"])
            if not int(persisted["fill"].get("cash_applied") or 0):
                _apply_fill_economics(eng, persisted["fill"], live)
                eng.conn.execute(
                    "UPDATE paper_fills SET cash_applied=1 WHERE id=?", (persisted["fill"]["id"],)
                )
        else:
            recover_unapplied_fills(eng)
        _hook(eng, "after_cash")
        if eng.conn.in_transaction:
            eng.conn.commit()
        _hook(eng, "after_commit")
        out = fetch_order(eng.conn, order["id"])
        try:
            jrep = flush_outbox(eng)
            out = dict(out)
            out["journal_sync"] = "needs_review" if jrep.get("needs_review") else "ok"
            out["journal_report"] = jrep
        except JournalSyncError as je:
            out = dict(out)
            out["journal_sync"] = "failed"
            out["journal_error"] = str(je)
            out["journal_error_type"] = "JournalSyncError"
        log = getattr(eng, "log", None)
        if log:
            try:
                log.info("FILL %s %s %s qty=%s px=%.6f", eng.market, side, symbol,
                         out.get("filled_qty"), float(out.get("fill_price") or 0))
            except Exception:
                pass
        return out
    except SimulatedCrash:
        if eng.conn.in_transaction:
            try:
                eng.conn.rollback()
            except Exception:
                pass
        raise
    except (IdempotencyConflict, InvalidIdempotencyKey, FillOversizeError, FillReplayConflict, OrderNotCancellable):
        raise
    except sqlite3.Error as e:
        try:
            if eng.conn.in_transaction:
                eng.conn.rollback()
        except Exception:
            pass
        hooks = getattr(eng, "test_hooks", None) or {}
        if hooks.get("record_persist_error"):
            try:
                eng.conn.execute("BEGIN IMMEDIATE")
                existing = order_by_key(eng.conn, eng.market, key, account_id)
                if existing:
                    _set_lifecycle(
                        eng.conn, existing["id"], PERSISTENCE_ERROR,
                        reason=f"persistence_error:{e}",
                    )
                    eng.conn.commit()
                    return fetch_order(eng.conn, existing["id"])
            except Exception:
                try:
                    eng.conn.rollback()
                except Exception:
                    pass
        return {
            "id": None,
            "status": _status_of(PERSISTENCE_ERROR),
            "lifecycle": PERSISTENCE_ERROR,
            "reason": f"persistence_error:{e}",
            "idempotency_key": key,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "filled_qty": 0,
        }


def _reject_new(eng, key, chash, symbol, side, qty, order_type, limit_price, strategy_id, reason, meta, extra=None):
    now = _utc()
    extra = extra or {}
    account_id = extra.get("account_id") or (meta or {}).get("account_id") or eng.market
    try:
        cur = eng.conn.execute(
            """INSERT INTO paper_orders
               (market, symbol, side, order_type, qty, requested_qty, limit_price, fill_price, filled_qty, status,
                strategy_id, reason, created_at_utc, meta_json, idempotency_key, lifecycle, content_hash, content_json, sim_ack,
                account_id, strategy_version, signal_ts, run_instance, logical_seq)
               VALUES (?,?,?,?,?,?,?,NULL,0,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eng.market, symbol, side, order_type, qty, qty, limit_price,
                _status_of(REJECTED), strategy_id, reason, now, json.dumps(meta),
                key, REJECTED, chash, extra.get("content_json") or "", "",
                account_id, extra.get("strategy_version") or "",
                extra.get("signal_ts") or "", extra.get("run_instance") or "",
                extra.get("logical_seq") if extra.get("logical_seq") is not None else "",
            ),
        )
        oid = int(cur.lastrowid)
        row = fetch_order(eng.conn, oid)
        enqueue_outbox(eng.conn, {
            "order_id": oid, "lifecycle": REJECTED, "idempotency_key": key,
            "status": row["status"], "symbol": symbol, "side": side,
            "filled_qty": 0, "fill_price": None, "account_id": account_id,
            "ledger_hash": row.get("ledger_hash"), "ledger_prev_hash": row.get("ledger_prev_hash"),
        })
        if eng.conn.in_transaction:
            eng.conn.commit()
        else:
            eng.conn.commit()
        out = fetch_order(eng.conn, oid)
        try:
            jrep = flush_outbox(eng)
            out = dict(out)
            out["journal_sync"] = "needs_review" if jrep.get("needs_review") else "ok"
        except JournalSyncError as je:
            out = dict(out)
            out["journal_sync"] = "failed"
            out["journal_error"] = str(je)
            out["journal_error_type"] = "JournalSyncError"
        return out
    except sqlite3.IntegrityError:
        if eng.conn.in_transaction:
            eng.conn.rollback()
        existing = order_by_key(eng.conn, eng.market, key, account_id)
        return existing or {"status": "rejected", "reason": reason, "idempotency_key": key}



def _lookup_order(eng, *, client_order_id=None, order_id=None, account_id=None) -> dict:
    if order_id is not None:
        return fetch_order(eng.conn, int(order_id))
    if not client_order_id:
        raise ValueError("client_order_id or order_id is required")
    from paper.idempotency import normalize_explicit_key
    key = normalize_explicit_key(client_order_id)
    aid = account_id or getattr(eng, "account_id", None) or eng.market
    found = order_by_key(eng.conn, eng.market, key, aid)
    if not found:
        raise LookupError(f"no order for key={key} account_id={aid}")
    return found


def cancel_remaining(eng, *, client_order_id=None, order_id=None, account_id=None, reason: str = "cancel_remaining") -> dict:
    """Cancel working remainder. Already-filled quantity is kept.

    UNKNOWN / ACKNOWLEDGED without a confirmed remainder are refused: they must
    not be treated as unfilled.
    """
    _entry_preflight(eng.conn)
    migrate_paper_idempotency(eng.conn)
    migrate_account_isolation(eng.conn)
    migrate_partial_fills(eng.conn)
    if not eng.conn.in_transaction:
        eng.conn.execute("BEGIN IMMEDIATE")
    order = _lookup_order(eng, client_order_id=client_order_id, order_id=order_id, account_id=account_id)
    life = order.get("lifecycle") or ""
    if life in (UNKNOWN, ACKNOWLEDGED):
        if eng.conn.in_transaction:
            eng.conn.rollback()
        raise OrderNotCancellable(
            f"refusing to cancel {life} order {order['id']}: not proven unfilled"
        )
    if life in (FILLED, REJECTED, CANCELLED, PERSISTENCE_ERROR):
        if eng.conn.in_transaction:
            eng.conn.commit()
        return order
    _release_order_reserve(eng, order)
    _set_lifecycle(eng.conn, order["id"], CANCELLED, reason=reason, sim_ack=order.get("sim_ack") or "")
    live = fetch_order(eng.conn, order["id"])
    enqueue_outbox(eng.conn, {
        "order_id": live["id"], "lifecycle": CANCELLED,
        "idempotency_key": live.get("idempotency_key"), "status": live["status"],
        "symbol": live.get("symbol"), "side": live.get("side"),
        "filled_qty": live.get("filled_qty"), "remaining_qty": live.get("remaining_qty"),
        "fill_price": live.get("fill_price"),
        "account_id": live.get("account_id"),
        "ledger_hash": live.get("ledger_hash"), "ledger_prev_hash": live.get("ledger_prev_hash"),
    })
    eng.conn.commit()
    out = fetch_order(eng.conn, order["id"])
    try:
        jrep = flush_outbox(eng)
        out = dict(out)
        out["journal_sync"] = "needs_review" if jrep.get("needs_review") else "ok"
    except JournalSyncError as je:
        out = dict(out)
        out["journal_sync"] = "failed"
        out["journal_error"] = str(je)
    return out


def apply_fill_event(
    eng,
    *,
    fill_event_id: str,
    qty: float,
    fill_price: float,
    client_order_id=None,
    order_id=None,
    account_id=None,
) -> dict:
    """Apply or replay a venue fill identified by a stable fill_event_id.

    Replay of the same id is a no-op for cash and positions. This is the safe
    recovery path for UNKNOWN (confirmed fills), not a blind resubmit.

    A confirmed fill that arrives after cancel/reject of the remainder is still
    booked (up to requested qty). The leftover remainder stays cancelled; a
    fill that consumes the last share marks the order FILLED. This refuses to
    pretend a confirmed fill never happened.
    """
    _entry_preflight(eng.conn)
    migrate_paper_idempotency(eng.conn)
    migrate_account_isolation(eng.conn)
    migrate_partial_fills(eng.conn)
    event_id = make_fill_event_id({"idempotency_key": "x"}, 0, fill_event_id)
    if not eng.conn.in_transaction:
        eng.conn.execute("BEGIN IMMEDIATE")
    existing_evt = lookup_fill_event(eng.conn, event_id)
    if existing_evt:
        if abs(float(existing_evt["qty"]) - float(qty)) > 1e-9:
            if eng.conn.in_transaction:
                eng.conn.rollback()
            raise FillReplayConflict(
                f"fill_event_id {event_id} exists with qty {existing_evt['qty']} != {qty}"
            )
        if eng.conn.in_transaction:
            eng.conn.commit()
        order = fetch_order(eng.conn, existing_evt["order_id"])
        return {"replayed": True, "fill": existing_evt, "order": order}
    try:
        order = _lookup_order(eng, client_order_id=client_order_id, order_id=order_id, account_id=account_id)
        prev_life = order.get("lifecycle") or ""
        raw = float(fill_price)
        persisted = _persist_new_fill(eng, order, float(qty), raw, fill_event_id=event_id)
        if persisted.get("replayed"):
            if eng.conn.in_transaction:
                eng.conn.commit()
            return {"replayed": True, "fill": persisted["fill"], "order": fetch_order(eng.conn, order["id"])}
        live = fetch_order(eng.conn, order["id"])
        q = persisted.get("quote") or {}
        fill_cost = float(q.get("notional") or 0) + float(q.get("fee") or 0)
        _release_fill_reserve(eng, live, fill_cost, fully_done=persisted.get("life") == FILLED)
        live = fetch_order(eng.conn, order["id"])
        if not int(persisted["fill"].get("cash_applied") or 0):
            _apply_fill_economics(eng, persisted["fill"], live)
            eng.conn.execute(
                "UPDATE paper_fills SET cash_applied=1 WHERE id=?", (persisted["fill"]["id"],)
            )
        live = fetch_order(eng.conn, order["id"])
        _, _, remaining_after = qty_state(live)
        if remaining_after <= 1e-12:
            if live.get("lifecycle") != FILLED:
                _set_lifecycle(eng.conn, order["id"], FILLED)
        elif prev_life == UNKNOWN:
            _set_lifecycle(eng.conn, order["id"], UNKNOWN, reason="unknown_remainder_after_confirmed_fill")
        elif prev_life in (CANCELLED, REJECTED):
            _set_lifecycle(
                eng.conn, order["id"], prev_life,
                reason=live.get("reason") or f"remainder_{prev_life.lower()}_after_late_fill",
            )
        eng.conn.commit()
    except Exception:
        if eng.conn.in_transaction:
            eng.conn.rollback()
        raise
    out_order = fetch_order(eng.conn, order["id"])
    try:
        jrep = flush_outbox(eng)
        extra = {"journal_sync": "needs_review" if jrep.get("needs_review") else "ok"}
    except JournalSyncError as je:
        extra = {"journal_sync": "failed", "journal_error": str(je)}
    return {"replayed": False, "fill": persisted["fill"], "order": {**out_order, **extra}}



_TERMINAL_RELEASE_LIFECYCLES = {FILLED, CANCELLED, REJECTED, PERSISTENCE_ERROR}


def account_ledger_tip_expected(conn, market: str, account_id: str) -> tuple[Optional[str], list[str]]:
    """Reconstruct this account's ledger tip from its own hashed orders.

    Each fill overwrites that order's ledger_hash, so intermediate prev
    hashes are not retained on other rows. The tip is therefore the
    ledger_hash on the most recently filled order of this account
    (filled_at_utc, then id). Does not read or rewrite paper_ledger_tips.
    """
    rows = conn.execute(
        """SELECT id, ledger_hash, ledger_prev_hash, filled_at_utc FROM paper_orders
           WHERE market=? AND account_id=?
             AND ledger_hash IS NOT NULL AND ledger_hash != ''
           ORDER BY filled_at_utc DESC, id DESC""",
        (market, account_id),
    ).fetchall()
    issues: list[str] = []
    if not rows:
        return GENESIS_HASH, issues
    hashes = {r["ledger_hash"] for r in rows}
    expected = rows[0]["ledger_hash"]
    if expected not in hashes:
        issues.append("expected_tip_not_in_order_hashes")
        return None, issues
    return expected, issues


def _original_reserve_from_events(conn, order_id) -> Optional[float]:
    if order_id is None:
        return None
    row = conn.execute(
        """SELECT reserved_delta FROM paper_account_events
           WHERE order_id=? AND event_type='reserve'
           ORDER BY id ASC LIMIT 1""",
        (order_id,),
    ).fetchone()
    if not row:
        return None
    return float(row["reserved_delta"] or 0)


def expected_order_reserved(eng, order: dict, fills: list[dict]) -> float:
    """Business-rule leftover reserve for one order.

    FILLED / CANCELLED / REJECTED / PERSISTENCE_ERROR must have released any
    leftover. UNKNOWN / ACKNOWLEDGED / working states keep original reserve
    minus the cost of cash-applied fills. Does not rewrite any row.
    """
    if (order.get("side") or "") != "buy":
        return 0.0
    life = order.get("lifecycle") or ""
    if life in _TERMINAL_RELEASE_LIFECYCLES:
        return 0.0
    own = [
        f for f in fills
        if f["order_id"] == order["id"] and int(f.get("cash_applied") or 0)
    ]
    fill_costs = sum(
        float(f["price"]) * float(f["qty"]) + float(f.get("fee") or 0) for f in own
    )
    orig = _original_reserve_from_events(eng.conn, order.get("id"))
    if orig is None:
        orig = float(order.get("reserved_cash") or 0) + fill_costs
    return max(0.0, orig - fill_costs)


def consistency_report(eng) -> dict[str, Any]:
    conn = eng.conn
    _entry_preflight(conn)
    migrate_paper_idempotency(conn)
    migrate_account_isolation(conn)
    migrate_partial_fills(conn)
    recover_unapplied_fills(eng)
    aid = getattr(eng, "account_id", None) or eng.market
    acct = fetch_account(conn, eng.market, aid)
    orders = [dict(r) for r in conn.execute(
        "SELECT * FROM paper_orders WHERE market=? AND account_id=?", (eng.market, aid)
    ).fetchall()]
    fills = [dict(r) for r in conn.execute(
        """SELECT f.* FROM paper_fills f JOIN paper_orders o ON o.id=f.order_id
           WHERE o.market=? AND o.account_id=?""",
        (eng.market, aid),
    ).fetchall()]
    n_keys = conn.execute(
        """SELECT COUNT(DISTINCT idempotency_key) AS c FROM paper_orders
           WHERE market=? AND account_id=? AND idempotency_key IS NOT NULL""",
        (eng.market, aid),
    ).fetchone()["c"]
    dup_keys = conn.execute(
        """SELECT idempotency_key, COUNT(*) c FROM paper_orders
           WHERE market=? AND account_id=? AND idempotency_key IS NOT NULL
           GROUP BY idempotency_key HAVING c>1""",
        (eng.market, aid),
    ).fetchall()
    # rebuild expected cash from seed + applied fills
    seed = float(acct["initial_capital"])
    cash_calc = seed
    pos_calc: dict[str, list[float]] = {}
    for f in sorted(fills, key=lambda x: x["id"]):
        if not f["cash_applied"]:
            continue
        o = next(x for x in orders if x["id"] == f["order_id"])
        qty, px, fee = float(f["qty"]), float(f["price"]), float(f["fee"])
        sym, side = o["symbol"], o["side"]
        if side == "buy":
            cash_calc -= px * qty + fee
            q0, a0 = pos_calc.get(sym, [0.0, 0.0])
            nq = q0 + qty
            na = (a0 * q0 + px * qty) / nq if nq else 0.0
            pos_calc[sym] = [nq, na]
        else:
            cash_calc += px * qty - fee
            q0, a0 = pos_calc.get(sym, [0.0, 0.0])
            pos_calc[sym] = [q0 - qty, a0]
    pos_calc = {s: v for s, v in pos_calc.items() if abs(v[0]) > 1e-12}
    positions = {p["symbol"]: float(p["qty"]) for p in eng.positions()}
    pos_ok = {s: abs(positions.get(s, 0) - pos_calc[s][0]) < 1e-8 for s in pos_calc}
    for s in positions:
        if s not in pos_ok:
            pos_ok[s] = abs(positions[s]) < 1e-12
    jpath = journal_path(eng)
    jrep = reconcile_journal(eng, repair=False)
    journal_rows = []
    if jpath and jpath.exists():
        from paper.journal_outbox import read_journal_lines
        parsed = read_journal_lines(jpath)
        journal_rows = parsed["events"]
    db_hashed = [o for o in orders if o.get("ledger_hash")]
    j_hashes = {r.get("ledger_hash") for r in journal_rows if r.get("ledger_hash")}
    db_hashes = {o["ledger_hash"] for o in db_hashed}
    extra_hashes = sorted(j_hashes - db_hashes)

    qty_mismatch = []
    for o in orders:
        s = sum(float(f["qty"]) for f in fills if f["order_id"] == o["id"])
        req, filled, rem = qty_state(o)
        if abs(filled - s) > 1e-8 or abs(rem - max(0.0, req - s)) > 1e-8:
            qty_mismatch.append({"order_id": o["id"], "filled_qty": filled, "fills_sum": s, "remaining_qty": rem})

    report = {
        "n_orders": len(orders),
        "n_fills": len(fills),
        "n_distinct_keys": n_keys,
        "duplicate_keys": [dict(r) for r in dup_keys],
        "cash_account": float(acct["cash"]),
        "cash_from_fills": cash_calc,
        "cash_match": abs(float(acct["cash"]) - cash_calc) < 1e-8,
        "positions_match": all(pos_ok.values()) if pos_ok else positions == {},
        "positions": positions,
        "positions_from_fills": {s: v[0] for s, v in pos_calc.items()},
        "journal_rows": len(journal_rows),
        "db_hashed_orders": len(db_hashed),
        "journal_subset_of_db": j_hashes <= db_hashes,
        "db_minus_journal": sorted(db_hashes - j_hashes),
        "journal_extras": extra_hashes,
        "journal_extra_events": jrep.get("extra") or [],
        "journal_missing_events": jrep.get("missing") or [],
        "journal_conflicts": jrep.get("conflicts") or [],
        "journal_needs_review": bool(jrep.get("needs_review")),
        "journal_duplicates": jrep.get("duplicate_in_jsonl") or [],
        "outbox_pending": conn.execute(
            "SELECT COUNT(*) AS c FROM paper_outbox WHERE jsonl_sync_status='pending'"
        ).fetchone()["c"],
        "n_conflicts": conn.execute(
            "SELECT COUNT(*) AS c FROM paper_idempotency_conflicts"
        ).fetchone()["c"],
        "qty_mismatch": qty_mismatch,
        "qty_consistent": not qty_mismatch,
        "note": "SQLite is authoritative; JSONL is an outbox-backed sidecar, not one atomic disk txn.",
    }

    stored_tip = tip_hash(conn, eng.market, aid)
    tip_expected, tip_issues = account_ledger_tip_expected(conn, eng.market, aid)
    reserved_account = float(acct.get("reserved_cash") or 0)
    reserved_from_orders = sum(float(o.get("reserved_cash") or 0) for o in orders)
    reserved_expected = sum(expected_order_reserved(eng, o, fills) for o in orders)
    reserved_issues: list[str] = []
    if abs(reserved_account - reserved_from_orders) >= 1e-8:
        reserved_issues.append("account_vs_orders")
    if abs(reserved_account - reserved_expected) >= 1e-8:
        reserved_issues.append("account_vs_expected")
    if abs(reserved_from_orders - reserved_expected) >= 1e-8:
        reserved_issues.append("orders_vs_expected")

    report.update({
        "tip": stored_tip,
        "tip_expected": tip_expected,
        "tip_match": bool(tip_expected is not None and stored_tip == tip_expected),
        "tip_issues": tip_issues,
        "reserved_account": reserved_account,
        "reserved_from_orders": reserved_from_orders,
        "reserved_expected": reserved_expected,
        "reserved_match": not reserved_issues,
        "reserved_issues": reserved_issues,
        "account_id": aid,
    })
    return report
