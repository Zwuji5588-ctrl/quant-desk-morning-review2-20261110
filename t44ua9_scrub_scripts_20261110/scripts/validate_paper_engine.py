#!/usr/bin/env python3
"""Run paper scenario validation on a NEW simulated database, then reset its accounts to clean 10k.

t44ua9: requires --sim-db PATH (a new file). Never uses the official desk.sqlite or any default DB, never seeds real
holdings, never writes into the repository's reports/ directory: the two JSON reports are written next to the
simulated DB as <sim-db>.paper_engine_validation.json and <sim-db>.paper_engine_validation_summary.json.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common.config import load_config, read_rules_text
from common.db import get_conn, init_db, seed_paper_accounts
from common.paths import PATHS
from paper.account_isolation import is_official_desk_db, refuse_official_db
from paper.engine import PaperEngine
from paper.scenarios import submit_with_fill_mode

# ---------------------------------------------------------------------------------------------------------------
# t44ua9: explicit simulated database only (same block in init_desk.py / paper_smoke.py / validate_paper_engine.py).
# - --sim-db PATH is required and must name a NEW file; there is no default and no fallback to desk.sqlite, to the
#   repository's db/ directory, to research.sqlite / paper_sim.sqlite (CA-2 not implemented) or to any other DB.
# - Refused before anything is opened (stat/lexists only): missing/empty path, missing parent directory, a path in
#   the official db/ directory or in this checkout's db/ directory, an existing file or -wal/-shm/-journal sidecar,
#   and any path the account-isolation identity check classifies as (possibly) official - fail closed when uncertain.
# - All work happens in a temporary sibling file; only on success it is checkpointed to a single file and linked into
#   place without overwriting (os.link). On any exception the temporary files are removed: no partial write remains.
# ---------------------------------------------------------------------------------------------------------------
_OFFICIAL_DB_DIR = Path("/workspace/quant-desk/db")


def _refuse(msg: str) -> "NoReturn":
    print(f"refusing: {msg}", file=sys.stderr)
    raise SystemExit(2)


def _sidecars(p: Path) -> list[str]:
    return [str(p) + s for s in ("", "-wal", "-shm", "-journal")]


def resolve_new_sim_db(arg: Optional[str]) -> Path:
    if not arg:
        _refuse("--sim-db PATH is required (an explicit path to a NEW simulated database); "
                "there is no default database and no fallback to desk.sqlite or any other database")
    p = Path(arg).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    if not p.parent.is_dir():
        _refuse(f"--sim-db parent directory does not exist: {p.parent}")
    target = Path(os.path.realpath(p.parent)) / p.name
    for forbidden in (_OFFICIAL_DB_DIR, PATHS["db"]):
        fdir = os.path.realpath(forbidden)
        if str(target.parent) == fdir or str(target).startswith(fdir + os.sep):
            _refuse(f"--sim-db must not be inside the desk db directory {fdir}")
    for s in _sidecars(target):
        if os.path.lexists(s):
            _refuse(f"--sim-db must be a NEW file; already exists: {s}")
    stale = sorted(f.name for f in target.parent.iterdir() if f.name.startswith(target.name + "."))
    if stale:
        _refuse(f"--sim-db companion files already exist next to the target (e.g. {stale[0]})")
    if is_official_desk_db(target) or is_official_desk_db(p):
        _refuse("--sim-db is (or may be) the official desk database; identity check failed closed")
    return target


def build_sim_db_atomically(target: Path, work) -> None:
    """Run ``work(tmp_path)`` on a temporary sibling; link the finished single-file DB and its companion files
    (e.g. the journal ``<db>.ledger.jsonl``) to the target names without overwriting (os.link). On any exception every
    temporary file and every file linked by this call is removed, so no partial write remains."""
    tmp = target.with_name(f".{target.name}.tmp-{os.getpid()}-{secrets.token_hex(4)}")

    def tmp_files():
        return sorted(f for f in tmp.parent.iterdir() if f.name == tmp.name or f.name.startswith(tmp.name + ".")
                      or f.name.startswith(tmp.name + "-"))

    if tmp_files():
        _refuse(f"temporary path already exists: {tmp}")
    linked: list = []
    try:
        work(tmp)
        conn = sqlite3.connect(str(tmp))
        try:
            refuse_official_db(conn)
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.execute("PRAGMA journal_mode=DELETE")
        finally:
            conn.close()
        for s in _sidecars(tmp)[1:]:
            if os.path.lexists(s):
                raise RuntimeError(f"simulated DB not finalised to a single file: {s}")
        companions = [f for f in tmp_files() if f.name.startswith(tmp.name + ".")]
        os.link(tmp, target)          # fails if target appeared meanwhile: never overwrites
        linked.append(target)
        for f in companions:
            dest = target.with_name(target.name + f.name[len(tmp.name):])
            os.link(f, dest)
            linked.append(dest)
    except BaseException:
        for p in linked:
            try:
                os.unlink(p)
            except FileNotFoundError:
                pass
        raise
    finally:
        for f in tmp_files():
            try:
                os.unlink(f)
            except FileNotFoundError:
                pass


def _parse_sim_db(argv, description: str) -> Path:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--sim-db", default=None, help="path of a NEW simulated SQLite database (required; no default)")
    args = ap.parse_args(argv)
    return resolve_new_sim_db(args.sim_db)
# ---------------------------------------------------------------------------------------------------------------


def reset_paper(db_path: Path) -> None:
    conn = get_conn(db_path)
    try:
        for t in ("paper_orders", "paper_positions", "paper_equity_curve"):
            conn.execute(f"DELETE FROM {t}")
        conn.execute("DELETE FROM paper_accounts")
        conn.commit()
        cfg = load_config()
        seed_paper_accounts(conn, cfg["markets"]["us"]["paper_capital"], cfg["markets"]["crypto"]["paper_capital"])
    finally:
        conn.close()


def _write_new(path: Path, text: str) -> None:
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)   # never overwrite
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def main(argv=None) -> int:
    target = _parse_sim_db(argv, "Run paper scenario validation on a NEW simulated database.")
    out = target.with_name(target.name + ".paper_engine_validation.json")
    summary_path = target.with_name(target.name + ".paper_engine_validation_summary.json")
    for p in (out, summary_path):
        if os.path.lexists(p):
            _refuse(f"report file already exists: {p}")
    read_rules_text()
    report = {"us": [], "crypto": []}
    after: dict = {}

    def work(tmp: Path) -> None:
        init_db(tmp)
        reset_paper(tmp)
        for market in ("us", "crypto"):
            eng = PaperEngine(market, db_path=tmp)
            try:
                sym = "SPY" if market == "us" else "BTC"
                px = 100.0 if market == "us" else 50000.0
                # full
                o = eng.submit(sym, "buy", eng.size_order(sym, "buy", px, 0.05) or (5 if market=="us" else 0.01), fill_price=px, reason="validate_full")
                report[market].append({"step": "full_buy", "status": o["status"], "fee": o.get("fee"), "slip": o.get("slippage_cost"), "cash": eng.account()["cash"]})
                # unfilled
                o = submit_with_fill_mode(eng, symbol=sym, side="buy", qty=1, raw_price=px, mode="unfilled")
                report[market].append({"step": "unfilled", "status": o["status"]})
                # partial
                o = submit_with_fill_mode(eng, symbol=("QQQ" if market=="us" else "ETH"), side="buy", qty=(8 if market=="us" else 0.05), raw_price=(50 if market=="us" else 3000), mode="partial")
                report[market].append({"step": "partial", "status": o["status"], "filled_qty": o.get("filled_qty")})
                # gap
                o = submit_with_fill_mode(eng, symbol=("MSFT" if market=="us" else "BNB"), side="buy", qty=(2 if market=="us" else 0.2), raw_price=(80 if market=="us" else 400), mode="gap_down", gap_pct=0.03)
                report[market].append({"step": "gap_down", "status": o["status"], "fill": o.get("fill_price")})
                # reject short
                o = eng.submit(sym, "sell", 1e9, fill_price=px, reason="validate_short")
                report[market].append({"step": "short_reject", "status": o["status"], "reason": o.get("reason")})
                # stale
                o = submit_with_fill_mode(eng, symbol=sym, side="buy", qty=1, raw_price=px, mode="stale")
                report[market].append({"step": "stale", "status": o["status"], "acct": eng.account()["status"]})
                report[market].append({"step": "final_before_reset", "account": eng.account(), "orders": eng.conn.execute("SELECT COUNT(*) c FROM paper_orders WHERE market=?", (market,)).fetchone()["c"]})
            finally:
                eng.conn.close()
        reset_paper(tmp)
        conn = get_conn(tmp)
        try:
            after["accounts"] = [dict(r) for r in conn.execute("SELECT market,cash,equity,status FROM paper_accounts")]
            after["orders"] = conn.execute("SELECT COUNT(*) c FROM paper_orders").fetchone()["c"]
        finally:
            conn.close()

    build_sim_db_atomically(target, work)

    # unit tests (they use their own temporary databases)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(ROOT / "tests" / "test_paper_engine.py"), "-q"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    test_out = {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    _write_new(out, json.dumps(report, indent=2, default=str))
    summary = {"sim_db": str(target), "scenario_report": str(out), "pytest": test_out,
               "accounts_after_reset": after["accounts"], "orders_after_reset": after["orders"]}
    _write_new(summary_path, json.dumps(summary, indent=2))
    print(json.dumps({"pytest_rc": proc.returncode, "accounts": after["accounts"], "orders_after_reset": after["orders"]}, indent=2))
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        return proc.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
