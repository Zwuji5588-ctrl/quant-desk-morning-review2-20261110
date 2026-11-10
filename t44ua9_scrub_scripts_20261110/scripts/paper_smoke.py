#!/usr/bin/env python3
"""Smoke-test paper engine risk gates on a NEW simulated database (no claim of alpha).

t44ua9: requires --sim-db PATH (a new file); no default / official DB, no real-holdings seeding.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sqlite3
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common.db import get_conn, init_db, seed_paper_accounts
from common.paths import PATHS
from common.config import load_config
from paper.account_isolation import is_official_desk_db, refuse_official_db
from paper.engine import PaperEngine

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


def main(argv=None) -> int:
    target = _parse_sim_db(argv, "Smoke-test paper engine risk gates on a NEW simulated database.")
    cfg = load_config()

    def work(tmp: Path) -> None:
        init_db(tmp)
        conn = get_conn(tmp)
        try:
            seed_paper_accounts(conn, cfg["markets"]["us"]["paper_capital"], cfg["markets"]["crypto"]["paper_capital"])
        finally:
            conn.close()
        eng = PaperEngine("us", db_path=tmp)
        try:
            # size a buy with 5% stop
            px = 100.0
            qty = eng.size_order("SPY", "buy", px, stop_distance_pct=0.05)
            print("sized_qty", qty)
            order = eng.submit("SPY", "buy", qty, order_type="market", fill_price=px, reason="smoke")
            print("order_status", order["status"], "fill", order.get("fill_price"))
            # averaging down should block
            qty2 = eng.size_order("SPY", "buy", px * 0.9, stop_distance_pct=0.05)
            print("avg_down_qty_should_be_0", qty2)
            # short reject
            bad = eng.submit("SPY", "sell", qty + 10, fill_price=px, reason="smoke_short")
            print("short_reject", bad["status"], bad["reason"])
            print("account", eng.account())
        finally:
            eng.conn.close()

    build_sim_db_atomically(target, work)
    print(f"simulated DB: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
