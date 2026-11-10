"""t44ua6 §5：失败关闭规则的可用性验证（纯合成数据库）。

每条规则：调用方入口（PaperEngine 构造、已存在引擎的 submit、ensure_paper_account、init_db）必须抛出
OfficialDatabaseForbidden 并安全停止——不创建引擎对象、不新增订单/账户、现金与预留不变、连接无悬挂事务；
条件消除后恢复可用（启动失败锁存除外，见 test_def_w1_r2_ca_startup.py）。
fd 目录不可用/无权限通过把 _FD_DIR 指向 tmp 中不存在/chmod 000 的目录由内核产生真实错误；fd 表持续变化通过
限定于 _FD_DIR 的 os.listdir 包装模拟。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import paper.account_isolation as AI  # noqa: E402
from common.db import get_conn, init_db, seed_paper_accounts  # noqa: E402
from paper.account_isolation import OfficialDatabaseForbidden, ensure_paper_account  # noqa: E402
from paper.engine import PaperEngine  # noqa: E402


@pytest.fixture(autouse=True)
def official(monkeypatch, tmp_path):
    off = tmp_path / "synthetic_formal/quant-desk/db/desk.sqlite"
    off.parent.mkdir(parents=True)
    c = sqlite3.connect(off); c.execute("CREATE TABLE marker(v)"); c.commit(); c.close()
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    return off


def fresh(tmp_path, name="work"):
    db = tmp_path / f"{name}/desk.sqlite"
    db.parent.mkdir(parents=True, exist_ok=True)
    assert str(db).startswith("/tmp/")
    init_db(db)
    c = get_conn(db); seed_paper_accounts(c, 10000, 10000); c.commit(); c.close()
    return db


def book(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        acct = c.execute("SELECT cash, reserved_cash FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()
        return {"orders": c.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0],
                "accounts": c.execute("SELECT COUNT(*) FROM paper_accounts").fetchone()[0],
                "cash": acct[0], "reserved": acct[1]}
    finally:
        c.close()


def refused_safely(db, eng, fn):
    """fn 被拒绝；调用方安全停止。返回拒绝耗时（秒）。"""
    b0 = book(db)
    t0 = time.perf_counter()
    with pytest.raises(OfficialDatabaseForbidden):
        fn()
    dt = time.perf_counter() - t0
    if eng is not None:
        assert not eng.conn.in_transaction
    assert book(db) == b0
    return dt


def construct_refused(db):
    holder = {}
    with pytest.raises(OfficialDatabaseForbidden):
        holder["eng"] = PaperEngine("us", db_path=db)
    assert "eng" not in holder                       # no half-initialised engine escapes


def _patch_listdir(mp, fn):
    real = os.listdir

    def fake(path=".", *a, **k):
        if isinstance(path, (str, bytes, os.PathLike)) and os.fsdecode(path) == AI._FD_DIR:
            return fn(real)
        return real(path, *a, **k)
    mp.setattr(os, "listdir", fake)


def test_CA_AV1_fd_dir_missing(tmp_path, monkeypatch):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    monkeypatch.setattr(AI, "_FD_DIR", str(tmp_path / "no_such_proc_fd"))       # real ENOENT from the kernel
    refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A1"))
    construct_refused(db)
    monkeypatch.undo()
    assert eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A1")["lifecycle"] == "FILLED"   # recovers
    eng.conn.close()


def test_CA_AV2_fd_dir_permission_denied(tmp_path, monkeypatch):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    d = tmp_path / "proc_fd_denied"; d.mkdir(); os.chmod(d, 0)
    try:
        monkeypatch.setattr(AI, "_FD_DIR", str(d))                              # real EACCES from the kernel
        refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A2"))
        construct_refused(db)
    finally:
        os.chmod(d, 0o755)
    eng.conn.close()


def test_CA_AV3_fd_table_keeps_changing_refuses_after_40_attempts_with_bounded_latency(tmp_path, monkeypatch):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    calls = {"n": 0}

    def changing(real):
        calls["n"] += 1
        return real(AI._FD_DIR) + [str(900000 + calls["n"])]
    _patch_listdir(monkeypatch, changing)
    dt = refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A3"))
    assert calls["n"] == 2 * AI._FD_SCAN_ATTEMPTS == 80            # 40 attempts x (listing before + after)
    assert 0.5 < dt < 3.0, dt                                       # backoff sum ~0.69 s; bounded
    eng.conn.close()


def test_CA_AV4_fd_table_stabilising_on_attempt_40_is_not_refused(tmp_path, monkeypatch):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    calls = {"n": 0}

    def settles(real):
        calls["n"] += 1
        base = real(AI._FD_DIR)
        return base if calls["n"] > 2 * (AI._FD_SCAN_ATTEMPTS - 1) else base + [str(900000 + calls["n"])]
    _patch_listdir(monkeypatch, settles)
    eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A4")
    monkeypatch.undo()
    assert book(db)["orders"] == 1                                  # boundary: attempt 40 stable -> accepted
    eng.conn.close()


def test_CA_AV5_database_hardlink_backup_refused(tmp_path):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    os.link(db, tmp_path / "backup_of_desk.sqlite")
    refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A5"))
    construct_refused(db)
    os.remove(tmp_path / "backup_of_desk.sqlite")
    assert eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A5")["lifecycle"] == "FILLED"
    eng.conn.close()


def test_CA_AV6_wal_hardlink_refused(tmp_path):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    wal = Path(str(db) + "-wal"); assert wal.exists()
    os.link(wal, tmp_path / "copy_of_wal")
    refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A6"))
    os.remove(tmp_path / "copy_of_wal")
    eng.conn.close()


def test_CA_AV7_caller_transaction_refused_where_reachable(tmp_path):
    """ensure_paper_account（直接调用迁移的连接级入口）在调用方事务中被拒绝且不留下账户；
    order_txn 入口的事务规则被 migrate_paper_idempotency 的 commit 绕过——见 test_CA_FINDING_F3。"""
    db = fresh(tmp_path)
    conn = get_conn(db); conn.execute("BEGIN")
    refused_safely(db, None, lambda: ensure_paper_account(conn, "us", "zed", 5.0))
    assert conn.in_transaction
    conn.rollback(); conn.close()


def test_CA_AV8_official_missing_directory_present_refuses_everything(tmp_path, official):
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    os.remove(official)
    refused_safely(db, eng, lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="A8"))
    construct_refused(db)
    (tmp_path / "another").mkdir()
    with pytest.raises(OfficialDatabaseForbidden):            # job start-up path (init_db) also stops
        init_db(tmp_path / "another/desk.sqlite")
    eng.conn.close()


@pytest.mark.parametrize("entry", ["submit", "cancel", "apply_fill", "consistency"])
def test_CA_AV9_every_order_entry_point_stops_on_refusal(tmp_path, entry):
    """所有 4 个 order_txn 入口在拒绝时都把 OfficialDatabaseForbidden 传播给调用方，不产生订单/成交/现金副作用。"""
    db = fresh(tmp_path); eng = PaperEngine("us", db_path=db)
    eng.test_hooks = {"sim": "timeout"}
    assert eng.submit("SPY", "buy", 2, fill_price=100.0, client_order_id="PRE")["lifecycle"] == "UNKNOWN"
    eng.test_hooks = {}
    os.link(db, tmp_path / "backup_of_desk.sqlite")
    fn = {"submit": lambda: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="NEW"),
          "cancel": lambda: eng.cancel_remaining(client_order_id="PRE"),
          "apply_fill": lambda: eng.apply_fill_event(fill_event_id="F9", qty=1, fill_price=100.0, client_order_id="PRE"),
          "consistency": lambda: eng.consistency()}[entry]
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    fills0 = c.execute("SELECT COUNT(*) FROM paper_fills").fetchone()[0]
    life0 = c.execute("SELECT lifecycle FROM paper_orders WHERE idempotency_key LIKE '%PRE%' OR id=1").fetchone()[0]
    c.close()
    refused_safely(db, eng, fn)
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    assert c.execute("SELECT COUNT(*) FROM paper_fills").fetchone()[0] == fills0
    assert c.execute("SELECT lifecycle FROM paper_orders WHERE idempotency_key LIKE '%PRE%' OR id=1").fetchone()[0] == life0
    c.close()
    eng.conn.close()
