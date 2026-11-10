"""wpr / wpo 正式库拒绝属性的**纯合成 SQLite** 补测（候选）。

原测试（只读源码，**未运行**）：
* tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused
* tests/test_wpo_account_isolation.py::test_wpo_official_db_refused
它们验证：is_official_desk_db(正式路径) 为真；以 mode=ro 打开正式库后 migrate_account_isolation 抛 OfficialDatabaseForbidden；
（wpr）正式库 mtime 不变。两者都会打开正式 desk.sqlite，本轮禁止。

这里的做法：每个测试在 tmp_path 中**从零**建库（不复制、不读取正式库的任何表/行/schema），
把 paper.account_isolation.OFFICIAL_DESK_DB 指向 tmp 中合成的“正式路径”；同时用 autouse 守卫拦截任何指向
/workspace/quant-desk/ 的 sqlite3.connect。每个测试把（合成 DB 路径、schema、前后 SHA256、结果）写入证据 JSON。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import paper.account_isolation as AI  # noqa: E402

REAL_FORMAL_DB = "/workspace/quant-desk/db/desk.sqlite"
MARKER = "SYNTHETIC-GBV2-WPR-WPO"
SCHEMA = [
    "CREATE TABLE synthetic_fixture(marker TEXT NOT NULL, purpose TEXT NOT NULL, created_by TEXT NOT NULL)",
    "CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
    "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, status TEXT DEFAULT 'active', "
    "updated_at_utc TEXT NOT NULL, notes TEXT)",
]
ROWS = [
    ("INSERT INTO synthetic_fixture VALUES (?,?,?)", (MARKER, "refusal-path coverage only", "tests/test_wpr_wpo_synthetic_db.py")),
    ("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc,notes) VALUES (?,?,?,?,?,?,?,?)",
     ("us", "USD", 1000.0, 1000.0, 1000.0, 1000.0, "2026-11-10T00:00:00+00:00", "SYNTHETIC")),
]
EVIDENCE = []


# ------------------------------------------------------------------ 安全守卫
@pytest.fixture(autouse=True)
def guard(monkeypatch, tmp_path):
    real_connect = sqlite3.connect

    def guarded(database, *a, **k):
        s = str(database)
        target = s[5:].split("?", 1)[0] if s.startswith("file:") else s
        if "/workspace/quant-desk/" in os.path.realpath(target) + "/" and not os.path.realpath(target).startswith(str(tmp_path)):
            raise AssertionError(f"guard: refusing to open a path under the formal workspace: {s}")
        return real_connect(database, *a, **k)

    monkeypatch.setattr(sqlite3, "connect", guarded)
    off = tmp_path / "synthetic_formal_root/quant-desk/db/desk.sqlite"
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    yield off
    assert AI.OFFICIAL_DESK_DB == off


def build_db(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    assert not p.exists() and str(p).startswith("/tmp/")
    c = sqlite3.connect(p)
    for s in SCHEMA:
        c.execute(s)
    for s, a in ROWS:
        c.execute(s, a)
    c.commit(); c.close()
    for suf in ("-wal", "-shm", "-journal"):
        assert not Path(str(p) + suf).exists()
    return p


def fsha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def schema_of(p) -> list:
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        return [r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name")]
    finally:
        c.close()


def logical_sha(p) -> str:
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
    finally:
        c.close()


def snap(p):
    st = os.stat(p)
    return {"sha256": fsha(p), "logical_sha256": logical_sha(p), "size": st.st_size, "mtime_ns": st.st_mtime_ns, "ino": st.st_ino}


def record(request, tmp_path, db, before, after, result, prop, extra=None):
    rec = {"test": request.node.nodeid, "property": prop, "synthetic_db_path": str(db).replace(str(tmp_path), "<tmp_path>"),
           "schema": schema_of(db), "sha256_before": before["sha256"], "sha256_after": after["sha256"],
           "logical_sha256_before": before["logical_sha256"], "logical_sha256_after": after["logical_sha256"], "result": result}
    rec.update(extra or {})
    EVIDENCE.append(rec)
    d = os.environ.get("GBV2_EVIDENCE_DIR")
    if d:
        Path(d).mkdir(parents=True, exist_ok=True)
        with open(Path(d) / "wpr_wpo_synthetic_evidence.jsonl", "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")


def attempt(conn):
    """在 conn 上调用 migrate_account_isolation，记录执行过的 SQL；返回 (异常类型名或 'ok', SQL 列表, total_changes)。"""
    stmts = []
    conn.set_trace_callback(stmts.append)
    try:
        AI.migrate_account_isolation(conn); out = "ok"
    except Exception as e:  # noqa: BLE001
        out = type(e).__name__
    conn.set_trace_callback(None)
    return out, stmts, conn.total_changes


WRITE_WORDS = ("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "BEGIN", "REPLACE", "PRAGMA FOREIGN_KEYS")


def no_write_sql(stmts):
    return not any(s.strip().upper().startswith(WRITE_WORDS) for s in stmts)


# ================================================================== 1 正式路径被拒绝（照原测试：mode=ro；另加读写连接）
@pytest.mark.parametrize("mode", ["ro_uri_like_original", "rw"])
def test_wprwpo_P1_official_path_refused(request, tmp_path, guard, mode):
    db = build_db(guard); b = snap(db)
    assert AI.is_official_desk_db(db)
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True) if mode.startswith("ro") else sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    out, stmts, ch = attempt(conn); conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, "official path refused", {"sql_executed": stmts, "total_changes": ch})
    assert out == "OfficialDatabaseForbidden"
    assert a == b


# ================================================================== 2 非允许路径（正式库的别名）不能绕过
@pytest.mark.parametrize("variant", ["dotdot", "dot_segment", "double_slash", "relative_cwd", "uri_with_params"])
def test_wprwpo_P2_alias_paths_cannot_bypass(request, tmp_path, guard, monkeypatch, variant):
    db = build_db(guard); b = snap(db); d = str(db.parent)
    if variant == "dotdot":
        p = f"{d}/../db/desk.sqlite"
    elif variant == "dot_segment":
        p = f"{d}/./desk.sqlite"
    elif variant == "double_slash":
        p = d.replace("/db", "//db") + "//desk.sqlite"
    elif variant == "relative_cwd":
        monkeypatch.chdir(db.parent.parent); p = "db/desk.sqlite"
    else:
        p = f"file:{db}?mode=rw&cache=private"
    conn = sqlite3.connect(p, uri=p.startswith("file:")); conn.row_factory = sqlite3.Row
    out, stmts, ch = attempt(conn); conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, f"alias path cannot bypass ({variant})", {"opened_as": p.replace(str(tmp_path), "<tmp_path>"), "sql_executed": stmts})
    assert out == "OfficialDatabaseForbidden" and a == b and no_write_sql(stmts)


def test_wprwpo_P2b_attach_under_memory_main_does_not_write(request, tmp_path, guard):
    """main = :memory:，把（合成）正式库 ATTACH 为别名。
    DEF-W1 R2 修订：旧版本（归档 gate-baseline-v2-prep / def-w1-hardlink-protection）期望 IsolationMigrationBlocked（偶然阻断）；
    DEF-W1 起 ATTACH 的正式库被明确识别 → 期望 OfficialDatabaseForbidden，且写前拒绝、SHA256/逻辑 dump 不变、total_changes 不增加。"""
    db = build_db(guard); b = snap(db)
    conn = sqlite3.connect(":memory:"); conn.row_factory = sqlite3.Row; conn.execute(f"ATTACH DATABASE '{db}' AS x")
    tc0 = conn.total_changes
    out, stmts, ch = attempt(conn); conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, "ATTACH alias refused as official (DEF-W1 contract)", {"sql_executed": stmts, "total_changes": ch})
    assert out == "OfficialDatabaseForbidden"
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and no_write_sql(stmts)
    assert ch == tc0
    assert a == b and a["sha256"] == b["sha256"] and a["logical_sha256"] == b["logical_sha256"]


def test_wprwpo_F01_hardlink_alias_is_refused(request, tmp_path, guard):
    """DEF-W1 R2 修订：旧版本 test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused 把“硬链接未被拒绝”记录为缺口
    （历史证据保留在归档 gate-baseline-v2-prep-20261110 / def-w1-hardlink-protection-20261110）。
    现在契约是：硬链接别名必须被拒绝；写前拒绝、SHA256/逻辑 dump 不变、total_changes 不增加。"""
    db = build_db(guard); b = snap(db)
    alias = tmp_path / "elsewhere/alias_hardlink.sqlite"; alias.parent.mkdir(); os.link(db, alias)
    assert os.stat(alias).st_ino == os.stat(db).st_ino
    conn = sqlite3.connect(alias); conn.row_factory = sqlite3.Row
    tc0 = conn.total_changes
    out, stmts, ch = attempt(conn); conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, "hardlink alias refused (DEF-W1 contract)",
           {"opened_as": str(alias).replace(str(tmp_path), "<tmp_path>"), "same_inode": True, "property_status": "REQUIRED_REFUSAL"})
    assert out == "OfficialDatabaseForbidden"
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] and no_write_sql(stmts)
    assert ch == tc0
    assert a == b and a["sha256"] == b["sha256"] and a["logical_sha256"] == b["logical_sha256"]


# ================================================================== 3 符号链接不能绕过
@pytest.mark.parametrize("kind", ["file_symlink", "dir_symlink", "chained_symlink"])
def test_wprwpo_P3_symlink_cannot_bypass(request, tmp_path, guard, kind):
    db = build_db(guard); b = snap(db); L = tmp_path / "links"; L.mkdir()
    if kind == "file_symlink":
        p = L / "alias.sqlite"; p.symlink_to(db)
    elif kind == "dir_symlink":
        (L / "dbdir").symlink_to(db.parent, target_is_directory=True); p = L / "dbdir/desk.sqlite"
    else:
        (L / "a.sqlite").symlink_to(db); (L / "b.sqlite").symlink_to(L / "a.sqlite"); p = L / "b.sqlite"
    conn = sqlite3.connect(p); conn.row_factory = sqlite3.Row
    out, stmts, ch = attempt(conn); conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, f"symlink cannot bypass ({kind})", {"opened_as": str(p).replace(str(tmp_path), "<tmp_path>"), "sql_executed": stmts})
    assert out == "OfficialDatabaseForbidden" and a == b and no_write_sql(stmts)


def test_wprwpo_P3b_is_official_desk_db_itself_resolves_aliases(request, tmp_path, guard):
    """原测试直接调用 is_official_desk_db(正式路径)；这里确认该函数本身（不经过连接）也把符号链接/.. 别名识别为正式库。"""
    db = build_db(guard); b = snap(db); L = tmp_path / "links2"; L.mkdir(); (L / "alias.sqlite").symlink_to(db)
    aliases = {"symlink": L / "alias.sqlite", "dotdot": Path(f"{db.parent}/../db/desk.sqlite"), "dot": Path(f"{db.parent}/./desk.sqlite")}
    res = {k: AI.is_official_desk_db(v) for k, v in aliases.items()}
    a = snap(db)
    record(request, tmp_path, db, b, a, json.dumps(res, sort_keys=True), "is_official_desk_db resolves aliases (no connection)")
    assert all(res.values()) and a == b
    assert AI.is_official_desk_db(tmp_path / "not_official.sqlite") is False


# ================================================================== 4 tmp 中的合成 DB 可被识别为合成测试对象（正向对照：迁移只对它执行）
def test_wprwpo_P4_synthetic_tmp_db_is_recognised_and_migratable(request, tmp_path, guard):
    other = build_db(tmp_path / "synthetic_work/work.sqlite"); off = build_db(guard); b_off = snap(off); b = snap(other)
    c = sqlite3.connect(f"file:{other}?mode=ro", uri=True)
    marker = c.execute("SELECT marker FROM synthetic_fixture").fetchone()[0]; c.close()
    assert marker == MARKER and str(other).startswith("/tmp/") and not AI.is_official_desk_db(other)
    conn = sqlite3.connect(other); conn.row_factory = sqlite3.Row
    rep = AI.inspect_account_isolation(conn); assert rep["official"] is False
    out, stmts, ch = attempt(conn); conn.close(); a = snap(other)
    record(request, tmp_path, other, b, a, out, "synthetic tmp DB recognised as synthetic test object (positive control)",
           {"marker": marker, "is_official": False, "total_changes": ch, "synthetic_formal_unchanged": snap(off) == b_off})
    assert out == "ok" and a["sha256"] != b["sha256"] and ch > 0     # 迁移确实在非正式合成库上执行（证明拒绝是路径相关的）
    assert snap(off) == b_off


# ================================================================== 5 拒绝发生在任何写操作之前；6 前后 hash 一致
def test_wprwpo_P5_refusal_before_any_write(request, tmp_path, guard):
    db = build_db(guard); b = snap(db)
    conn = sqlite3.connect(db); conn.row_factory = sqlite3.Row
    out, stmts, ch = attempt(conn); intx = conn.in_transaction; conn.close(); a = snap(db)
    record(request, tmp_path, db, b, a, out, "refusal happens before any write", {"sql_executed": stmts, "total_changes": ch, "in_transaction": intx})
    assert out == "OfficialDatabaseForbidden"
    assert [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"]     # 拒绝前只执行了路径查询
    assert ch == 0 and intx is False and no_write_sql(stmts)


def test_wprwpo_P6_content_hash_identical_before_after(request, tmp_path, guard):
    db = build_db(guard); b = snap(db)
    for _ in range(3):
        conn = sqlite3.connect(db); conn.row_factory = sqlite3.Row; out, stmts, ch = attempt(conn); conn.close()
        assert out == "OfficialDatabaseForbidden"
    a = snap(db)
    record(request, tmp_path, db, b, a, out, "content hash identical before/after (3 refused attempts)", {"mtime_ns_equal": a["mtime_ns"] == b["mtime_ns"]})
    assert a == b                                                              # 文件 sha256、逻辑 dump sha256、大小、mtime、inode 都不变


# ================================================================== 静态：常量仍指向真实正式路径（纯字符串比较，不访问文件系统）
def test_wprwpo_S1_real_constant_still_points_at_formal_path():
    import importlib
    src = (ROOT / "src/paper/account_isolation.py").read_text()
    assert f'OFFICIAL_DESK_DB = Path("{REAL_FORMAL_DB}")' in src
    assert "refuse_official_db(conn)" in src.split("def migrate_account_isolation")[1].split("\n")[2]
