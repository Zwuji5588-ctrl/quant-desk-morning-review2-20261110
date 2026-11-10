"""t44ua7：DEF-W1 CA-1 / CA-3 有限整改的针对性测试（全部为 tmp 中新建的合成数据库）。

正式库替身：monkeypatch paper.account_isolation.OFFICIAL_DESK_DB 指向 tmp 下的合成 desk.sqlite（WAL 模式、
已建表并播种账户）。真实正式库 /workspace/quant-desk/db 从不被打开；所有路径断言位于 /tmp。

CA-1：所有入口（migrate_paper_idempotency、PaperEngine.__init__、init_db、order_txn 四个入口）在正式库原路径、
硬链接别名、WAL/SHM 场景、身份不确定（正式文件缺失而目录存在）下，在任何写操作（DDL、DML、PRAGMA journal_mode、
索引/触发器重建、审计写入、BEGIN IMMEDIATE）之前被拒绝；检查拒绝前 SQL、total_changes、逻辑 dump、文件 SHA256、
WAL 状态。普通独立模拟库成功、重复调用成功；迁移失败不留部分结果。
CA-3：调用方已有隐式 / 显式 BEGIN / BEGIN IMMEDIATE 事务时，migrate_paper_idempotency 与四个 order_txn 入口一致地
拒绝（OfficialDatabaseForbidden 传播）、不提交调用方事务、调用方可自行 rollback、订单/成交/现金/持仓无部分写入。
CA-4：共享连接（check_same_thread=False）上其他线程持有的事务不会被迁移或入口提交。

t44ua8：调用方事务拒绝的异常类型由 OfficialDatabaseForbidden 改为专用的 paper.idempotency.CallerTransactionOpen
（与数据库身份无关）；CA-3 / CA-4 断言随之改为精确断言新类型（type is CallerTransactionOpen），并新增断言
“不是 OfficialDatabaseForbidden”——只收紧。正式库身份拒绝仍为 OfficialDatabaseForbidden。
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

import common.db as DBM  # noqa: E402
import paper.account_isolation as AI  # noqa: E402
import paper.engine as ENG  # noqa: E402
import paper.idempotency as IDEMP  # noqa: E402
import paper.order_txn as OT  # noqa: E402
from common.db import SCHEMA, get_conn, init_db, seed_paper_accounts  # noqa: E402
from paper.account_isolation import OfficialDatabaseForbidden  # noqa: E402
from paper.engine import PaperEngine  # noqa: E402
from paper.idempotency import migrate_paper_idempotency  # noqa: E402

REAL_DIR = "/workspace/quant-desk/db"


def CTO():
    """paper.idempotency.CallerTransactionOpen (t44ua8); resolved at call time so a missing class fails per test."""
    return IDEMP.CallerTransactionOpen
# Any statement that writes, changes the journal mode, or takes the write lock.
WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|BEGIN|COMMIT|END|SAVEPOINT|RELEASE|VACUUM|REINDEX)\b"
                   r"|PRAGMA\s+journal_mode|PRAGMA\s+user_version\s*=|PRAGMA\s+wal_checkpoint", re.I)
# The only statements allowed before a refusal: get_conn's connection-local settings + refuse_official_db's probe.
PRE_REFUSAL_OK = {"PRAGMA FOREIGN_KEYS=ON", "PRAGMA BUSY_TIMEOUT=30000", "PRAGMA DATABASE_LIST"}


def _tmp(p):
    rp = os.path.realpath(p)
    assert rp.startswith("/tmp/") and not rp.startswith(REAL_DIR), rp
    return p


# ------------------------------------------------------------------ fixtures / helpers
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


def file_state(db):
    out = {}
    for s in ("", "-wal", "-shm"):
        p = str(db) + s
        if os.path.exists(p):
            with open(p, "rb") as f:
                b = f.read()
            out[s or "main"] = (len(b), hashlib.sha256(b).hexdigest())
        else:
            out[s or "main"] = None
    return out


def dump(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
    finally:
        c.close()


def book(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        q = lambda s: c.execute(s).fetchall()  # noqa: E731
        return {
            "orders": q("SELECT * FROM paper_orders ORDER BY id"),
            "fills": q("SELECT * FROM paper_fills ORDER BY id"),
            "accounts": q("SELECT * FROM paper_accounts ORDER BY id"),
            "positions": q("SELECT * FROM paper_positions ORDER BY id"),
            "audit": q("SELECT COUNT(*) FROM paper_migration_audit")[0][0],
            "outbox": q("SELECT COUNT(*) FROM paper_outbox")[0][0],
        }
    finally:
        c.close()


class _Rec:
    """Records every statement and the total_changes of every connection opened while installed."""

    def __init__(self):
        self.stmts: list[str] = []
        self.closed_total_changes: list[int] = []
        self.conns: list = []
        self.mp = pytest.MonkeyPatch()          # own MonkeyPatch: undo() leaves the official-path patch in place

    def undo(self):
        self.mp.undo()


_RECS: list = []


@pytest.fixture(autouse=True)
def _undo_recorders():
    yield
    while _RECS:
        _RECS.pop().undo()


def install_recorder(_unused=None) -> _Rec:
    rec = _Rec()
    _RECS.append(rec)
    real_connect = sqlite3.connect

    class TracedConnection(sqlite3.Connection):
        def close(self):
            try:
                rec.closed_total_changes.append(self.total_changes)
            except sqlite3.ProgrammingError:
                pass
            super().close()

    def connect(*a, **k):
        k.setdefault("factory", TracedConnection)
        c = real_connect(*a, **k)
        c.set_trace_callback(rec.stmts.append)
        rec.conns.append(c)
        return c

    rec.mp.setattr(sqlite3, "connect", connect)
    return rec


def writes(stmts):
    return [s for s in stmts if WRITE.search(s)]


def assert_pre_refusal_only(stmts):
    norm = [re.sub(r"\s+", "", s).upper().replace("PRAGMA", "PRAGMA ") for s in stmts]
    assert writes(stmts) == [], stmts
    assert set(norm) <= PRE_REFUSAL_OK, stmts
    assert "PRAGMA DATABASE_LIST" in norm, stmts          # refusal came from refuse_official_db, not from a write error


def total_changes_of(rec):
    live = [c.total_changes for c in rec.conns if _alive(c)]
    return sum(live) + sum(rec.closed_total_changes)


def _alive(c):
    try:
        c.total_changes
        return True
    except sqlite3.ProgrammingError:
        return False


def make_target(kind, official, tmp_path):
    """Synthetic official-db scenarios. Returns (path_to_open, files_to_watch)."""
    if kind == "path":
        return official, [official]
    if kind == "hardlink_alias":
        alias = _tmp(tmp_path / "elsewhere/alias.sqlite"); alias.parent.mkdir(exist_ok=True)
        os.link(official, alias)
        return alias, [official, alias]
    raise AssertionError(kind)


@pytest.fixture
def live_wal(official):
    """Factory: official stand-in in WAL mode with committed, un-checkpointed frames in -wal and a live -shm,
    held by another connection (opened when called) for the rest of the test."""
    held = []

    def start():
        h = sqlite3.connect(official)
        h.execute("PRAGMA wal_autocheckpoint=0")
        h.execute("UPDATE paper_accounts SET notes='WAL-FRAME' WHERE market='us' AND account_id='us'")
        h.commit()
        assert os.path.getsize(str(official) + "-wal") > 0 and os.path.exists(str(official) + "-shm")
        held.append(h)
        return h
    yield start
    for h in held:
        h.close()


def _swap_conn(eng, path, rec=None):
    eng.conn.close()
    c = sqlite3.connect(str(path), timeout=30.0, check_same_thread=False, isolation_level=None)
    c.row_factory = sqlite3.Row
    eng.conn = c
    return c


ENTRIES = {
    "submit": lambda eng: eng.submit("SPY", "buy", 1, fill_price=100.0, client_order_id="NEW-K"),
    "cancel": lambda eng: eng.cancel_remaining(client_order_id="PRE"),
    "apply_fill": lambda eng: eng.apply_fill_event(fill_event_id="E-NEW", qty=1, fill_price=100.0, client_order_id="PRE"),
    "consistency": lambda eng: eng.consistency(),
}


def engine_with_pre(db):
    eng = PaperEngine("us", db_path=db)
    eng.test_hooks = {"sim": "timeout"}
    assert eng.submit("SPY", "buy", 2, fill_price=100.0, client_order_id="PRE")["lifecycle"] == "UNKNOWN"
    eng.test_hooks = {}
    return eng


# ================================================================== CA-1：写入前拒绝
@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
def test_CA1_migrate_paper_idempotency_refused_before_any_write(official, tmp_path, monkeypatch, target):
    path, watch = make_target(target, official, tmp_path)
    d0, f0 = dump(official), [file_state(w) for w in watch]
    rec = install_recorder()
    conn = sqlite3.connect(str(path))
    tc0 = conn.total_changes
    with pytest.raises(OfficialDatabaseForbidden):
        migrate_paper_idempotency(conn)
    assert conn.total_changes == tc0 and not conn.in_transaction
    conn.close()
    assert_pre_refusal_only(rec.stmts)
    rec.undo()
    assert dump(official) == d0 and [file_state(w) for w in watch] == f0


@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
def test_CA1_engine_init_refused_before_any_write(official, tmp_path, monkeypatch, target):
    path, watch = make_target(target, official, tmp_path)
    d0, f0 = dump(official), [file_state(w) for w in watch]
    rec = install_recorder()
    holder = {}
    with pytest.raises(OfficialDatabaseForbidden):
        holder["e"] = PaperEngine("us", db_path=path)
    assert "e" not in holder
    assert_pre_refusal_only(rec.stmts)
    assert total_changes_of(rec) == 0
    assert all(not _alive(c) for c in rec.conns)                # refused construction closes its connection
    rec.undo()
    assert dump(official) == d0 and [file_state(w) for w in watch] == f0
    if target == "hardlink_alias":
        assert not os.path.exists(str(path) + "-wal")             # no WAL split onto the alias


@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
def test_CA1_init_db_refused_before_schema_and_migrations(official, tmp_path, monkeypatch, target):
    path, watch = make_target(target, official, tmp_path)
    d0, f0 = dump(official), [file_state(w) for w in watch]
    rec = install_recorder()
    with pytest.raises(OfficialDatabaseForbidden):
        init_db(path)
    assert_pre_refusal_only(rec.stmts)                           # no executescript(SCHEMA) / journal_mode / migration
    assert total_changes_of(rec) == 0
    assert all(not _alive(c) for c in rec.conns)
    rec.undo()
    assert dump(official) == d0 and [file_state(w) for w in watch] == f0


@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
@pytest.mark.parametrize("entry", list(ENTRIES))
def test_CA1_order_txn_entries_refused_before_any_write(official, tmp_path, monkeypatch, target, entry):
    """Engine built on an independent DB, then its connection is pointed at the official stand-in / alias
    (as a long-lived engine would see after a path swap); each entry must refuse before any write."""
    eng = engine_with_pre(fresh(tmp_path))
    path, watch = make_target(target, official, tmp_path)
    d0, f0, b0 = dump(official), [file_state(w) for w in watch], book(official)
    rec = install_recorder()
    conn = _swap_conn(eng, path)
    with pytest.raises(OfficialDatabaseForbidden):
        ENTRIES[entry](eng)
    assert conn.total_changes == 0 and not conn.in_transaction
    conn.close()
    assert_pre_refusal_only(rec.stmts)
    rec.undo()
    assert dump(official) == d0 and [file_state(w) for w in watch] == f0 and book(official) == b0


@pytest.mark.parametrize("target", ["path", "hardlink_alias"])
@pytest.mark.parametrize("entry", ["migrate", "engine", "init_db", "submit", "consistency"])
def test_CA1_wal_shm_live_frames_untouched(official, tmp_path, monkeypatch, live_wal, target, entry):
    """Official stand-in has committed un-checkpointed WAL frames and a live -shm (held by another connection).
    Refusal leaves main / -wal / -shm bytes unchanged, creates no alias -wal/-shm, and the frames stay readable."""
    if entry in ("submit", "consistency"):
        eng = engine_with_pre(fresh(tmp_path))
    holder = live_wal()
    path, watch = make_target(target, official, tmp_path)
    f0 = [file_state(w) for w in watch]
    rec = install_recorder()
    with pytest.raises(OfficialDatabaseForbidden):
        if entry == "migrate":
            c = sqlite3.connect(str(path))
            try:
                migrate_paper_idempotency(c)
            finally:
                c.close()
        elif entry == "engine":
            PaperEngine("us", db_path=path)
        elif entry == "init_db":
            init_db(path)
        else:
            c = _swap_conn(eng, path)
            try:
                ENTRIES[entry](eng)
            finally:
                c.close()
    assert_pre_refusal_only(rec.stmts)
    rec.undo()
    assert [file_state(w) for w in watch] == f0
    if target == "hardlink_alias":
        assert not os.path.exists(str(path) + "-wal") and not os.path.exists(str(path) + "-shm")
    assert holder.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0] == "WAL-FRAME"


def test_CA1_official_wal_hardlinked_next_to_independent_db_refused(official, tmp_path, monkeypatch, live_wal):
    """An independent DB whose -wal is a hard link of the official -wal is refused before any write."""
    db = _tmp(tmp_path / "indep/x.sqlite"); db.parent.mkdir()
    c = sqlite3.connect(db); c.execute("CREATE TABLE paper_orders(id INTEGER PRIMARY KEY)"); c.commit(); c.close()
    live_wal()
    os.link(str(official) + "-wal", str(db) + "-wal")
    f0 = file_state(official)
    for call in (lambda: migrate_paper_idempotency(sqlite3.connect(str(db))), lambda: init_db(db),
                 lambda: PaperEngine("us", db_path=db)):
        rec = install_recorder()
        with pytest.raises(OfficialDatabaseForbidden):
            call()
        assert_pre_refusal_only(rec.stmts)
        rec.undo()
    assert file_state(official) == f0


@pytest.mark.parametrize("entry", ["migrate", "engine", "init_db", "submit"])
def test_CA1_identity_uncertain_fails_closed_before_any_write(official, tmp_path, monkeypatch, entry):
    """Official file missing while its directory exists -> identity cannot be established -> every entry refuses
    (even on an independent DB) before any write; no path or env change can bypass it."""
    db = fresh(tmp_path)
    eng = engine_with_pre(db) if entry == "submit" else None
    d0 = dump(db)
    os.remove(official)
    for s in ("-wal", "-shm"):
        if os.path.exists(str(official) + s):
            os.remove(str(official) + s)
    monkeypatch.setenv("QD_ALLOW_OFFICIAL", "1")                  # env has no effect
    rec = install_recorder()
    with pytest.raises(OfficialDatabaseForbidden):
        if entry == "migrate":
            c = sqlite3.connect(str(db))
            try:
                migrate_paper_idempotency(c)
            finally:
                c.close()
        elif entry == "engine":
            PaperEngine("us", db_path=db)
        elif entry == "init_db":
            init_db(db)
        else:
            ENTRIES["submit"](eng)
    assert writes(rec.stmts) == [], rec.stmts
    rec.undo()
    assert dump(db) == d0
    if eng is not None:
        assert not eng.conn.in_transaction
        eng.conn.close()


def test_CA1_independent_db_success_and_repeat(tmp_path):
    """Plain synthetic DB: every entry works and repeats; migration creates the full barrier."""
    db = _tmp(tmp_path / "w/desk.sqlite"); db.parent.mkdir()
    init_db(db); init_db(db)
    c = get_conn(db); seed_paper_accounts(c, 10000, 10000); c.commit()
    r1 = migrate_paper_idempotency(c); r2 = migrate_paper_idempotency(c)
    assert r1["status"] == r2["status"] == "ok" and r1["constraints_applied"] and r2["constraints_applied"]
    assert not c.in_transaction
    names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    assert {"uq_paper_orders_idemp", "trg_paper_orders_idemp_ins", "trg_paper_orders_idemp_upd"} <= names
    c.close()
    eng = engine_with_pre(db)
    PaperEngine("us", db_path=db).conn.close()
    o = ENTRIES["submit"](eng); assert ENTRIES["submit"](eng)["id"] == o["id"]
    ENTRIES["apply_fill"](eng); ENTRIES["apply_fill"](eng)
    ENTRIES["consistency"](eng); ENTRIES["consistency"](eng)
    assert not eng.conn.in_transaction
    eng.conn.close()
    b = book(db)
    assert len(b["orders"]) == 2 and len(b["fills"]) == 2


def test_CA1_migration_without_paper_orders_is_read_only(tmp_path, monkeypatch):
    db = _tmp(tmp_path / "e/x.sqlite"); db.parent.mkdir()
    c0 = sqlite3.connect(db); c0.execute("CREATE TABLE other(v)"); c0.commit(); c0.close()
    rec = install_recorder()
    c = sqlite3.connect(str(db))
    assert migrate_paper_idempotency(c)["status"] == "skipped"
    assert c.total_changes == 0 and not c.in_transaction
    c.close()
    assert writes(rec.stmts) == []


def _legacy_db(tmp_path, name="legacy"):
    """paper_* tables from SCHEMA only (no idempotency columns / tables / barrier) plus one historical order."""
    db = _tmp(tmp_path / f"{name}/desk.sqlite"); db.parent.mkdir()
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    c.execute("""INSERT INTO paper_orders (market, symbol, side, order_type, qty, filled_qty, status, created_at_utc)
                 VALUES ('us','AAPL','buy','market',1,0,'created','t0')""")
    c.commit(); c.close()
    return db


@pytest.mark.parametrize("fail_at", ["trigger", "audit"])
def test_CA1_failed_migration_leaves_no_partial_result_and_propagates(tmp_path, monkeypatch, fail_at):
    """A failure in the middle of the migration (after ALTER/CREATE/DROP INDEX) is re-raised and the
    migration's own transaction is rolled back: logical content identical, no open transaction."""
    db = fresh(tmp_path)
    c = sqlite3.connect(str(db))
    c.execute("DROP TABLE paper_outbox"); c.execute("DROP TABLE paper_migration_audit"); c.commit()
    d0 = dump(db)

    class Boom(RuntimeError):
        pass

    inj = pytest.MonkeyPatch()
    try:
        if fail_at == "trigger":
            def bad_trigger(conn, name, sql):
                raise Boom("injected trigger failure")
            inj.setattr(IDEMP, "_ensure_trigger", bad_trigger)
        else:
            def bad_dumps(obj):  # used only for the audit row payload in the migration
                raise Boom("injected audit failure")
            inj.setattr(IDEMP, "canonical_dumps", bad_dumps)
        with pytest.raises(Boom):
            migrate_paper_idempotency(c)
        assert not c.in_transaction
        c.close()
    finally:
        inj.undo()
    assert dump(db) == d0
    c = sqlite3.connect(str(db))
    assert migrate_paper_idempotency(c)["status"] == "ok"     # recovers cleanly afterwards
    c.close()


def test_CA1_blocked_migration_commits_only_its_own_transaction(tmp_path):
    """Historical rows without keys -> status 'blocked': additive schema + one audit row in the migration's own
    transaction, no constraints, no historical row rewritten, no transaction left open."""
    db = _legacy_db(tmp_path)
    c = sqlite3.connect(str(db)); c.row_factory = sqlite3.Row
    r = migrate_paper_idempotency(c)
    assert r["status"] == "blocked" and r["constraints_applied"] is False and not c.in_transaction
    c.close()
    ro = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    assert ro.execute("SELECT status FROM paper_migration_audit").fetchall() == [("blocked",)]
    assert ro.execute("SELECT idempotency_key FROM paper_orders").fetchall() == [(None,)]
    assert ro.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='trg_paper_orders_idemp_ins'").fetchone()[0] == 0
    ro.close()


# ---- each layer refuses on its own (defence in depth; a spy proves the migration is never reached)
def _spy(calls, name):
    def spy(*a, **k):
        calls.append(name)
        raise AssertionError(f"{name} must not run on a refused connection")
    return spy


def test_CA1_engine_refuses_before_calling_any_migration(official, monkeypatch):
    calls = []
    monkeypatch.setattr(ENG, "migrate_paper_idempotency", _spy(calls, "idemp"))
    monkeypatch.setattr(ENG, "migrate_account_isolation", _spy(calls, "isolation"))
    with pytest.raises(OfficialDatabaseForbidden):
        PaperEngine("us", db_path=official)
    assert calls == []


def test_CA1_init_db_refuses_before_executescript_and_migrations(official, monkeypatch):
    calls = []
    monkeypatch.setattr(IDEMP, "migrate_paper_idempotency", _spy(calls, "idemp"))
    monkeypatch.setattr(AI, "migrate_account_isolation", _spy(calls, "isolation"))
    d0 = dump(official)
    with pytest.raises(OfficialDatabaseForbidden):
        init_db(official)
    assert calls == [] and dump(official) == d0


@pytest.mark.parametrize("entry", list(ENTRIES))
def test_CA1_order_entry_refuses_before_calling_any_migration(official, tmp_path, monkeypatch, entry):
    eng = engine_with_pre(fresh(tmp_path))
    calls = []
    for n in ("migrate_paper_idempotency", "migrate_account_isolation", "migrate_partial_fills"):
        monkeypatch.setattr(OT, n, _spy(calls, n))
    c = _swap_conn(eng, official)
    with pytest.raises(OfficialDatabaseForbidden):
        ENTRIES[entry](eng)
    c.close()
    assert calls == []


@pytest.mark.parametrize("mode", ["implicit", "explicit", "immediate"])
@pytest.mark.parametrize("entry", list(ENTRIES))
def test_CA3_order_entry_refuses_caller_tx_before_calling_any_migration(tmp_path, monkeypatch, entry, mode):
    eng = engine_with_pre(fresh(tmp_path))
    calls = []
    for n in ("migrate_paper_idempotency", "migrate_account_isolation", "migrate_partial_fills"):
        monkeypatch.setattr(OT, n, _spy(calls, n))
    _open_tx(eng.conn, mode)
    with pytest.raises(CTO()) as ei:
        ENTRIES[entry](eng)
    assert type(ei.value) is CTO() and not isinstance(ei.value, OfficialDatabaseForbidden)
    assert calls == [] and eng.conn.in_transaction
    eng.conn.rollback(); eng.conn.close()


# ================================================================== CA-3：不提交调用方事务
def _open_tx(conn, mode):
    if mode == "implicit":
        conn.isolation_level = ""                                  # legacy implicit BEGIN before DML
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX', cash=cash-1 WHERE market='us' AND account_id='us'")
    elif mode == "explicit":
        conn.execute("BEGIN")
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX', cash=cash-1 WHERE market='us' AND account_id='us'")
    else:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE paper_accounts SET notes='CALLER-TX', cash=cash-1 WHERE market='us' AND account_id='us'")
    assert conn.in_transaction


def _committed_marker(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0]
    finally:
        c.close()


@pytest.mark.parametrize("mode", ["implicit", "explicit", "immediate"])
def test_CA3_migrate_paper_idempotency_never_commits_caller_tx(tmp_path, mode):
    db = fresh(tmp_path)
    b0, d0 = book(db), dump(db)
    conn = get_conn(db)
    _open_tx(conn, mode)
    stmts = []
    conn.set_trace_callback(stmts.append)
    tc0 = conn.total_changes
    with pytest.raises(CTO()) as ei:
        migrate_paper_idempotency(conn)
    conn.set_trace_callback(None)
    assert type(ei.value) is CTO() and not isinstance(ei.value, OfficialDatabaseForbidden)
    assert "open transaction" in str(ei.value)
    assert writes(stmts) == [] and conn.total_changes == tc0         # no COMMIT / ROLLBACK / DDL issued
    assert conn.in_transaction                                        # caller's transaction still open ...
    assert conn.execute("SELECT notes FROM paper_accounts WHERE market='us' AND account_id='us'").fetchone()[0] == "CALLER-TX"
    assert _committed_marker(db) != "CALLER-TX"                       # ... and not committed
    conn.rollback()                                                   # caller can roll back
    conn.close()
    assert book(db) == b0 and dump(db) == d0


@pytest.mark.parametrize("mode", ["implicit", "explicit", "immediate"])
@pytest.mark.parametrize("entry", list(ENTRIES))
def test_CA3_order_entries_never_commit_caller_tx(tmp_path, entry, mode):
    """All 4 entries behave identically inside a caller transaction: OfficialDatabaseForbidden propagates before any
    statement of the entry; the caller's uncommitted write is neither committed nor rolled back by the entry; after
    the caller's rollback there is no order / fill / cash / position / audit / outbox change."""
    db = fresh(tmp_path)
    eng = engine_with_pre(db)
    b0, d0 = book(db), dump(db)
    _open_tx(eng.conn, mode)
    stmts = []
    eng.conn.set_trace_callback(stmts.append)
    tc0 = eng.conn.total_changes
    with pytest.raises(CTO()) as ei:
        ENTRIES[entry](eng)
    eng.conn.set_trace_callback(None)
    assert type(ei.value) is CTO() and "open transaction" in str(ei.value)
    assert not isinstance(ei.value, OfficialDatabaseForbidden)
    assert writes(stmts) == [] and eng.conn.total_changes == tc0, stmts
    assert eng.conn.in_transaction
    assert _committed_marker(db) != "CALLER-TX"
    assert book(db) == b0                                              # nothing of the entry persisted
    eng.conn.rollback()
    eng.conn.isolation_level = None
    assert book(db) == b0 and dump(db) == d0
    # the engine stays usable after the caller rolled back
    assert ENTRIES["consistency"](eng) is not None
    eng.conn.close()


def test_CA3_caller_tx_commit_is_the_callers_decision(tmp_path):
    """After a refused entry the caller may also commit its own work; only the caller's write lands."""
    db = fresh(tmp_path)
    eng = engine_with_pre(db)
    b0 = book(db)
    _open_tx(eng.conn, "explicit")
    with pytest.raises(CTO()):
        ENTRIES["submit"](eng)
    eng.conn.commit()
    b1 = book(db)
    assert _committed_marker(db) == "CALLER-TX"
    assert b1["orders"] == b0["orders"] and b1["fills"] == b0["fills"] and b1["audit"] == b0["audit"]
    eng.conn.close()


@pytest.mark.parametrize("entry", list(ENTRIES))
def test_CA3_migration_failure_inside_entry_propagates_and_leaves_no_open_tx(tmp_path, monkeypatch, entry):
    """A failure inside migrate_paper_idempotency (own transaction) propagates out of every entry; the entry
    writes nothing and the connection has no open transaction afterwards (predictable state)."""
    db = fresh(tmp_path)
    eng = engine_with_pre(db)
    b0 = book(db)

    class Boom(RuntimeError):
        pass

    def bad_trigger(conn, name, sql):
        raise Boom("injected")
    inj = pytest.MonkeyPatch()
    try:
        inj.setattr(IDEMP, "_ensure_trigger", bad_trigger)
        with pytest.raises(Boom):
            ENTRIES[entry](eng)
        assert not eng.conn.in_transaction
    finally:
        inj.undo()
    assert book(db) == b0
    eng.conn.close()


# ================================================================== CA-4：共享连接的直接交集
@pytest.mark.parametrize("entry", ["migrate", "submit", "consistency"])
def test_CA4_shared_connection_other_threads_tx_not_committed(tmp_path, entry):
    """Thread A holds BEGIN IMMEDIATE with an uncommitted write on the shared engine connection
    (check_same_thread=False); thread B calls the migration / an entry on the same connection.
    B is refused (the connection is in a transaction); A's work is not committed and A can roll back."""
    db = fresh(tmp_path)
    eng = engine_with_pre(db)
    b0 = book(db)
    held, release, res = threading.Event(), threading.Event(), {}

    def holder():
        eng.conn.execute("BEGIN IMMEDIATE")
        eng.conn.execute("UPDATE paper_accounts SET notes='CALLER-TX' WHERE market='us' AND account_id='us'")
        held.set(); release.wait(10)
        res["a_in_tx"] = eng.conn.in_transaction
        eng.conn.rollback()

    t = threading.Thread(target=holder); t.start(); assert held.wait(10)
    try:
        if entry == "migrate":
            migrate_paper_idempotency(eng.conn)
        else:
            ENTRIES[entry](eng)
        res["b"] = "ok"
    except Exception as e:  # noqa: BLE001
        res["b"] = type(e).__name__
    res["committed_while_held"] = _committed_marker(db) == "CALLER-TX"
    release.set(); t.join(10)
    assert res["b"] == "CallerTransactionOpen"
    assert res["committed_while_held"] is False and res["a_in_tx"] is True
    assert _committed_marker(db) != "CALLER-TX" and book(db) == b0
    eng.conn.close()


def test_CA1_identity_rechecked_under_write_lock_before_first_write(tmp_path):
    """TOCTOU: identity is re-checked after the migration's own BEGIN IMMEDIATE and before its first write;
    a refusal at that point rolls back only the migration's own (empty) transaction and propagates."""
    db = fresh(tmp_path)
    c = sqlite3.connect(str(db))
    c.execute("DROP TABLE paper_outbox"); c.commit()
    d0 = dump(db)
    calls = []
    real = AI.refuse_official_db

    def second_call_refuses(conn):
        calls.append(1)
        if len(calls) >= 2:
            raise OfficialDatabaseForbidden("simulated: database became the official file under the write lock")
        return real(conn)
    inj = pytest.MonkeyPatch()
    stmts = []
    try:
        inj.setattr(AI, "refuse_official_db", second_call_refuses)
        c.set_trace_callback(stmts.append)
        with pytest.raises(OfficialDatabaseForbidden, match="under the write lock"):
            migrate_paper_idempotency(c)
        c.set_trace_callback(None)
    finally:
        inj.undo()
    assert len(calls) == 2 and not c.in_transaction
    assert [s.strip().upper() for s in writes(stmts)] == ["BEGIN IMMEDIATE", "ROLLBACK"] or \
        [s.strip().upper() for s in writes(stmts)] == ["BEGIN IMMEDIATE"], stmts
    c.close()
    assert dump(db) == d0
