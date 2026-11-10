"""DEF-W1：硬链接 / 别名绕过正式数据库保护——纯合成 SQLite 隔离测试（失败测试先行）。

安全约束（本文件全部测试遵守）：
* 绝不打开、stat、link 真实正式库 /workspace/quant-desk/db/desk.sqlite 及其 -wal/-shm。
* autouse 守卫把 paper.account_isolation.OFFICIAL_DESK_DB 指向 tmp_path 下从零合成的“正式替身”，
  并拦截任何指向 /workspace/quant-desk/ 的 sqlite3.connect / os.link / os.stat / open。
* 每个“拒绝”用例都做 F 组检查：拒绝前无写 SQL、total_changes 不变、文件 SHA256 / 逻辑转储 / mtime / size /
  (st_dev, st_ino) 不变、无部分迁移（schema 不变）。

矩阵分组：A 正常路径 / B 路径别名 / C 文件身份（硬链接核心）/ D SQLite 特殊情形 / E 正向迁移 / G 失败关闭 / H 无旁路。
"""
from __future__ import annotations

import builtins
import hashlib
import inspect
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import paper.account_isolation as AI  # noqa: E402

REAL_FORMAL_DIR = "/workspace/quant-desk/db"
MARKER = "SYNTHETIC-DEF-W1"
SCHEMA = [
    "CREATE TABLE synthetic_fixture(marker TEXT NOT NULL, purpose TEXT NOT NULL)",
    "CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
    "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, status TEXT DEFAULT 'active', "
    "updated_at_utc TEXT NOT NULL, notes TEXT)",
]
ROWS = [
    ("INSERT INTO synthetic_fixture VALUES (?,?)", (MARKER, "DEF-W1 hardlink/alias refusal coverage")),
    ("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc,notes) VALUES (?,?,?,?,?,?,?,?)",
     ("us", "USD", 1000.0, 1000.0, 1000.0, 1000.0, "2026-11-10T00:00:00+00:00", "SYNTHETIC")),
]
MIGRATION_TABLES = {"paper_account_events", "paper_ledger_tips"}


def _is_real_formal(target) -> bool:
    try:
        s = os.fsdecode(target) if not isinstance(target, int) else ""
    except TypeError:
        return False
    if s.startswith("file:"):
        s = s[5:].split("?", 1)[0]
    if not s:
        return False
    rp = os.path.realpath(s)
    return rp == REAL_FORMAL_DIR or rp.startswith(REAL_FORMAL_DIR + "/")


# ------------------------------------------------------------------ 安全守卫
@pytest.fixture(autouse=True)
def official(monkeypatch, tmp_path):
    real_connect, real_link, real_open = sqlite3.connect, os.link, builtins.open

    def g_connect(database, *a, **k):
        if _is_real_formal(database):
            raise AssertionError(f"W1 test guard: sqlite3.connect on real formal path blocked: {database}")
        return real_connect(database, *a, **k)

    def g_link(src, dst, *a, **k):
        if _is_real_formal(src) or _is_real_formal(dst):
            raise AssertionError(f"W1 test guard: os.link on real formal path blocked: {src} -> {dst}")
        return real_link(src, dst, *a, **k)

    def g_open(file, *a, **k):
        if not isinstance(file, int) and _is_real_formal(file):
            raise AssertionError(f"W1 test guard: open on real formal path blocked: {file}")
        return real_open(file, *a, **k)

    monkeypatch.setattr(sqlite3, "connect", g_connect)
    monkeypatch.setattr(os, "link", g_link)
    monkeypatch.setattr(builtins, "open", g_open)
    off = tmp_path / "synthetic_formal_root/quant-desk/db/desk.sqlite"
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    build_db(off)
    yield off
    assert AI.OFFICIAL_DESK_DB == off


def build_db(p: Path, wal: bool = False) -> Path:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    assert not p.exists() and str(p).startswith("/tmp/")
    c = sqlite3.connect(p)
    if wal:
        assert c.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    for s in SCHEMA:
        c.execute(s)
    for s, a in ROWS:
        c.execute(s, a)
    c.commit(); c.close()
    return p


def fsha(p) -> str:
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def logical(p) -> tuple:
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        schema = tuple(r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"))
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
        return schema, dump, names
    finally:
        c.close()


def snap(p, files=("",), logical_check=True):
    out = {}
    for suf in files:
        f = str(p) + suf
        if os.path.exists(f):
            st = os.stat(f)
            out[suf] = {"sha256": fsha(f), "size": st.st_size, "mtime_ns": st.st_mtime_ns, "id": (st.st_dev, st.st_ino)}
        else:
            out[suf] = None
    if logical_check:
        out["logical"] = logical(p)
    return out


def attempt(conn):
    stmts = []
    conn.row_factory = sqlite3.Row  # 与生产 get_conn 一致（迁移代码按列名取值）
    conn.set_trace_callback(stmts.append)
    tc0 = conn.total_changes
    try:
        AI.migrate_account_isolation(conn)
        out = "ok"
    except Exception as e:  # noqa: BLE001 — 记录异常类型供断言
        out = type(e).__name__
    finally:
        conn.set_trace_callback(None)
    return out, stmts, conn.total_changes - tc0


def write_like(stmts):
    pat = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|BEGIN|PRAGMA\s+FOREIGN_KEYS\s*=)", re.I)
    return [s for s in stmts if pat.search(s)]


def assert_refused_without_write(conn, target, files=("",), logical_check=True):
    """F 组：拒绝 + 无写 + total_changes 不变 + 文件/逻辑/元数据/身份不变 + 无部分迁移。"""
    before = snap(target, files, logical_check)
    out, stmts, dchanges = attempt(conn)
    conn.close()
    after = snap(target, files, logical_check)
    assert out == "OfficialDatabaseForbidden", (out, stmts)
    assert write_like(stmts) == [], stmts
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"], stmts
    assert dchanges == 0
    assert before == after
    if logical_check:
        assert not (MIGRATION_TABLES & after["logical"][2])
    return before, after


def migrated_ok(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info(paper_accounts)")]
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    finally:
        c.close()
    return "account_id" in cols and "paper_account_events" in names


# ======================================================================== A 正常路径
def test_A1_direct_path_refused(official):
    assert_refused_without_write(sqlite3.connect(official), official)


def test_A2_ro_uri_refused(official):
    assert_refused_without_write(sqlite3.connect(f"file:{official}?mode=ro", uri=True), official)


def test_A3_rw_uri_refused(official):
    assert_refused_without_write(sqlite3.connect(f"file:{official}?mode=rw", uri=True), official)


def test_A4_is_official_desk_db_on_canonical_path(official):
    assert AI.is_official_desk_db(official) is True


# ======================================================================== B 路径别名
def test_B1_dotdot_path_refused(official):
    alias = str(official.parent / ".." / "db" / official.name)
    assert ".." in alias
    assert AI.is_official_desk_db(alias) is True
    assert_refused_without_write(sqlite3.connect(alias), official)


def test_B2_dot_slash_path_refused(official):
    alias = str(official.parent) + "/./" + official.name
    assert_refused_without_write(sqlite3.connect(alias), official)


def test_B3_double_slash_path_refused(official):
    alias = str(official.parent) + "//" + official.name
    assert_refused_without_write(sqlite3.connect(alias), official)


def test_B4_relative_path_refused(official, monkeypatch, tmp_path):
    monkeypatch.chdir(official.parent.parent)
    assert AI.is_official_desk_db("db/desk.sqlite") is True
    assert_refused_without_write(sqlite3.connect("db/desk.sqlite"), official)


def test_B5_uri_with_extra_parameters_refused(official):
    c = sqlite3.connect(f"file:{official}?mode=rw&cache=private&psow=1", uri=True)
    assert_refused_without_write(c, official)


def test_B6_file_symlink_refused(official, tmp_path):
    s = tmp_path / "elsewhere/link.sqlite"; s.parent.mkdir()
    s.symlink_to(official)
    assert AI.is_official_desk_db(s) is True
    assert_refused_without_write(sqlite3.connect(s), official)


def test_B7_directory_symlink_refused(official, tmp_path):
    d = tmp_path / "dirlink"
    d.symlink_to(official.parent, target_is_directory=True)
    assert AI.is_official_desk_db(d / official.name) is True
    assert_refused_without_write(sqlite3.connect(d / official.name), official)


def test_B8_multi_level_symlink_refused(official, tmp_path):
    l1 = tmp_path / "l1.sqlite"; l1.symlink_to(official)
    l2 = tmp_path / "l2.sqlite"; l2.symlink_to(l1)
    d = tmp_path / "dl"; d.symlink_to(tmp_path, target_is_directory=True)
    assert AI.is_official_desk_db(d / "l2.sqlite") is True
    assert_refused_without_write(sqlite3.connect(d / "l2.sqlite"), official)


# ======================================================================== C 文件身份（核心：硬链接）
def test_C1_CORE_hardlink_alias_refused(official, tmp_path):
    h = tmp_path / "alias/desk_alias.sqlite"; h.parent.mkdir()
    os.link(official, h)
    assert (os.stat(h).st_dev, os.stat(h).st_ino) == (os.stat(official).st_dev, os.stat(official).st_ino)
    assert os.path.realpath(h) != os.path.realpath(official)
    assert AI.is_official_desk_db(h) is True
    assert_refused_without_write(sqlite3.connect(h), official)


def test_C1b_inspect_reports_hardlink_as_official(official, tmp_path):
    h = tmp_path / "alias2.sqlite"; os.link(official, h)
    c = sqlite3.connect(f"file:{h}?mode=ro", uri=True)
    try:
        assert AI.inspect_account_isolation(c)["official"] is True
    finally:
        c.close()


def test_C2_multiple_hardlinks_all_refused(official, tmp_path):
    links = []
    for i in range(3):
        h = tmp_path / f"multi/h{i}.sqlite"; h.parent.mkdir(exist_ok=True)
        os.link(official if i == 0 else links[-1], h)
        links.append(h)
    assert os.stat(official).st_nlink == 4
    for h in links:
        assert AI.is_official_desk_db(h) is True
        assert_refused_without_write(sqlite3.connect(h), official)


def test_C3_hardlink_from_other_directory_via_relative_path(official, tmp_path, monkeypatch):
    other = tmp_path / "other_dir/nested"; other.mkdir(parents=True)
    os.link(official, other / "x.sqlite")
    monkeypatch.chdir(other)
    assert AI.is_official_desk_db("x.sqlite") is True
    assert_refused_without_write(sqlite3.connect("x.sqlite"), official)


def test_C4_same_inode_different_name_refused(official, tmp_path):
    h = tmp_path / "renamed/work_copy.db"; h.parent.mkdir()
    os.link(official, h)
    assert os.path.samefile(h, official)
    assert_refused_without_write(sqlite3.connect(f"file:{h}?mode=rw", uri=True), official)


def test_C5_different_inode_same_filename_is_not_official(official, tmp_path):
    other = build_db(tmp_path / "independent/quant-desk/db/desk.sqlite")
    assert not os.path.samefile(other, official)
    assert AI.is_official_desk_db(other) is False
    off_before = snap(official)
    c = sqlite3.connect(other)
    out, _, _ = attempt(c); c.close()
    assert out == "ok" and migrated_ok(other)
    assert snap(official) == off_before


def test_C6a_TOCTOU_path_swapped_after_open_still_refused(official, tmp_path):
    """连接打开的是官方 inode 的硬链接，随后路径被换成独立库：database_list 指向的路径现在 stat 到独立 inode，
    但本进程仍持有官方 inode 的 fd → 必须拒绝（/proc/self/fd 身份扫描）。"""
    p = tmp_path / "race/target.sqlite"; p.parent.mkdir()
    os.link(official, p)
    c = sqlite3.connect(p)
    c.execute("SELECT count(*) FROM paper_accounts").fetchone()  # 确保真正打开文件
    os.rename(p, tmp_path / "race/moved_away.sqlite")
    build_db(p)
    assert not os.path.samefile(p, official)
    assert_refused_without_write(c, official)


def test_C6b_TOCTOU_path_replaced_by_official_after_first_check(official, tmp_path, monkeypatch):
    """首次检查与预检时是独立库；预检之后、BEGIN IMMEDIATE 之前路径被替换为官方 inode 的硬链接。SQLite 写入仍落在已打开的独立 inode 上，
    且锁内复核按 database_list 路径重新识别 → 必须拒绝（回滚），官方替身在 SHA/逻辑/身份上不变。"""
    p = build_db(tmp_path / "race2/target.sqlite")
    c = sqlite3.connect(p)
    c.execute("SELECT count(*) FROM paper_accounts").fetchone()
    real_inspect = AI.inspect_account_isolation
    calls = {"n": 0}

    def inspect_then_swap(conn):
        rep = real_inspect(conn)   # 预检时目标仍是独立库（未被识别为官方）
        calls["n"] += 1
        os.rename(p, tmp_path / "race2/independent_moved.sqlite")
        os.link(official, p)       # 预检之后、写锁之前：路径被换成官方 inode
        return rep

    monkeypatch.setattr(AI, "inspect_account_isolation", inspect_then_swap)
    before = snap(official)
    out, stmts, _ = attempt(c); c.close()
    assert snap(official) == before
    assert out == "OfficialDatabaseForbidden", out
    assert calls["n"] == 1
    moved = tmp_path / "race2/independent_moved.sqlite"
    assert not migrated_ok(moved), "re-check must roll back: no partial migration on the opened inode"


def test_C7_hardlink_refused_even_if_canonical_path_is_shadowed(official, tmp_path):
    """官方替身路径本身保持不变，别名在完全不同的目录树下（模拟 bind/复制目录场景的可测近似）。"""
    far = tmp_path / "a/b/c/d/e"; far.mkdir(parents=True)
    os.link(official, far / "desk.sqlite")
    assert_refused_without_write(sqlite3.connect(far / "desk.sqlite"), official)


# ======================================================================== D SQLite 特殊情形
def test_D1_attach_official_under_memory_main_refused(official):
    c = sqlite3.connect(":memory:")
    c.execute("ATTACH DATABASE ? AS off", (str(official),))
    assert_refused_without_write(c, official)


def test_D1b_attach_hardlink_under_independent_main_refused(official, tmp_path):
    main = build_db(tmp_path / "main_indep.sqlite")
    h = tmp_path / "att_alias.sqlite"; os.link(official, h)
    c = sqlite3.connect(main)
    c.execute("ATTACH DATABASE ? AS x", (str(h),))
    main_before = snap(main)
    assert_refused_without_write(c, official)
    assert snap(main) == main_before


def test_D2_file_uri_hardlink_refused(official, tmp_path):
    h = tmp_path / "uri_alias.sqlite"; os.link(official, h)
    assert_refused_without_write(sqlite3.connect(f"file:{h}", uri=True), official)


def test_D3_mode_ro_hardlink_refused(official, tmp_path):
    h = tmp_path / "ro_alias.sqlite"; os.link(official, h)
    assert_refused_without_write(sqlite3.connect(f"file:{h}?mode=ro", uri=True), official)


def test_D4_mode_rw_hardlink_refused(official, tmp_path):
    h = tmp_path / "rw_alias.sqlite"; os.link(official, h)
    assert_refused_without_write(sqlite3.connect(f"file:{h}?mode=rw", uri=True), official)


HOLDER = r"""
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
assert c.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
c.execute("PRAGMA wal_autocheckpoint=0")
c.execute("INSERT INTO synthetic_fixture VALUES ('holder-frame','wal frame kept by holder process')")
c.commit()
print("READY", flush=True)
sys.stdin.readline()
c.close()
"""


@pytest.fixture
def wal_official(official):
    """把合成正式替身切到 WAL，并由**另一个进程**持有连接，使 -wal/-shm 在测试期间真实存在。"""
    c = sqlite3.connect(official); c.execute("PRAGMA journal_mode=WAL"); c.close()
    proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(official)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert proc.stdout.readline().strip() == "READY"
    assert os.path.exists(str(official) + "-wal") and os.path.exists(str(official) + "-shm")
    assert os.stat(str(official) + "-wal").st_size > 0
    yield official
    proc.stdin.write("\n"); proc.stdin.flush(); proc.wait(timeout=10)


def test_D5_wal_mode_official_with_sidecars_refused(wal_official):
    c = sqlite3.connect(wal_official)
    assert_refused_without_write(c, wal_official, files=("", "-wal"))
    assert os.path.exists(str(wal_official) + "-shm")


def test_D5b_wal_mode_hardlink_refused(wal_official, tmp_path):
    h = tmp_path / "wal_alias.sqlite"; os.link(wal_official, h)
    before_shm_id = os.stat(str(wal_official) + "-shm").st_ino
    assert_refused_without_write(sqlite3.connect(h), wal_official, files=("", "-wal"))
    assert os.stat(str(wal_official) + "-shm").st_ino == before_shm_id


def test_D6_wal_sidecar_hardlinked_to_official_wal_refused(wal_official, tmp_path):
    """主文件是独立 inode，但其 -wal 是官方 -wal 的硬链接：任何写都会进入官方 WAL → 必须在打开前（迁移前）拒绝。
    注意：这里不让 SQLite 打开该连接之前读取任何页，只在 sqlite3.connect（惰性打开）后直接调用迁移。"""
    copy = build_db(tmp_path / "sidecar/copy.sqlite", wal=True)
    os.link(str(wal_official) + "-wal", str(copy) + "-wal")
    before = snap(wal_official, files=("", "-wal"), logical_check=False)
    c = sqlite3.connect(copy)
    out, stmts, d = attempt(c); c.close()
    after = snap(wal_official, files=("", "-wal"), logical_check=False)
    assert out == "OfficialDatabaseForbidden", (out, stmts)
    assert write_like(stmts) == [] and d == 0
    assert before == after


def test_D7_temp_and_memory_rows_are_ignored(official, tmp_path):
    p = build_db(tmp_path / "tmpdb.sqlite")
    c = sqlite3.connect(p)
    c.execute("CREATE TEMP TABLE t(x)")
    c.execute("ATTACH DATABASE ':memory:' AS mem")
    out, _, _ = attempt(c); c.close()
    assert out == "ok" and migrated_ok(p)


# ======================================================================== E 正向：独立合成库仍可迁移
def test_E1_independent_tmp_db_still_migrates(official, tmp_path):
    p = build_db(tmp_path / "indep/work.sqlite")
    off_before = snap(official)
    c = sqlite3.connect(p)
    out, stmts, d = attempt(c); c.close()
    assert out == "ok", out
    assert d > 0 and migrated_ok(p)
    assert snap(official) == off_before
    c = sqlite3.connect(p)
    out2, _, _ = attempt(c); c.close()
    assert out2 == "ok"  # 可重复执行


def test_E2_independent_db_in_wal_mode_still_migrates(official, tmp_path):
    p = build_db(tmp_path / "indep_wal/work.sqlite", wal=True)
    c = sqlite3.connect(p)
    out, _, _ = attempt(c); c.close()
    assert out == "ok" and migrated_ok(p)


def test_E3_symlink_to_independent_db_still_migrates(official, tmp_path):
    p = build_db(tmp_path / "indep3/real.sqlite")
    s = tmp_path / "indep3/link.sqlite"; s.symlink_to(p)
    c = sqlite3.connect(s)
    out, _, _ = attempt(c); c.close()
    assert out == "ok" and migrated_ok(p)


def test_E4_official_absent_independent_db_migrates(official, tmp_path):
    # DEF-W1 R2：“正式库未安装”= 正式文件及其目录都不存在（R2 起，目录存在而文件缺失属于身份不确定 → 失败关闭，见 test_R2_A1/A4）
    os.unlink(official)
    os.rmdir(official.parent)
    p = build_db(tmp_path / "indep4/work.sqlite")
    c = sqlite3.connect(p)
    out, _, _ = attempt(c); c.close()
    assert out == "ok" and migrated_ok(p)
    assert AI.is_official_desk_db(tmp_path / "nonexistent.sqlite") is False


def test_E5_documented_fail_closed_when_process_holds_official_open(official, tmp_path):
    """设计取舍（文档化）：本进程若同时持有官方库的 fd，即便目标是独立库也拒绝（无法排除 fd 级别别名）。"""
    holder = sqlite3.connect(f"file:{official}?mode=ro", uri=True)
    holder.execute("SELECT count(*) FROM synthetic_fixture").fetchone()
    try:
        p = build_db(tmp_path / "indep5/work.sqlite")
        c = sqlite3.connect(p)
        before = snap(p)
        out, stmts, d = attempt(c); c.close()
        assert out == "OfficialDatabaseForbidden" and d == 0 and write_like(stmts) == []
        assert snap(p) == before
    finally:
        holder.close()
    c = sqlite3.connect(p)
    out, _, _ = attempt(c); c.close()
    assert out == "ok"


# ======================================================================== G 身份不确定 → 失败关闭
def _stat_fail_for(mp, predicate, exc=PermissionError):
    """在独立的 MonkeyPatch 上下文里让 os.stat 对指定（合成）路径失败；不影响 autouse 守卫。"""
    real_stat = os.stat

    def fake(path, *a, **k):
        if not isinstance(path, int) and predicate(os.fsdecode(path)):
            raise exc(13, "synthetic stat failure", os.fsdecode(path))
        return real_stat(path, *a, **k)

    mp.setattr(os, "stat", fake)


def test_G1_official_stat_failure_fails_closed(official, tmp_path, monkeypatch):
    p = build_db(tmp_path / "g1/work.sqlite")
    before = snap(p)
    c = sqlite3.connect(p)
    with pytest.MonkeyPatch.context() as mp:
        _stat_fail_for(mp, lambda s: s == str(official))
        out, stmts, d = attempt(c)
    c.close()
    assert out == "OfficialDatabaseForbidden" and d == 0 and write_like(stmts) == []
    assert snap(p) == before


def test_G2_connection_file_stat_failure_fails_closed(official, tmp_path, monkeypatch):
    p = build_db(tmp_path / "g2/work.sqlite")
    before = snap(p)
    c = sqlite3.connect(p)
    c.execute("SELECT 1 FROM paper_accounts").fetchone()
    with pytest.MonkeyPatch.context() as mp:
        _stat_fail_for(mp, lambda s: s == str(p))
        out, stmts, d = attempt(c)
    c.close()
    assert out == "OfficialDatabaseForbidden" and d == 0 and write_like(stmts) == []
    assert snap(p) == before


def test_G3_unlinked_connection_file_fails_closed(official, tmp_path):
    p = build_db(tmp_path / "g3/work.sqlite")
    c = sqlite3.connect(p)
    c.execute("SELECT 1 FROM paper_accounts").fetchone()
    os.unlink(p)
    out, stmts, d = attempt(c); c.close()
    assert out == "OfficialDatabaseForbidden" and d == 0 and write_like(stmts) == []


def test_G4_database_list_failure_fails_closed(official, tmp_path):
    class Boom:
        total_changes = 0
        in_transaction = False

        def set_trace_callback(self, cb):
            pass

        def execute(self, sql, *a):
            if "database_list" in sql.lower():
                raise sqlite3.OperationalError("synthetic database_list failure")
            raise AssertionError(f"must not execute anything else: {sql}")

        def close(self):
            pass

    with pytest.raises(AI.OfficialDatabaseForbidden):
        AI.migrate_account_isolation(Boom())


def test_G5_is_official_desk_db_fails_closed_on_stat_error(official, tmp_path, monkeypatch):
    p = build_db(tmp_path / "g5/work.sqlite")
    with pytest.MonkeyPatch.context() as mp:
        _stat_fail_for(mp, lambda s: s == str(p))
        res = AI.is_official_desk_db(p)
    assert res is True


def test_G6_same_inode_number_on_different_device_is_not_official(official, tmp_path, monkeypatch):
    """st_ino 相同但 st_dev 不同 ≠ 同一文件（需比较 (st_dev, st_ino) 二元组）。"""
    p = build_db(tmp_path / "g6/work.sqlite")
    real_stat = os.stat
    off_st = real_stat(official)

    def fake(path, *a, **k):
        st = real_stat(path, *a, **k)
        if not isinstance(path, int) and os.fsdecode(path) == str(p):
            vals = list(st); vals[1] = off_st.st_ino; vals[2] = off_st.st_dev + 1
            return os.stat_result(vals)
        return st

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(os, "stat", fake)
        res = AI.is_official_desk_db(p)
        c = sqlite3.connect(p)
        out, _, _ = attempt(c)
    c.close()
    assert res is False
    assert out == "ok"


def test_G7_same_device_different_inode_is_not_official(official, tmp_path):
    p = build_db(tmp_path / "g7/work.sqlite")
    assert os.stat(p).st_dev == os.stat(official).st_dev
    assert AI.is_official_desk_db(p) is False


# ======================================================================== H 无旁路 / 拒绝在任何写之前
def test_H1_no_bypass_switch_in_protection_code():
    src = Path(AI.__file__).read_text()
    assert "os.environ" not in src and "getenv" not in src
    assert list(inspect.signature(AI.migrate_account_isolation).parameters) == ["conn"]
    assert list(inspect.signature(AI.refuse_official_db).parameters) == ["conn"]


def test_H2_refusal_is_first_statement_and_not_wrapped_in_try():
    lines = [l.strip() for l in inspect.getsource(AI.migrate_account_isolation).splitlines()]
    body = [l for l in lines[1:] if l and not l.startswith(('"""', "#"))]
    assert body[0] == "refuse_official_db(conn)"


def test_H3_recheck_under_write_lock_before_first_write(official, tmp_path, monkeypatch):
    """BEGIN IMMEDIATE 之后、第一条写之前必须复核身份。"""
    p = build_db(tmp_path / "h3/work.sqlite")
    seen = []
    real_refuse = AI.refuse_official_db

    def spy(conn):
        seen.append(conn.in_transaction)
        return real_refuse(conn)

    monkeypatch.setattr(AI, "refuse_official_db", spy)
    c = sqlite3.connect(p)
    out, stmts, _ = attempt(c); c.close()
    assert out == "ok"
    assert seen[:1] == [False] and True in seen, seen
    up = [s.strip().upper() for s in stmts]
    first_write = next(i for i, s in enumerate(up) if s.startswith(("CREATE", "ALTER", "INSERT", "DROP", "UPDATE")))
    begin = up.index("BEGIN IMMEDIATE")
    lists = [i for i, s in enumerate(up) if s == "PRAGMA DATABASE_LIST"]
    assert any(begin < i < first_write for i in lists), up


# ======================================================================== 纵深防御：各层单独有效（变异测试补强）
def test_D1c_attach_refused_without_fd_scan_layer(official, monkeypatch):
    """ATTACH 的拒绝不能只靠 /proc/self/fd 扫描：关闭该层后，database_list 的附加库行检查本身必须拒绝。"""
    monkeypatch.setattr(AI, "_process_holds_official", lambda _o: False, raising=False)
    c = sqlite3.connect(":memory:")
    c.execute("ATTACH DATABASE ? AS off", (str(official),))
    assert_refused_without_write(c, official)


def test_C1c_hardlink_refused_without_fd_scan_layer(official, tmp_path, monkeypatch):
    monkeypatch.setattr(AI, "_process_holds_official", lambda _o: False, raising=False)
    h = tmp_path / "nofd/alias.sqlite"; h.parent.mkdir()
    os.link(official, h)
    assert_refused_without_write(sqlite3.connect(h), official)


def test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain(official, tmp_path):
    p = build_db(tmp_path / "g8/work.sqlite")
    with pytest.MonkeyPatch.context() as mp:
        _stat_fail_for(mp, lambda s: s == str(official))
        res = AI.is_official_desk_db(p)
    assert res is True
