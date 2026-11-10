"""DEF-W1 第二轮加固（R2）：正式路径消失/替换、WAL/SHM 消失/替换、fd 身份扫描不完整、已有事务——失败测试先行。

全部使用 tmp_path 中从零合成的“正式替身”（monkeypatch paper.account_isolation.OFFICIAL_DESK_DB）；
绝不打开、stat、link 真实 /workspace/quant-desk/db/ 下任何文件（autouse 守卫拦截）。
每个拒绝用例检查：拒绝前只执行 PRAGMA database_list、无写 SQL、total_changes 不增加、
被保护 inode 的 SHA256 / 逻辑 dump / mtime / size / (st_dev, st_ino) / schema 不变、无部分迁移。

“pin”：迁移进程启动时（模块导入）会记录正式库身份；测试里用 pin_official_identity() 模拟“进程启动早于路径被删除/替换”。
修复前代码没有该函数，这里用 getattr 取，缺失时为 no-op —— 因此修复前的行为被如实测到（而不是因 AttributeError 变红）。
"""
from __future__ import annotations

import builtins
import errno
import hashlib
import inspect
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import paper.account_isolation as AI  # noqa: E402

REAL_FORMAL_DIR = "/workspace/quant-desk/db"
SCHEMA = [
    "CREATE TABLE synthetic_fixture(marker TEXT NOT NULL, purpose TEXT NOT NULL)",
    "CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
    "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, status TEXT DEFAULT 'active', "
    "updated_at_utc TEXT NOT NULL, notes TEXT)",
]
ROWS = [
    ("INSERT INTO synthetic_fixture VALUES (?,?)", ("SYNTHETIC-DEF-W1-R2", "R2 hardening coverage")),
    ("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc,notes) VALUES (?,?,?,?,?,?,?,?)",
     ("us", "USD", 1000.0, 1000.0, 1000.0, 1000.0, "2026-11-10T00:00:00+00:00", "SYNTHETIC")),
]
MIGRATION_TABLES = {"paper_account_events", "paper_ledger_tips"}
FD_DIR = "/proc/self/fd"


def _is_real_formal(target) -> bool:
    if isinstance(target, int):
        return False
    try:
        s = os.fsdecode(target)
    except TypeError:
        return False
    if s.startswith("file:"):
        s = s[5:].split("?", 1)[0]
    if not s or s == ":memory:":
        return False
    rp = os.path.realpath(s)
    return rp == REAL_FORMAL_DIR or rp.startswith(REAL_FORMAL_DIR + "/")


@pytest.fixture(autouse=True)
def official(monkeypatch, tmp_path):
    real_connect, real_link, real_open = sqlite3.connect, os.link, builtins.open

    def g_connect(database, *a, **k):
        if _is_real_formal(database):
            raise AssertionError(f"R2 test guard: sqlite3.connect on real formal path blocked: {database}")
        return real_connect(database, *a, **k)

    def g_link(src, dst, *a, **k):
        if _is_real_formal(src) or _is_real_formal(dst):
            raise AssertionError(f"R2 test guard: os.link on real formal path blocked: {src} -> {dst}")
        return real_link(src, dst, *a, **k)

    def g_open(file, *a, **k):
        if _is_real_formal(file):
            raise AssertionError(f"R2 test guard: open on real formal path blocked: {file}")
        return real_open(file, *a, **k)

    monkeypatch.setattr(sqlite3, "connect", g_connect)
    monkeypatch.setattr(os, "link", g_link)
    monkeypatch.setattr(builtins, "open", g_open)
    off = tmp_path / "synthetic_formal_root/quant-desk/db/desk.sqlite"
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    build_db(off)
    yield off
    assert AI.OFFICIAL_DESK_DB == off


def pin():
    """模拟迁移进程在路径被删除/替换之前已启动（模块导入时记录身份）。修复前不存在 → no-op。"""
    f = getattr(AI, "pin_official_identity", None)
    if f is not None:
        f()


def disable_layer(mp, name, value):
    """纵深防御：关闭某一层后其余层必须单独有效（修复前不存在该属性 → raising=False 仅新增属性，无影响）。"""
    mp.setattr(AI, name, value, raising=False)


def build_db(p, wal=False):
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


def fsha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def meta(p):
    st = os.stat(p)
    return {"sha256": fsha(p), "size": st.st_size, "mtime_ns": st.st_mtime_ns, "id": (st.st_dev, st.st_ino)}


def logical(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        schema = tuple(r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"))
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        names = frozenset(r[0] for r in c.execute("SELECT name FROM sqlite_master"))
        return schema, dump, names
    finally:
        c.close()


def snap(p, with_logical=True, extra=()):
    out = {"main": meta(p)}
    for e in extra:
        out[str(e)] = meta(e) if os.path.exists(e) else None
    if with_logical:
        out["logical"] = logical(p)
    return out


def attempt(conn):
    stmts = []
    conn.row_factory = sqlite3.Row
    conn.set_trace_callback(stmts.append)
    tc0 = conn.total_changes
    try:
        AI.migrate_account_isolation(conn)
        out = "ok"
    except Exception as e:  # noqa: BLE001
        out = type(e).__name__
    finally:
        conn.set_trace_callback(None)
    return out, stmts, conn.total_changes - tc0


def write_like(stmts):
    pat = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|BEGIN|PRAGMA\s+FOREIGN_KEYS\s*=)", re.I)
    return [s for s in stmts if pat.search(s)]


def refused_no_write(conn, protected, with_logical=True, extra=(), close=True):
    """F 组断言：protected = 被保护 inode 当前可达的路径（可能是别名）。"""
    before = snap(protected, with_logical, extra)
    out, stmts, d = attempt(conn)
    if close:
        conn.close()
    after = snap(protected, with_logical, extra)
    assert out == "OfficialDatabaseForbidden", (out, stmts)
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"], stmts
    assert write_like(stmts) == [] and d == 0
    assert before == after
    if with_logical:
        assert not (MIGRATION_TABLES & after["logical"][2])
    return out


def opened(path):
    c = sqlite3.connect(path)
    c.execute("SELECT count(*) FROM paper_accounts").fetchone()  # 确保真正打开文件
    return c


def migrated_ok(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info(paper_accounts)")]
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    finally:
        c.close()
    return "account_id" in cols and "paper_account_events" in names


# ===================================================================== A 正式路径消失后的硬链接
def test_R2_A1_canonical_deleted_alias_still_open_refused(official, tmp_path):
    """题述流程：硬链接 alias → 打开并 SELECT → 删除 canonical → 迁移必须在写前拒绝（无需 pin）。"""
    alias = tmp_path / "aliasdir/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    c = opened(alias)
    os.unlink(official)
    assert not official.exists() and official.parent.exists() and os.stat(alias).st_nlink == 1
    refused_no_write(c, alias)


def test_R2_A2_canonical_and_directory_gone_pinned_identity_refused(official, tmp_path, monkeypatch):
    """进程启动后（pin）正式文件与其目录都消失；alias 的 nlink=1。关闭 fd 扫描层，文件层的 pin 必须单独拒绝。"""
    pin()
    alias = tmp_path / "aliasdir/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    c = opened(alias)
    os.unlink(official); os.rmdir(official.parent)
    disable_layer(monkeypatch, "_open_fd_identities", lambda: set())
    refused_no_write(c, alias)


def test_R2_A3_alias_path_swapped_after_canonical_gone_refused_by_fd_scan(official, tmp_path):
    """pin → 通过 alias 打开 → canonical 与目录消失 → alias 路径再被换成独立库：database_list 只看到独立库；
    本进程 fd 仍持有 pin 过的正式 inode → fd 扫描（含 pin 身份）必须拒绝。"""
    pin()
    alias = tmp_path / "aliasdir/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    c = opened(alias)
    os.unlink(official); os.rmdir(official.parent)
    moved = tmp_path / "aliasdir/moved.sqlite"
    os.rename(alias, moved)
    build_db(alias)
    refused_no_write(c, moved)


def test_R2_A4_is_official_desk_db_fails_closed_when_canonical_missing_but_dir_present(official, tmp_path):
    alias = tmp_path / "a4/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    os.unlink(official)
    assert AI.is_official_desk_db(alias) is True


# ===================================================================== B 正式路径被替换
def test_R2_B1_canonical_renamed_and_replaced_alias_refused(official, tmp_path):
    """题述流程：alias 打开 → canonical 改名 → canonical 处新建独立库 → 通过原 alias 连接迁移必须拒绝。"""
    alias = tmp_path / "b1/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    c = opened(alias)
    os.rename(official, official.parent / "desk.sqlite.renamed")
    build_db(official)
    assert not os.path.samefile(alias, official)
    refused_no_write(c, alias)


def test_R2_B2_canonical_replaced_and_old_name_deleted_pinned_refused(official, tmp_path, monkeypatch):
    """pin → alias 打开 → canonical 改名后旧名删除、canonical 新建独立库 → alias nlink=1；关闭 fd 层，pin 必须拒绝。"""
    pin()
    alias = tmp_path / "b2/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    c = opened(alias)
    old = official.parent / "desk.sqlite.old"
    os.rename(official, old); os.unlink(old)
    build_db(official)
    assert os.stat(alias).st_nlink == 1
    disable_layer(monkeypatch, "_open_fd_identities", lambda: set())
    refused_no_write(c, alias)


def test_R2_B3_replaced_canonical_fresh_independent_db_itself_is_protected(official, tmp_path):
    """替换后 canonical 上的新文件就是“当前正式库”：直接打开它也必须拒绝（路径 + 当前身份）。"""
    os.rename(official, official.parent / "gone.sqlite")
    build_db(official)
    refused_no_write(sqlite3.connect(official), official)


# ===================================================================== C WAL/SHM 存在 / 删除 / 替换 / 别名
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
    c = sqlite3.connect(official); c.execute("PRAGMA journal_mode=WAL"); c.close()
    proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(official)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert proc.stdout.readline().strip() == "READY"
    for s in ("-wal", "-shm"):
        assert os.path.exists(str(official) + s)
    yield official
    proc.stdin.write("\n"); proc.stdin.flush(); proc.wait(timeout=10)


def _sidecar_case(wal_official, tmp_path, suffix, action, pinned):
    if pinned:
        pin()
    copy = build_db(tmp_path / f"sc_{suffix[1:]}_{action}/copy.sqlite", wal=True)
    off_side = str(wal_official) + suffix
    alias_side = str(copy) + suffix
    if os.path.exists(alias_side):
        os.unlink(alias_side)
    os.link(off_side, alias_side)
    if action == "deleted":
        os.unlink(off_side)
    elif action == "replaced":
        new = tmp_path / f"new{suffix}"
        new.write_bytes(b"")
        os.replace(new, off_side)
    off_main_before = meta(wal_official)
    c = sqlite3.connect(copy)
    out = refused_no_write(c, copy, with_logical=False, extra=(alias_side,))
    assert meta(wal_official) == off_main_before
    return out


def test_R2_C1_F_wal_alias_while_official_wal_exists(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-wal", "present", pinned=False)


def test_R2_C2_official_wal_deleted_alias_remains_refused(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-wal", "deleted", pinned=True)


def test_R2_C3_official_wal_replaced_alias_remains_refused(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-wal", "replaced", pinned=True)


def test_R2_C4_independent_main_with_hardlinked_wal_of_unknown_origin_refused(official, tmp_path):
    """主库独立、-wal 是某个（非正式）文件的硬链接：来历不明的硬链接旁路文件，失败关闭。"""
    copy = build_db(tmp_path / "c4/copy.sqlite", wal=True)
    stray = tmp_path / "c4/stray.bin"; stray.write_bytes(b"")
    os.link(stray, str(copy) + "-wal")
    refused_no_write(sqlite3.connect(copy), copy, with_logical=False, extra=(str(copy) + "-wal",))


def test_R2_C5_F_shm_alias_while_official_shm_exists(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-shm", "present", pinned=False)


def test_R2_C6_official_shm_deleted_alias_remains_refused(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-shm", "deleted", pinned=True)


def test_R2_C7_official_shm_replaced_alias_remains_refused(wal_official, tmp_path):
    _sidecar_case(wal_official, tmp_path, "-shm", "replaced", pinned=True)


def test_R2_C8_main_alias_of_wal_mode_official_with_sidecars_refused(wal_official, tmp_path):
    alias = tmp_path / "c8/alias.sqlite"; alias.parent.mkdir()
    os.link(wal_official, alias)
    refused_no_write(sqlite3.connect(alias), alias, with_logical=False, extra=(str(wal_official) + "-wal",))


# ===================================================================== D /proc 不可用或身份扫描不完整
def _independent(tmp_path, name):
    return build_db(tmp_path / f"{name}/work.sqlite")


def _patch_listdir(mp, fn):
    real = os.listdir

    def fake(path=".", *a, **k):
        if isinstance(path, (str, bytes, os.PathLike)) and os.fsdecode(path) == FD_DIR:
            return fn(real)
        return real(path, *a, **k)

    mp.setattr(os, "listdir", fake)


def _refused_independent(tmp_path, name, patcher):
    p = _independent(tmp_path, name)
    c = sqlite3.connect(p)
    with pytest.MonkeyPatch.context() as mp:
        patcher(mp)
        before = snap(p)
        out, stmts, d = attempt(c)
    c.close()
    assert out == "OfficialDatabaseForbidden", out
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0
    assert snap(p) == before and not migrated_ok(p)


def test_R2_D1_proc_fd_dir_unavailable_fails_closed(official, tmp_path):
    def raiser(real):
        raise FileNotFoundError(errno.ENOENT, "synthetic: /proc not mounted", FD_DIR)
    _refused_independent(tmp_path, "d1", lambda mp: _patch_listdir(mp, raiser))


def test_R2_D2_proc_listdir_permission_error_fails_closed(official, tmp_path):
    def raiser(real):
        raise PermissionError(errno.EACCES, "synthetic: permission denied", FD_DIR)
    _refused_independent(tmp_path, "d2", lambda mp: _patch_listdir(mp, raiser))


def test_R2_D3_single_fd_identity_unreadable_fails_closed(official, tmp_path):
    held = open(tmp_path / "held.txt", "w")
    k = held.fileno()
    try:
        def patcher(mp):
            real_fstat, real_stat = os.fstat, os.stat

            def fstat(fd, *a, **kw):
                if fd == k:
                    raise PermissionError(errno.EACCES, "synthetic: fd identity unreadable")
                return real_fstat(fd, *a, **kw)

            def stat(path, *a, **kw):
                if not isinstance(path, int) and os.fsdecode(path) == f"{FD_DIR}/{k}":
                    raise PermissionError(errno.EACCES, "synthetic: fd identity unreadable", os.fsdecode(path))
                return real_stat(path, *a, **kw)

            mp.setattr(os, "fstat", fstat)
            mp.setattr(os, "stat", stat)
        _refused_independent(tmp_path, "d3", patcher)
    finally:
        held.close()


def test_R2_D4_fd_table_changing_during_scan_fails_closed(official, tmp_path):
    calls = {"n": 0}

    def changing(real):
        calls["n"] += 1
        return real(FD_DIR) + [str(900000 + calls["n"])]
    _refused_independent(tmp_path, "d4", lambda mp: _patch_listdir(mp, changing))
    assert calls["n"] >= 2


def test_R2_D5_unexpected_fd_entry_fails_closed(official, tmp_path):
    _refused_independent(tmp_path, "d5", lambda mp: _patch_listdir(mp, lambda real: real(FD_DIR) + ["not-a-number"]))


def test_R2_D6_closed_fd_between_listing_and_stat_is_not_a_failure(official, tmp_path):
    """正向：列出后已关闭的 fd（EBADF / ENOENT）不是身份读取失败（listdir 自己的目录 fd 每次都是这种情况）。"""
    p = _independent(tmp_path, "d6")
    c = sqlite3.connect(p)
    with pytest.MonkeyPatch.context() as mp:
        _patch_listdir(mp, lambda real: real(FD_DIR) + ["987654"])
        out, _, _ = attempt(c)
    c.close()
    assert out == "ok" and migrated_ok(p)


def test_R2_D7_E5_policy_holds_even_when_fd_scan_unavailable(official, tmp_path):
    """E5 保守策略：本进程持有正式 fd 时，无关合成库也拒绝；/proc 不可用时不能把“无法核验”当成“没有 fd”。"""
    holder = sqlite3.connect(f"file:{official}?mode=ro", uri=True)
    holder.execute("SELECT count(*) FROM synthetic_fixture").fetchone()
    try:
        def raiser(real):
            raise FileNotFoundError(errno.ENOENT, "synthetic: /proc not mounted", FD_DIR)
        _refused_independent(tmp_path, "d7", lambda mp: _patch_listdir(mp, raiser))
    finally:
        holder.close()


# ===================================================================== E 已有事务
def _caller_tx(tmp_path, name, start):
    p = _independent(tmp_path, name)
    before = snap(p)
    c = sqlite3.connect(p)
    start(c)
    assert c.in_transaction is True
    out, stmts, d = attempt(c)
    assert out == "OfficialDatabaseForbidden", out
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0
    c.rollback(); c.close()
    assert snap(p) == before and not migrated_ok(p)


def test_R2_E1_caller_implicit_transaction_refused(official, tmp_path):
    _caller_tx(tmp_path, "e1", lambda c: c.execute("INSERT INTO synthetic_fixture VALUES ('caller','implicit tx')"))


def test_R2_E2_caller_explicit_begin_refused(official, tmp_path):
    _caller_tx(tmp_path, "e2", lambda c: c.execute("BEGIN"))


def test_R2_E3_caller_begin_immediate_refused(official, tmp_path):
    _caller_tx(tmp_path, "e3", lambda c: c.execute("BEGIN IMMEDIATE"))


def test_R2_E4_without_caller_transaction_migration_takes_own_write_lock(official, tmp_path):
    p = _independent(tmp_path, "e4")
    c = sqlite3.connect(p)
    out, stmts, d = attempt(c); c.close()
    up = [s.strip().upper() for s in stmts]
    assert out == "ok" and "BEGIN IMMEDIATE" in up and d > 0 and migrated_ok(p)
    first_write = next(i for i, s in enumerate(up) if s.startswith(("CREATE", "ALTER", "INSERT", "DROP", "UPDATE")))
    assert up.index("BEGIN IMMEDIATE") < first_write


# ===================================================================== N 来历不明的硬链接 + 纵深防御
def test_R2_N1_independent_db_with_extra_hardlink_refused(official, tmp_path):
    p = _independent(tmp_path, "n1")
    other = tmp_path / "n1_elsewhere/extra_name.sqlite"; other.parent.mkdir()
    os.link(p, other)
    refused_no_write(sqlite3.connect(p), p)


def test_R2_N2_identity_layer_alone_refuses_official_hardlink(official, tmp_path, monkeypatch):
    disable_layer(monkeypatch, "_is_unknown_hardlink", lambda st: False)
    disable_layer(monkeypatch, "_open_fd_identities", lambda: set())
    alias = tmp_path / "n2/alias.sqlite"; alias.parent.mkdir()
    os.link(official, alias)
    refused_no_write(sqlite3.connect(alias), official)


def test_R2_N3_identity_layer_alone_refuses_official_wal_alias(wal_official, tmp_path, monkeypatch):
    disable_layer(monkeypatch, "_is_unknown_hardlink", lambda st: False)
    disable_layer(monkeypatch, "_open_fd_identities", lambda: set())
    _sidecar_case(wal_official, tmp_path, "-wal", "present", pinned=False)


def test_R2_N4_attach_refused_with_nlink_and_fd_layers_disabled(official, tmp_path, monkeypatch):
    disable_layer(monkeypatch, "_is_unknown_hardlink", lambda st: False)
    disable_layer(monkeypatch, "_open_fd_identities", lambda: set())
    c = sqlite3.connect(":memory:")
    c.execute("ATTACH DATABASE ? AS off", (str(official),))
    refused_no_write(c, official)


def test_R2_N5_attached_hardlink_of_unknown_origin_refused(official, tmp_path):
    main = _independent(tmp_path, "n5")
    att = _independent(tmp_path, "n5b")
    os.link(att, tmp_path / "n5b/second_name.sqlite")
    c = sqlite3.connect(main)
    c.execute("ATTACH DATABASE ? AS x", (str(att),))
    refused_no_write(c, main)


def _stat_raising_for(mp, target):
    """仅对 target 路径的 os.stat 抛 PermissionError（模拟无法核验），其余照常。"""
    real = os.stat
    t = os.fsdecode(target)

    def fake(path, *a, **k):
        if not isinstance(path, int) and os.fsdecode(path) == t:
            raise PermissionError(errno.EACCES, "synthetic: stat denied", t)
        return real(path, *a, **k)

    mp.setattr(os, "stat", fake)


def test_R2_N6_official_missing_and_directory_unverifiable_fails_closed(official, tmp_path):
    """变异 P03 补测（第一轮存活）：正式文件缺失且其目录 stat 失败 → 无法核验 → 必须拒绝，不得当作“未安装”。"""
    os.remove(official)
    _refused_independent(tmp_path, "n6", lambda mp: _stat_raising_for(mp, official.parent))
    with pytest.MonkeyPatch.context() as mp:
        _stat_raising_for(mp, official.parent)
        assert AI.is_official_desk_db(tmp_path / "n6/work.sqlite") is True


def test_R2_N7_sidecar_identity_unreadable_fails_closed(official, tmp_path):
    """变异 X05 补测（第一轮存活）：连接库 -wal 存在但其身份无法读取 → 必须拒绝，不得跳过。"""
    p = _independent(tmp_path, "n7")
    wal = Path(str(p) + "-wal"); wal.write_bytes(b"")  # 合成空 sidecar（tmp 内）
    _refused_independent_existing(p, lambda mp: _stat_raising_for(mp, wal))


def _refused_independent_existing(p, patcher):
    c = sqlite3.connect(p)
    with pytest.MonkeyPatch.context() as mp:
        patcher(mp)
        before = snap(p)
        out, stmts, d = attempt(c)
    c.close()
    assert out == "OfficialDatabaseForbidden", out
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and d == 0
    assert snap(p) == before and not migrated_ok(p)


# ===================================================================== S 静态：无旁路
def test_R2_S1_no_bypass_switch_and_refusal_first():
    src = Path(AI.__file__).read_text()
    assert "os.environ" not in src and "getenv" not in src
    for f in (AI.migrate_account_isolation, AI.refuse_official_db):
        assert list(inspect.signature(f).parameters) == ["conn"]
    lines = [l.strip() for l in inspect.getsource(AI.migrate_account_isolation).splitlines()]
    body = [l for l in lines[1:] if l and not l.startswith(('"""', "#"))]
    assert body[0] == "refuse_official_db(conn)"
