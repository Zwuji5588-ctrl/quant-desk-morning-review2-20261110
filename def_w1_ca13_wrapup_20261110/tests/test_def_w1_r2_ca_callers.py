"""t44ua6 §4：真实调用路径的纯合成数据库集成测试。

所有数据库都在 tmp_path 中从零建立；正式库替身（monkeypatch paper.account_isolation.OFFICIAL_DESK_DB）也在 tmp。
覆盖 8 个直接调用点：PaperEngine.__init__、init_db、seed_paper_accounts、ensure_paper_account、
submit_idempotent、cancel_remaining、apply_fill_event、consistency_report（经 PaperEngine 方法进入）。
test_CA_FINDING_* 原记录调用方层面的已确认问题（拒绝前已有写入 / 提交调用方事务）。
t44ua7（CA-1 / CA-3 有限整改，修改 idempotency.py / engine.py / db.py / order_txn.py）之后，F1–F4 按原计划
“修复后翻转”：现在断言**修复后的安全行为**（写入前拒绝、调用方事务不被提交）。断言只收紧、未放宽；
其余测试未改动。
t44ua8：调用方事务拒绝改用专用异常 paper.idempotency.CallerTransactionOpen；F3 / F4 改为精确断言该类型
（并断言它不是 OfficialDatabaseForbidden）——只收紧。F1–F4 的完整历史见
design/def_w1_ca13_wrapup_20261110/F1_F4_HISTORY.md。
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import paper.account_isolation as AI  # noqa: E402
from common.db import get_conn, init_db, seed_paper_accounts  # noqa: E402
from paper.account_isolation import OfficialDatabaseForbidden, ensure_paper_account  # noqa: E402
from paper.engine import PaperEngine  # noqa: E402

WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE)\b", re.I)
REAL_DIR = "/workspace/quant-desk/db"


def _tmp_only(p):
    rp = os.path.realpath(p)
    assert rp.startswith("/tmp/") and not rp.startswith(REAL_DIR), rp
    return p


@pytest.fixture(autouse=True)
def official(monkeypatch, tmp_path):
    off = tmp_path / "synthetic_formal/quant-desk/db/desk.sqlite"
    off.parent.mkdir(parents=True)
    init_db(off)
    c = get_conn(off); seed_paper_accounts(c, 10000, 10000); c.commit(); c.close()
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    return off


def fresh(tmp_path, name="work"):
    db = _tmp_only(tmp_path / f"{name}/desk.sqlite")
    db.parent.mkdir(parents=True, exist_ok=True)
    init_db(db)
    c = get_conn(db); seed_paper_accounts(c, 10000, 10000); c.commit(); c.close()
    return db


def files_sha(db):
    h = hashlib.sha256()
    for s in ("", "-wal"):
        p = str(db) + s
        if os.path.exists(p):
            with open(p, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def dump(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
    finally:
        c.close()


def counts(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        out = {}
        for t in ("paper_accounts", "paper_orders", "paper_migration_audit", "paper_account_events", "paper_fills"):
            try:
                out[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.OperationalError:
                out[t] = None
        out["tables"] = tuple(sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")))
        return out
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


def buy(eng, key, qty=10, px=100.0):
    return eng.submit("SPY", "buy", qty, fill_price=px, client_order_id=key)


# ============================================================ 正常调用与重复调用
def test_CA_C01_engine_init_normal_and_repeat(tmp_path):
    db = fresh(tmp_path)
    e1 = PaperEngine("us", db_path=db); e1.conn.close()
    c1 = counts(db)
    e2 = PaperEngine("us", db_path=db); e2.conn.close()
    c2 = counts(db)
    assert "paper_account_events" in c1["tables"] and c1["tables"] == c2["tables"]
    assert c1["paper_accounts"] == c2["paper_accounts"] and c1["paper_orders"] == c2["paper_orders"] == 0


def test_CA_C02_init_db_normal_and_repeat(tmp_path):
    db = _tmp_only(tmp_path / "w/desk.sqlite"); db.parent.mkdir()
    init_db(db); t1 = counts(db)["tables"]
    init_db(db); t2 = counts(db)["tables"]
    assert t1 == t2 and "paper_account_events" in t1


def test_CA_C03_seed_paper_accounts_normal_and_repeat(tmp_path):
    db = fresh(tmp_path)
    c = get_conn(db); seed_paper_accounts(c, 1, 1); c.commit(); c.close()
    assert counts(db)["paper_accounts"] == 2


def test_CA_C04_ensure_paper_account_normal_and_repeat(tmp_path):
    db = fresh(tmp_path)
    c = get_conn(db)
    a1 = ensure_paper_account(c, "us", "alice", 500.0)
    a2 = ensure_paper_account(c, "us", "alice", 999.0)
    c.close()
    assert a1["id"] == a2["id"] and counts(db)["paper_accounts"] == 3


def test_CA_C05_order_txn_sites_normal_and_repeat(tmp_path):
    db = fresh(tmp_path)
    eng = PaperEngine("us", db_path=db)
    o = buy(eng, "K1"); assert o["lifecycle"] == "FILLED"
    assert buy(eng, "K1")["id"] == o["id"]                    # replay
    assert eng.cancel_remaining(client_order_id="K1")["id"] == o["id"]
    eng.test_hooks = {"sim": "timeout"}
    assert buy(eng, "K2")["lifecycle"] == "UNKNOWN"          # unconfirmed -> recovered via fill event
    eng.test_hooks = {}
    eng.apply_fill_event(fill_event_id="E1", qty=10, fill_price=100.0, client_order_id="K2")
    eng.apply_fill_event(fill_event_id="E1", qty=10, fill_price=100.0, client_order_id="K2")   # replay no-op
    assert eng.conn.execute("SELECT COUNT(*) FROM paper_fills").fetchone()[0] == 2
    r1 = eng.consistency(); r2 = eng.consistency()
    assert r1.keys() == r2.keys()
    eng.conn.close()


# ============================================================ 已有事务：拒绝、传播、调用方事务完好、回滚后无残留
def _engine_call(kind):
    return {
        "submit": lambda eng: buy(eng, "TX-K"),
        "cancel": lambda eng: eng.cancel_remaining(client_order_id="PRE"),
        "apply_fill": lambda eng: eng.apply_fill_event(fill_event_id="TX-E", qty=1, fill_price=100.0, client_order_id="PRE"),
        "consistency": lambda eng: eng.consistency(),
    }[kind]


def _open_tx(conn, mode):
    if mode == "implicit":
        conn.isolation_level = ""                             # legacy implicit BEGIN before DML
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
    elif mode == "explicit":
        conn.execute("BEGIN")
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
    else:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
    assert conn.in_transaction


@pytest.mark.parametrize("mode", ["implicit", "explicit", "immediate"])
@pytest.mark.parametrize("kind", ["seed", "ensure"])
def test_CA_T01_conn_level_callers_in_caller_tx_refused_before_any_write(kind, mode, tmp_path):
    db = fresh(tmp_path)
    d0, c0 = dump(db), counts(db)
    conn = get_conn(db)
    _open_tx(conn, mode)
    fn = (lambda: seed_paper_accounts(conn, 1, 1)) if kind == "seed" else (lambda: ensure_paper_account(conn, "us", "carol", 10.0))
    out, stmts, d = traced(conn, fn)
    assert isinstance(out, OfficialDatabaseForbidden), out          # propagates, not swallowed / converted
    assert writes(stmts) == [] and d == 0, stmts                     # refusal precedes the first write
    assert conn.in_transaction                                       # caller's transaction untouched by the migration
    assert conn.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0] == "CALLER-TX"
    assert conn.execute("SELECT COUNT(*) FROM paper_accounts WHERE account_id='carol'").fetchone()[0] == 0   # no partial account
    conn.rollback(); conn.close()
    assert dump(db) == d0 and counts(db) == c0


def test_CA_T03_ensure_paper_account_failure_leaves_no_partial_account_on_official(official, tmp_path):
    d0, s0 = dump(official), files_sha(official)
    conn = sqlite3.connect(official)
    out, stmts, d = traced(conn, lambda: ensure_paper_account(conn, "us", "mallory", 1.0))
    conn.close()
    assert isinstance(out, OfficialDatabaseForbidden)
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0
    assert dump(official) == d0 and files_sha(official) == s0


def test_CA_T04_seed_paper_accounts_on_official_refused_before_any_write(official):
    d0, s0 = dump(official), files_sha(official)
    conn = sqlite3.connect(official)
    out, stmts, d = traced(conn, lambda: seed_paper_accounts(conn, 1, 1))
    conn.close()
    assert isinstance(out, OfficialDatabaseForbidden)
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0
    assert dump(official) == d0 and files_sha(official) == s0


# ============================================================ 多线程 / 共享连接边界
def test_CA_M02_separate_connections_eight_threads_no_refusal(tmp_path):
    db = fresh(tmp_path)
    errs = []

    def run(i):
        try:
            e = PaperEngine("us", db_path=db)
            buy(e, f"T{i}", qty=1); e.consistency(); e.conn.close()
        except Exception as exc:  # noqa: BLE001
            errs.append(repr(exc))
    ts = [threading.Thread(target=run, args=(i,)) for i in range(8)]
    [t.start() for t in ts]; [t.join(60) for t in ts]
    assert errs == []
    assert counts(db)["paper_orders"] == 8


# ============================================================ 调用方层面的已确认问题（t44ua7 修复后：断言安全行为）
@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
def test_CA_FINDING_F1_engine_init_writes_official_before_isolation_refusal(official, tmp_path, target):
    """t44ua6 发现 F1（PaperEngine.__init__ 先写后拒绝）——t44ua7 已修复：
    path：构造被拒绝，正式替身逻辑内容与文件字节均不变（paper_migration_audit 不增加）；
    hardlink_alias：构造被拒绝，别名旁不产生 -wal（无 WAL 分裂），正式替身不变。"""
    d0, c0, s0 = dump(official), counts(official), files_sha(official)
    if target == "path":
        with pytest.raises(OfficialDatabaseForbidden):
            PaperEngine("us", db_path=official)
    else:
        alias = tmp_path / "elsewhere/alias.sqlite"; alias.parent.mkdir(); os.link(official, alias)
        with pytest.raises(OfficialDatabaseForbidden):
            PaperEngine("us", db_path=alias)
        assert not Path(str(alias) + "-wal").exists()                          # FIXED: no frames on the alias
    assert dump(official) == d0 and counts(official) == c0 and files_sha(official) == s0   # FIXED


def test_CA_FINDING_F2_init_db_writes_official_before_isolation_refusal(official):
    """t44ua6 发现 F2（init_db 在拒绝前执行 SCHEMA / 迁移）——t44ua7 已修复：拒绝先于 executescript(SCHEMA)。"""
    d0, c0, s0 = dump(official), counts(official), files_sha(official)
    with pytest.raises(OfficialDatabaseForbidden):
        init_db(official)
    assert dump(official) == d0 and counts(official) == c0 and files_sha(official) == s0     # FIXED


def _marker_committed(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0] == "CALLER-TX"
    finally:
        c.close()


@pytest.mark.parametrize("mode", ["implicit", "explicit", "immediate"])
@pytest.mark.parametrize("kind", ["submit", "cancel", "apply_fill", "consistency"])
def test_CA_FINDING_F3_order_txn_sites_commit_caller_tx_and_bypass_tx_refusal(kind, mode, tmp_path):
    """t44ua6 发现 F3（4 个入口经 migrate_paper_idempotency 的 commit 提交调用方事务）——t44ua7 已修复：
    入口在调用方事务中一致拒绝（OfficialDatabaseForbidden 传播），无任何写语句 / COMMIT，调用方事务仍打开且未提交，
    调用方 rollback 后数据库与调用前一致。"""
    db = fresh(tmp_path)
    eng = PaperEngine("us", db_path=db)
    eng.test_hooks = {"sim": "timeout"}
    assert buy(eng, "PRE")["lifecycle"] == "UNKNOWN"          # remainder exists (apply_fill / cancel target)
    eng.test_hooks = {}
    d0, c0 = dump(db), counts(db)
    assert not _marker_committed(db)
    _open_tx(eng.conn, mode)
    out, stmts, d = traced(eng.conn, lambda: _engine_call(kind)(eng))
    import paper.idempotency as _I                                      # t44ua8: dedicated exception type
    assert type(out) is _I.CallerTransactionOpen, out                   # FIXED: refusal reached and propagated
    assert not isinstance(out, OfficialDatabaseForbidden)
    assert writes(stmts) == [] and d == 0, stmts
    assert not any(s.strip().upper() in ("COMMIT", "ROLLBACK") for s in stmts)
    assert eng.conn.in_transaction and not _marker_committed(db)         # FIXED: caller's work not committed
    eng.conn.rollback(); eng.conn.isolation_level = None
    assert dump(db) == d0 and counts(db) == c0
    eng.conn.close()


def test_CA_FINDING_F4_shared_connection_other_threads_tx_committed_from_under_it(tmp_path):
    """t44ua6 发现 F4（共享连接上线程 B 的入口提交线程 A 的事务）——t44ua7 已修复：B 被拒绝，A 的写入未被提交，
    A 仍在事务中并可 rollback。"""
    db = fresh(tmp_path)
    eng = PaperEngine("us", db_path=db)
    held, release, res = threading.Event(), threading.Event(), {}

    def holder():
        eng.conn.execute("BEGIN IMMEDIATE")
        eng.conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
        held.set(); release.wait(10)
        res["a_in_tx_before_rollback"] = eng.conn.in_transaction
        eng.conn.rollback()

    t = threading.Thread(target=holder); t.start(); held.wait(10)
    try:
        eng.consistency(); res["b"] = "ok"
    except Exception as e:  # noqa: BLE001
        res["b"] = type(e).__name__
    res["committed_while_held"] = _marker_committed(db)
    release.set(); t.join(10)
    eng.conn.close()
    assert res["b"] == "CallerTransactionOpen" and res["a_in_tx_before_rollback"] is True       # FIXED (t44ua8 type)
    assert res["committed_while_held"] is False and not _marker_committed(db)                   # FIXED
