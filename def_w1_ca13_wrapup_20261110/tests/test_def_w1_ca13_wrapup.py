"""t44ua8：DEF-W1 CA-1/CA-3 收尾的针对性测试（全部为 tmp 中新建的合成数据库）。

- W：seed_real_holdings 已删除硬编码持仓：失败关闭（抛 RealHoldingsSeedRemoved），不执行任何语句、不写入；
  函数体内没有任何数值常量或 INSERT（AST 检查——测试本身不含任何持仓数值）。
- P：migrate_partial_fills 在自身任何语句之前拒绝正式库（原路径 / 硬链接别名 / 活动 WAL / 正式 -wal 硬链接 /
  身份不确定）；普通独立库成功、重复调用；**没有**“调用方事务即拒绝”规则：在调用方事务内加入该事务、
  不提交，调用方可回滚。
- C：调用方事务拒绝使用专用异常 CallerTransactionOpen（migrate_paper_idempotency + 4 个 order_txn 入口），
  它不是 OfficialDatabaseForbidden；同时存在正式库身份问题时先报告身份（OfficialDatabaseForbidden）。
正式库替身：monkeypatch paper.account_isolation.OFFICIAL_DESK_DB 指向 tmp 下的合成 desk.sqlite。
"""
from __future__ import annotations

import ast
import hashlib
import inspect
import os
import re
import sqlite3
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import common.db as DBM  # noqa: E402
import paper.account_isolation as AI  # noqa: E402
import paper.idempotency as IDEMP  # noqa: E402
import paper.partial_fills as PF  # noqa: E402
from common.db import get_conn, init_db, seed_paper_accounts  # noqa: E402
from paper.account_isolation import OfficialDatabaseForbidden  # noqa: E402
from paper.engine import PaperEngine  # noqa: E402

REAL_DIR = "/workspace/quant-desk/db"
WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|BEGIN|COMMIT|END|SAVEPOINT|RELEASE)\b"
                   r"|PRAGMA\s+journal_mode", re.I)


def CTO():
    return IDEMP.CallerTransactionOpen


def _tmp(p):
    rp = os.path.realpath(p)
    assert rp.startswith("/tmp/") and not rp.startswith(REAL_DIR), rp
    return p


@pytest.fixture(autouse=True)
def official(monkeypatch, tmp_path):
    off = _tmp(tmp_path / "synthetic_formal/quant-desk/db/desk.sqlite")
    off.parent.mkdir(parents=True)
    init_db(off)
    c = get_conn(off); seed_paper_accounts(c, 10000, 10000); c.commit(); c.close()
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    return off


def fresh(tmp_path, name="work"):
    db = _tmp(tmp_path / f"{name}/desk.sqlite")
    db.parent.mkdir(parents=True, exist_ok=True)
    init_db(db)
    c = get_conn(db); seed_paper_accounts(c, 10000, 10000); c.commit(); c.close()
    return db


def fstate(p):
    out = {}
    for s in ("", "-wal", "-shm"):
        q = str(p) + s
        out[s or "main"] = hashlib.sha256(open(q, "rb").read()).hexdigest() if os.path.exists(q) else None
    return out


def dump(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
    finally:
        c.close()


def traced(conn, fn):
    stmts = []
    conn.set_trace_callback(stmts.append)
    tc0 = conn.total_changes
    try:
        fn(); out = "ok"
    except Exception as e:  # noqa: BLE001
        out = e
    finally:
        conn.set_trace_callback(None)
    return out, stmts, conn.total_changes - tc0


def writes(stmts):
    return [s for s in stmts if WRITE.search(s)]


# ================================================================== W：seed_real_holdings
def test_W1_seed_real_holdings_fails_closed_and_writes_nothing(tmp_path):
    db = fresh(tmp_path)
    d0 = dump(db)
    conn = get_conn(db)
    out, stmts, d = traced(conn, lambda: DBM.seed_real_holdings(conn))
    assert type(out).__name__ == "RealHoldingsSeedRemoved" and isinstance(out, RuntimeError), out
    assert stmts == [] and d == 0 and not conn.in_transaction          # not a single statement executed
    assert conn.execute("SELECT COUNT(*) FROM real_holdings").fetchone()[0] == 0
    conn.close()
    assert dump(db) == d0


def test_W2_seed_real_holdings_source_has_no_data_literals():
    """AST of the function: no numeric constants, no SQL, no tuple/list rows (no replacement / placeholder data)."""
    src = textwrap.dedent(inspect.getsource(DBM.seed_real_holdings))
    fn = ast.parse(src).body[0]
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    code = "\n".join(ast.unparse(n) for n in body)      # prose in the docstring is not code
    calls = [n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
    assert not set(calls) & {"execute", "executemany", "executescript", "commit"}, calls
    nums = [n for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))
            and not isinstance(n.value, bool)]
    assert nums == [], [ast.dump(n) for n in nums]
    assert not any(isinstance(n, (ast.List, ast.Tuple)) for n in ast.walk(fn))
    assert "INSERT" not in code.upper() and "EXECUTE" not in code.upper()


def test_W3_real_holdings_schema_kept(tmp_path):
    db = fresh(tmp_path)
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cols = [r[1] for r in c.execute("PRAGMA table_info(real_holdings)")]
    c.close()
    assert cols == ["id", "captured_at_utc", "asset", "quantity", "approx_cny", "venue", "notes"]


# ================================================================== P：migrate_partial_fills
def _call_pf(path):
    c = sqlite3.connect(str(path))
    try:
        out, stmts, d = traced(c, lambda: PF.migrate_partial_fills(c))
        return out, stmts, d, c.in_transaction
    finally:
        c.close()


@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
def test_P1_partial_fills_refuses_official_before_any_statement(official, tmp_path, target):
    path = official
    if target == "hardlink_alias":
        path = _tmp(tmp_path / "elsewhere/alias.sqlite"); path.parent.mkdir(); os.link(official, path)
    d0, f0 = dump(official), fstate(official)
    out, stmts, d, in_tx = _call_pf(path)
    assert isinstance(out, OfficialDatabaseForbidden), out
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0 and not in_tx, stmts
    assert dump(official) == d0 and fstate(official) == f0
    if target == "hardlink_alias":
        assert not os.path.exists(str(path) + "-wal")


def test_P2_partial_fills_live_wal_untouched(official, tmp_path):
    h = sqlite3.connect(official)
    h.execute("PRAGMA wal_autocheckpoint=0")
    h.execute("UPDATE paper_accounts SET notes='WAL-FRAME' WHERE market='us' AND account_id='us'"); h.commit()
    try:
        f0 = fstate(official)
        out, stmts, d, _ = _call_pf(official)
        assert isinstance(out, OfficialDatabaseForbidden) and writes(stmts) == [] and d == 0
        assert fstate(official) == f0
        # independent DB whose -wal is a hard link of the official -wal
        db = _tmp(tmp_path / "ind/x.sqlite"); db.parent.mkdir()
        c = sqlite3.connect(db); c.execute("CREATE TABLE paper_orders(id INTEGER PRIMARY KEY)"); c.commit(); c.close()
        os.link(str(official) + "-wal", str(db) + "-wal")
        out, stmts, d, _ = _call_pf(db)
        assert isinstance(out, OfficialDatabaseForbidden) and writes(stmts) == [] and d == 0
        assert fstate(official) == f0
        assert h.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0] == "WAL-FRAME"
    finally:
        h.close()


def test_P3_partial_fills_identity_uncertain_fails_closed(official, tmp_path, monkeypatch):
    db = fresh(tmp_path)
    d0 = dump(db)
    for s in ("", "-wal", "-shm"):
        if os.path.exists(str(official) + s):
            os.remove(str(official) + s)
    monkeypatch.setenv("QD_ALLOW_OFFICIAL", "1")
    out, stmts, d, _ = _call_pf(db)
    assert isinstance(out, OfficialDatabaseForbidden) and writes(stmts) == [] and d == 0
    assert dump(db) == d0


def test_P4_partial_fills_independent_db_success_and_repeat(tmp_path):
    db = fresh(tmp_path)
    c = sqlite3.connect(str(db))
    r1 = PF.migrate_partial_fills(c); r2 = PF.migrate_partial_fills(c)
    assert r1["status"] == r2["status"] == "ok" and not c.in_transaction
    assert "remaining_qty" in {r[1] for r in c.execute("PRAGMA table_info(paper_orders)")}
    assert "uq_paper_fills_event_id" in {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    c.close()


@pytest.mark.parametrize("mode", ["explicit", "immediate"])
def test_P5_partial_fills_has_no_caller_tx_rule_joins_and_does_not_commit(tmp_path, mode):
    """Inside a caller transaction it neither refuses nor commits: its additive work joins the caller's
    transaction; after the caller's rollback nothing remains."""
    db = fresh(tmp_path)                       # init_db does not run migrate_partial_fills: remaining_qty absent
    ro = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    assert "remaining_qty" not in {r[1] for r in ro.execute("PRAGMA table_info(paper_orders)")}
    ro.close()
    d0 = dump(db)
    c = sqlite3.connect(str(db)); c.isolation_level = None
    c.execute("BEGIN" if mode == "explicit" else "BEGIN IMMEDIATE")
    c.execute("INSERT INTO job_runs (job_name, started_at_utc, status) VALUES ('caller', 't', 'running')")
    out, stmts, d = traced(c, lambda: PF.migrate_partial_fills(c))
    assert out == "ok", out
    assert not any(s.strip().upper() in ("COMMIT", "ROLLBACK", "END") for s in stmts)
    assert c.in_transaction                                                 # still the caller's transaction
    ro = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    assert "remaining_qty" not in {r[1] for r in ro.execute("PRAGMA table_info(paper_orders)")}   # not committed
    ro.close()
    c.rollback(); c.close()
    assert dump(db) == d0


def test_P6_partial_fills_refusal_precedes_its_first_own_statement(official, monkeypatch):
    """Spy: refuse_official_db is called before any other statement of migrate_partial_fills."""
    order = []
    real = AI.refuse_official_db

    def spy(conn):
        order.append("refuse")
        return real(conn)
    monkeypatch.setattr(AI, "refuse_official_db", spy)
    c = sqlite3.connect(str(official))
    c.set_trace_callback(lambda s: order.append(s.strip().upper()))
    with pytest.raises(OfficialDatabaseForbidden):
        PF.migrate_partial_fills(c)
    c.close()
    assert order[0] == "refuse" and order[1:] == ["PRAGMA DATABASE_LIST"], order


def test_P7_entries_still_work_through_partial_fills(tmp_path):
    """The fill path (apply_fill_event -> _persist_new_fill -> migrate_partial_fills inside the entry's own
    transaction) still works on an independent DB."""
    db = fresh(tmp_path)
    eng = PaperEngine("us", db_path=db)
    eng.test_hooks = {"sim": "timeout"}
    assert eng.submit("SPY", "buy", 2, fill_price=100.0, client_order_id="PRE")["lifecycle"] == "UNKNOWN"
    eng.test_hooks = {}
    eng.apply_fill_event(fill_event_id="E1", qty=1, fill_price=100.0, client_order_id="PRE")
    assert float(eng.conn.execute("SELECT filled_qty FROM paper_orders").fetchone()[0]) == 1.0
    r = eng.apply_fill_event(fill_event_id="E1", qty=1, fill_price=100.0, client_order_id="PRE")   # replay no-op
    assert r.get("replayed") is True
    assert eng.conn.execute("SELECT COUNT(*) FROM paper_fills").fetchone()[0] == 1
    assert not eng.conn.in_transaction
    eng.conn.close()


# ================================================================== C：CallerTransactionOpen
def test_C1_caller_transaction_open_is_dedicated_type():
    cls = CTO()
    assert issubclass(cls, RuntimeError) and not issubclass(cls, OfficialDatabaseForbidden)
    assert cls.__module__ == "paper.idempotency"


ENTRIES = {
    "submit": lambda eng: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="NEW"),
    "cancel": lambda eng: eng.cancel_remaining(client_order_id="PRE"),
    "apply_fill": lambda eng: eng.apply_fill_event(fill_event_id="E", qty=1, fill_price=100.0, client_order_id="PRE"),
    "consistency": lambda eng: eng.consistency(),
}


@pytest.mark.parametrize("entry", ["migrate", *ENTRIES])
def test_C2_every_caller_tx_refusal_is_caller_transaction_open(tmp_path, entry):
    db = fresh(tmp_path)
    eng = PaperEngine("us", db_path=db)
    eng.test_hooks = {"sim": "timeout"}
    eng.submit("SPY", "buy", 2, fill_price=100.0, client_order_id="PRE"); eng.test_hooks = {}
    eng.conn.execute("BEGIN IMMEDIATE")
    eng.conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
    fn = (lambda: IDEMP.migrate_paper_idempotency(eng.conn)) if entry == "migrate" else (lambda: ENTRIES[entry](eng))
    out, stmts, d = traced(eng.conn, fn)
    assert type(out) is CTO(), out
    assert writes(stmts) == [] and d == 0 and eng.conn.in_transaction
    eng.conn.rollback(); eng.conn.close()


@pytest.mark.parametrize("entry", ["migrate", *ENTRIES])
def test_C3_identity_checked_before_caller_tx(official, tmp_path, entry):
    """Official stand-in with a caller transaction open: identity is reported first (OfficialDatabaseForbidden),
    0 writes, caller transaction untouched."""
    eng = PaperEngine("us", db_path=fresh(tmp_path))
    eng.conn.close()
    c = sqlite3.connect(str(official), isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    eng.conn = c
    c.execute("BEGIN")
    c.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
    fn = (lambda: IDEMP.migrate_paper_idempotency(c)) if entry == "migrate" else (lambda: ENTRIES[entry](eng))
    out, stmts, d = traced(c, fn)
    assert type(out) is OfficialDatabaseForbidden, out
    assert writes(stmts) == [] and d == 0 and c.in_transaction
    c.rollback(); c.close()
