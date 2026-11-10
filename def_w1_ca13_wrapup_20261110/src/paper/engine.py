"""
Local paper-trading engine skeleton.

Enforces RULES risk limits:
- 1% risk per trade
- 2% daily loss pause
- 10% drawdown stop
- per-asset caps
- no averaging down
- no leverage / no short by default
- kill switch: stale data, slippage spike, 3 consecutive losses

PAPER ONLY — never connects to real broker APIs.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import load_config
from common.db import get_conn
from common.logging_util import job_logger
from paper.idempotency import InvalidIdempotencyKey, migrate_paper_idempotency
from paper.account_isolation import (
    AccountNotFound,
    InvalidAccountId,
    fetch_account,
    migrate_account_isolation,
    normalize_account_id,
    refuse_official_db,
)
from paper.order_txn import apply_fill_event, cancel_remaining, consistency_report, recover_unapplied_fills, submit_idempotent
from paper.journal_outbox import flush_outbox

log = job_logger("paper_engine")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class RiskState:
    status: str
    reason: str = ""


class PaperEngine:
    def __init__(self, market: str, db_path: Optional[Path] = None, account_id: Optional[str] = None):
        assert market in ("us", "crypto")
        self.market = market
        self.cfg = load_config()
        self.mcfg = self.cfg["markets"][market]
        self.risk = self.cfg["risk"]
        self.db_path = Path(db_path) if db_path is not None else None
        self.conn = get_conn(db_path, timeout=30.0, check_same_thread=False)
        try:
            self.conn.isolation_level = None  # explicit BEGIN IMMEDIATE / COMMIT
            # DEF-W1 CA-1: refuse the official desk.sqlite (path / hardlink alias / sidecars / uncertain identity)
            # before the first migration statement; no migration runs on a refused connection.
            refuse_official_db(self.conn)
            migrate_paper_idempotency(self.conn)
            migrate_account_isolation(self.conn)
        except BaseException:
            # A refused / failed construction leaves no open connection behind (no partial engine).
            try:
                self.conn.close()
            except Exception:
                pass
            raise
        self.account_id = normalize_account_id(account_id if account_id is not None else market)
        self.test_hooks: dict = {}
        self.log = log

    def resolve_account_id(self, account_id: Optional[str] = None) -> str:
        if account_id is None:
            return self.account_id
        return normalize_account_id(account_id)

    def account(self, account_id: Optional[str] = None) -> dict[str, Any]:
        aid = self.resolve_account_id(account_id)
        try:
            return fetch_account(self.conn, self.market, aid)
        except AccountNotFound as e:
            raise RuntimeError(
                f"No paper account for {self.market}/{aid}; seed or ensure_paper_account first"
            ) from e

    def positions(self, account_id: Optional[str] = None) -> list[dict[str, Any]]:
        aid = self.resolve_account_id(account_id)
        rows = self.conn.execute(
            "SELECT * FROM paper_positions WHERE market=? AND account_id=?",
            (self.market, aid),
        ).fetchall()
        return [dict(r) for r in rows]

    def _set_status(self, status: str, notes: str = "", account_id: Optional[str] = None) -> None:
        aid = self.resolve_account_id(account_id)
        self.conn.execute(
            "UPDATE paper_accounts SET status=?, updated_at_utc=?, notes=? WHERE market=? AND account_id=?",
            (status, _utc_now(), notes, self.market, aid),
        )
        if not self.conn.in_transaction:
            self.conn.commit()

    def check_kill_switches(
        self,
        *,
        data_stale: bool = False,
        slippage_spike: bool = False,
        account_id: Optional[str] = None,
    ) -> RiskState:
        aid = self.resolve_account_id(account_id)
        acct = self.account(aid)
        if acct["status"] == "kill_switch":
            return RiskState("kill_switch", acct.get("notes") or "already killed")

        if data_stale:
            self._set_status("kill_switch", "stale data", account_id=aid)
            return RiskState("kill_switch", "stale data")
        if slippage_spike:
            self._set_status("kill_switch", "slippage spike", account_id=aid)
            return RiskState("kill_switch", "slippage spike")

        # consecutive losses from recent filled sells vs buys — simplified via last orders
        orders = self.conn.execute(
            """SELECT side, fill_price, qty, status FROM paper_orders
               WHERE market=? AND account_id=? AND status='filled' ORDER BY id DESC LIMIT 20""",
            (self.market, aid),
        ).fetchall()
        # reconstruct last closed round-trips roughly: look at consecutive sell PnL markers in reason
        losses_in_a_row = 0
        # Use equity curve day losses + order reasons tagged pnl
        recent = self.conn.execute(
            """SELECT meta_json FROM paper_orders
               WHERE market=? AND account_id=? AND side='sell' AND status='filled' ORDER BY id DESC LIMIT 10""",
            (self.market, aid),
        ).fetchall()
        for r in recent:
            meta = {}
            if r["meta_json"]:
                try:
                    meta = json.loads(r["meta_json"])
                except Exception:
                    meta = {}
            pnl = meta.get("pnl_pct")
            if pnl is None:
                break
            if pnl < 0:
                losses_in_a_row += 1
            else:
                break
        if losses_in_a_row >= int(self.risk["max_consecutive_losses"]):
            self._set_status("kill_switch", f"{losses_in_a_row} consecutive losses", account_id=aid)
            return RiskState("kill_switch", f"{losses_in_a_row} consecutive losses")

        # drawdown stop
        peak = float(acct["peak_equity"])
        equity = float(acct["equity"])
        if peak > 0:
            dd = (peak - equity) / peak
            if dd >= float(self.risk["account_drawdown_stop_pct"]) / 100.0:
                self._set_status("stopped_drawdown", f"drawdown {dd:.2%}", account_id=aid)
                return RiskState("stopped_drawdown", f"drawdown {dd:.2%}")

        return RiskState(acct["status"], "")

    def _daily_pnl_pct(self, account_id: Optional[str] = None) -> float:
        """Approx daily PnL vs start-of-day equity using equity curve."""
        # Asia/Shanghai calendar day
        aid = self.resolve_account_id(account_id)
        rows = self.conn.execute(
            """SELECT ts_utc, equity FROM paper_equity_curve
               WHERE market=? AND account_id=? ORDER BY id DESC LIMIT 500""",
            (self.market, aid),
        ).fetchall()
        if not rows:
            return 0.0
        import pytz
        from datetime import datetime

        tz = pytz.timezone("Asia/Shanghai")
        today = datetime.now(tz).date()
        todays = []
        for r in rows:
            ts = datetime.fromisoformat(r["ts_utc"].replace("Z", "+00:00"))
            if ts.astimezone(tz).date() == today:
                todays.append(float(r["equity"]))
        if len(todays) < 1:
            return 0.0
        # rows are DESC; last in list is earliest today if we reverse
        todays = list(reversed(todays))
        start = todays[0]
        end = float(self.account(aid)["equity"])
        if start <= 0:
            return 0.0
        return (end - start) / start

    def size_order(self, symbol: str, side: str, price: float, stop_distance_pct: float) -> float:
        """Risk 1% of equity / stop distance → qty. Caps by per-asset weight."""
        if self.risk.get("no_leverage", True) is False:
            raise RuntimeError("Leverage disabled by RULES")
        acct = self.account()
        equity = float(acct["equity"])
        risk_pct = float(self.risk["risk_per_trade_pct"]) / 100.0
        stop_distance_pct = max(stop_distance_pct, 1e-4)
        risk_dollars = equity * risk_pct
        qty = risk_dollars / (price * stop_distance_pct)

        # cash / no leverage cap
        if side == "buy":
            max_by_cash = float(acct["cash"]) / price
            qty = min(qty, max_by_cash)

        # per-asset cap
        cap_pct = float(self.mcfg["per_asset_cap_pct"]) / 100.0
        max_notional = equity * cap_pct
        qty = min(qty, max_notional / price)

        # no averaging down: if already long and buy, reject extra if price < avg
        pos = self.conn.execute(
            "SELECT * FROM paper_positions WHERE market=? AND account_id=? AND symbol=?",
            (self.market, self.account_id, symbol),
        ).fetchone()
        if side == "buy" and pos and float(pos["qty"]) > 0:
            if self.risk.get("no_averaging_down", True) and price < float(pos["avg_price"]):
                log.warning("Averaging down blocked for %s", symbol)
                return 0.0
            # also block increasing risk after losses — if underwater, no add
            if self.risk.get("no_risk_increase_after_loss", True) and price < float(pos["avg_price"]):
                return 0.0

        return max(0.0, float(qty))

    def submit(
        self,
        symbol: str,
        side: str,
        qty: float,
        order_type: str = "market",
        limit_price: Optional[float] = None,
        fill_price: Optional[float] = None,
        strategy_id: Optional[int] = None,
        reason: str = "",
        meta: Optional[dict] = None,
        data_stale: bool = False,
        slippage_spike: bool = False,
        client_order_id: Optional[str] = None,
        account_id: Optional[str] = None,
    ) -> dict[str, Any]:
        return submit_idempotent(
            self,
            symbol=symbol,
            side=side,
            qty=qty,
            order_type=order_type,
            limit_price=limit_price,
            fill_price=fill_price,
            strategy_id=strategy_id,
            reason=reason,
            meta=meta,
            data_stale=data_stale,
            slippage_spike=slippage_spike,
            client_order_id=client_order_id,
            account_id=account_id,
        )

    def cancel_remaining(
        self,
        *,
        client_order_id: Optional[str] = None,
        order_id: Optional[int] = None,
        account_id: Optional[str] = None,
        reason: str = "cancel_remaining",
    ) -> dict[str, Any]:
        return cancel_remaining(
            self,
            client_order_id=client_order_id,
            order_id=order_id,
            account_id=account_id,
            reason=reason,
        )

    def apply_fill_event(
        self,
        *,
        fill_event_id: str,
        qty: float,
        fill_price: float,
        client_order_id: Optional[str] = None,
        order_id: Optional[int] = None,
        account_id: Optional[str] = None,
    ) -> dict[str, Any]:
        return apply_fill_event(
            self,
            fill_event_id=fill_event_id,
            qty=qty,
            fill_price=fill_price,
            client_order_id=client_order_id,
            order_id=order_id,
            account_id=account_id,
        )

    def recover(self) -> dict[str, Any]:
        """Re-apply persisted fills that never updated cash/positions and flush outbox."""
        n = recover_unapplied_fills(self)
        journal = {"journal_sync": "ok"}
        try:
            journal = flush_outbox(self)
        except Exception as e:
            journal = {"journal_sync": "failed", "journal_error": str(e), "journal_error_type": type(e).__name__}
        return {"recovered_fills": n, "journal": journal, **self.account()}

    def consistency(self) -> dict[str, Any]:
        return consistency_report(self)

    def mark_to_market(self, marks: dict[str, float]) -> dict[str, Any]:
        """marks: symbol -> last price"""
        acct = self.account()
        cash = float(acct["cash"])
        equity = cash
        for p in self.conn.execute(
            "SELECT symbol, qty FROM paper_positions WHERE market=? AND account_id=?",
            (self.market, self.account_id),
        ).fetchall():
            px = marks.get(p["symbol"])
            if px is None:
                continue
            equity += float(p["qty"]) * float(px)
        peak = max(float(acct["peak_equity"]), equity)
        now = _utc_now()
        dd = (peak - equity) / peak if peak else 0.0
        self.conn.execute(
            """UPDATE paper_accounts SET equity=?, peak_equity=?, updated_at_utc=?
               WHERE market=? AND account_id=?""",
            (equity, peak, now, self.market, self.account_id),
        )
        self.conn.execute(
            """INSERT INTO paper_equity_curve (market, account_id, ts_utc, cash, equity, drawdown_pct)
               VALUES (?,?,?,?,?,?)""",
            (self.market, self.account_id, now, cash, equity, dd),
        )
        self.conn.commit()
        self.check_kill_switches()
        return self.account()

    def _reject(self, symbol, side, qty, order_type, limit_price, strategy_id, reason, *, idempotency_key=None, account_id=None):
        """Legacy helper. Refuses unkeyed inserts so DB constraints cannot be bypassed."""
        if idempotency_key is None or not str(idempotency_key).strip() or account_id is None or not str(account_id).strip():
            raise InvalidIdempotencyKey("_reject requires non-empty idempotency_key and account_id")
        now = _utc_now()
        cur = self.conn.execute(
            """INSERT INTO paper_orders
               (market, symbol, side, order_type, qty, limit_price, fill_price, filled_qty, status,
                strategy_id, reason, created_at_utc, idempotency_key, account_id, lifecycle)
               VALUES (?,?,?,?,?,?,NULL,0,'rejected',?,?,?,?,?,?)""",
            (self.market, symbol, side, order_type, qty, limit_price, strategy_id, reason, now,
             str(idempotency_key).strip(), str(account_id).strip(), "REJECTED"),
        )
        self.conn.commit()
        log.warning("REJECT %s %s %s: %s", self.market, side, symbol, reason)
        return dict(self.conn.execute("SELECT * FROM paper_orders WHERE id=?", (cur.lastrowid,)).fetchone())
