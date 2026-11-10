"""t44ua9：init_desk.py / paper_smoke.py / validate_paper_engine.py 的模拟库安全适配测试。

只使用 pytest tmp_path 下新建的临时合成数据库。对正式 desk.sqlite / -wal / -shm 只做 os.stat / lexists（元数据），
从不打开。测试中不包含任何真实持仓数值。

要求（指令 t44ua9 四、六）：
- 不再调用 seed_real_holdings；不导出 / 覆盖 real_holdings/snapshot.json；无硬编码或虚构持仓；
- 必须显式提供 --sim-db（一个新的模拟数据库路径）；缺失时安全退出（exit 2 + 明确错误），无任何默认库 / 正式库 / 其他库降级；
- 正式库（路径、目录、替身、硬链接、旁路 -wal）一律在打开前拒绝；init_desk 不得对正式库建表或迁移；
- 不假设 research.sqlite / paper_sim.sqlite 存在；
- 异常时不留下部分写入（构建在临时兄弟文件中进行，成功后才以不覆盖方式落位）。
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import paper.account_isolation as AI  # noqa: E402

SCRIPTS = ("init_desk", "paper_smoke", "validate_paper_engine")
FORMAL_DIR = "/workspace/quant-desk/db"
FORMAL = FORMAL_DIR + "/desk.sqlite"


def load(name):
    spec = importlib.util.spec_from_file_location(f"t44ua9_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def formal_stat():
    out = {}
    for s in ("", "-wal", "-shm"):
        try:
            st = os.stat(FORMAL + s)
            out[s] = (st.st_dev, st.st_ino, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        except FileNotFoundError:
            out[s] = None
    return out


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None


def tree_state(d):
    return sorted((str(p.relative_to(d)), sha(p)) for p in Path(d).rglob("*") if p.is_file())


def repo_guarded_state():
    """Files the old scripts used to write inside the repository (must never change)."""
    out = {}
    for rel in ("real_holdings", "reports/paper_engine_validation.json", "reports/paper_engine_validation_summary.json"):
        p = ROOT / rel
        if p.is_dir():
            out[rel] = tree_state(p)
        else:
            out[rel] = sha(p)
    return out


def ro_rows(db, sql):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute(sql).fetchall()
    finally:
        c.close()


@pytest.fixture(autouse=True)
def _no_official_or_repo_change():
    f0, r0 = formal_stat(), repo_guarded_state()
    yield
    assert formal_stat() == f0
    assert repo_guarded_state() == r0


@pytest.fixture
def standin(monkeypatch, tmp_path):
    """Synthetic official stand-in (tmp) so identity refusal is exercised without touching the real formal DB."""
    off = tmp_path / "synthetic_formal/db/desk.sqlite"
    off.parent.mkdir(parents=True)
    c = sqlite3.connect(off); c.execute("CREATE TABLE marker(x)"); c.execute("INSERT INTO marker VALUES (1)"); c.commit(); c.close()
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    return off


def run(mod, argv, monkeypatch=None):
    if mod.__name__.endswith("validate_paper_engine") and monkeypatch is not None:
        class P:  # the nested unit-test run is replaced (it is not what these tests check)
            returncode, stdout, stderr = 0, "fake nested pytest: skipped in t44ua9 tests", ""
        monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: P())
    return mod.main(argv)


# ------------------------------------------------------------------ static checks
@pytest.mark.parametrize("name", SCRIPTS)
def test_S1_no_seed_real_holdings_no_snapshot_no_default_db(name):
    raw = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
    tree = ast.parse(raw)
    for n in ast.walk(tree):                     # comments / docstrings are prose, not code: check code only
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n) is not None:
            n.body = n.body[1:] or [ast.Pass()]
    src = ast.unparse(tree)
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert "seed_real_holdings" not in names and "seed_real_holdings" not in src
    assert "snapshot.json" not in src and "INSERT INTO real_holdings" not in src.upper().replace("  ", " ")
    assert "research.sqlite" not in src and "paper_sim.sqlite" not in src           # CA-2 not implemented
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            fn = getattr(n.func, "id", getattr(n.func, "attr", ""))
            if fn in ("get_conn", "init_db"):
                assert n.args or n.keywords, f"{fn}() without an explicit path (default DB) at line {n.lineno}"
            if fn == "PaperEngine":
                assert any(k.arg == "db_path" for k in n.keywords), f"PaperEngine without db_path at line {n.lineno}"
    assert "DB_PATH" not in src and "PATHS[\"reports\"]" not in src and "PATHS['reports']" not in src


# ------------------------------------------------------------------ refusals (fail closed, nothing written)
@pytest.mark.parametrize("name", SCRIPTS)
def test_R1_missing_sim_db_exits_with_clear_error(name, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mod = load(name)
    before = tree_state(tmp_path)
    with pytest.raises(SystemExit) as e:
        run(mod, [], monkeypatch)
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "--sim-db" in err and "no default" in err.lower()
    assert tree_state(tmp_path) == before


@pytest.mark.parametrize("name", SCRIPTS)
@pytest.mark.parametrize("case", ["formal_path", "formal_dir_new_name", "repo_default_db_dir", "empty"])
def test_R2_formal_or_default_locations_refused_before_open(name, case, tmp_path, capsys, monkeypatch):
    mod = load(name)
    target = {"formal_path": FORMAL, "formal_dir_new_name": FORMAL_DIR + "/t44ua9_should_never_exist.sqlite",
              "repo_default_db_dir": str(ROOT / "db" / "t44ua9_should_never_exist.sqlite"), "empty": ""}[case]
    default_dir = ROOT / "db"
    d0 = tree_state(default_dir) if default_dir.is_dir() else None
    with pytest.raises(SystemExit) as e:
        run(mod, ["--sim-db", target], monkeypatch)
    assert e.value.code == 2 and "refus" in capsys.readouterr().err.lower()
    if case != "formal_path":
        assert not os.path.lexists(target) if target else True
    assert (tree_state(default_dir) if default_dir.is_dir() else None) == d0


@pytest.mark.parametrize("name", SCRIPTS)
@pytest.mark.parametrize("case", ["standin_path", "hardlink_alias", "new_name_next_to_official_wal_link", "existing_sim_db",
                                  "parent_missing"])
def test_R3_identity_existing_and_sidecar_refusals(name, case, standin, tmp_path, capsys, monkeypatch):
    mod = load(name)
    work = tmp_path / "work"; work.mkdir()
    target = work / "sim.sqlite"
    if case == "standin_path":
        target = standin
    elif case == "hardlink_alias":
        os.link(standin, target)
    elif case == "new_name_next_to_official_wal_link":
        h = sqlite3.connect(standin); h.execute("PRAGMA journal_mode=WAL"); h.execute("PRAGMA wal_autocheckpoint=0")
        h.execute("INSERT INTO marker VALUES (2)"); h.commit()
        os.link(str(standin) + "-wal", str(target) + "-wal")
    elif case == "existing_sim_db":
        c = sqlite3.connect(target); c.execute("CREATE TABLE keep(x)"); c.commit(); c.close()
    elif case == "parent_missing":
        target = work / "nope" / "sim.sqlite"
    s0 = {p: sha(p) for p in (standin, str(standin) + "-wal", target)}
    w0 = tree_state(work)
    try:
        with pytest.raises(SystemExit) as e:
            run(mod, ["--sim-db", str(target)], monkeypatch)
        assert e.value.code == 2 and "refus" in capsys.readouterr().err.lower()
        assert {p: sha(p) for p in s0} == s0 and tree_state(work) == w0
    finally:
        if case == "new_name_next_to_official_wal_link":
            h.close()


# ------------------------------------------------------------------ success on a new temporary simulated DB
def _assert_clean_sim_db(db):
    assert db.exists() and not os.path.exists(str(db) + "-wal") and not os.path.exists(str(db) + "-shm")
    assert ro_rows(db, "SELECT COUNT(*) FROM real_holdings") == [(0,)]                # no holdings written (real or fake)
    left = [p.name for p in db.parent.iterdir() if ".tmp-" in p.name]
    assert left == []
    assert all(p.name == db.name or p.name.startswith(db.name + ".") for p in db.parent.iterdir())


def test_G1_init_desk_creates_flat_10k_accounts_only(tmp_path, monkeypatch):
    mod = load("init_desk")
    db = tmp_path / "sim" / "desk_sim.sqlite"; db.parent.mkdir()
    assert run(mod, ["--sim-db", str(db)], monkeypatch) == 0
    _assert_clean_sim_db(db)
    rows = ro_rows(db, "SELECT market, cash FROM paper_accounts ORDER BY market")
    assert [(m, float(c)) for m, c in rows] == [("crypto", 10000.0), ("us", 10000.0)]
    assert ro_rows(db, "SELECT COUNT(*) FROM paper_orders") == [(0,)]
    assert sorted(p.name for p in db.parent.iterdir() if not p.name.startswith("desk_sim.sqlite.ledger.jsonl")) == ["desk_sim.sqlite"]


def test_G2_paper_smoke_runs_on_sim_db(tmp_path, monkeypatch, capsys):
    mod = load("paper_smoke")
    db = tmp_path / "sim" / "smoke.sqlite"; db.parent.mkdir()
    assert run(mod, ["--sim-db", str(db)], monkeypatch) == 0
    _assert_clean_sim_db(db)
    out = capsys.readouterr().out
    assert "order_status" in out and "short_reject" in out
    assert ro_rows(db, "SELECT COUNT(*) FROM paper_orders WHERE market='us'")[0][0] >= 1


def test_G3_validate_paper_engine_runs_on_sim_db_reports_next_to_it(tmp_path, monkeypatch):
    mod = load("validate_paper_engine")
    db = tmp_path / "sim" / "val.sqlite"; db.parent.mkdir()
    assert run(mod, ["--sim-db", str(db)], monkeypatch) == 0
    _assert_clean_sim_db(db)
    names = sorted(p.name for p in db.parent.iterdir() if not p.name.startswith("val.sqlite.ledger.jsonl"))
    assert names == ["val.sqlite", "val.sqlite.paper_engine_validation.json", "val.sqlite.paper_engine_validation_summary.json"]
    # every other file is the engine's own journal companion of the simulated DB (moved with it), nothing else
    assert all(p.name.startswith(("val.sqlite", )) for p in db.parent.iterdir())
    rows = ro_rows(db, "SELECT market, cash FROM paper_accounts ORDER BY market")
    assert [(m, float(c)) for m, c in rows] == [("crypto", 10000.0), ("us", 10000.0)]      # reset to flat 10k
    assert ro_rows(db, "SELECT COUNT(*) FROM paper_orders") == [(0,)]


# ------------------------------------------------------------------ exceptions leave no partial write
@pytest.mark.parametrize("name,attr", [("init_desk", "seed_paper_accounts"), ("paper_smoke", "PaperEngine"),
                                       ("validate_paper_engine", "submit_with_fill_mode")])
def test_E1_exception_leaves_nothing(name, attr, tmp_path, monkeypatch):
    mod = load(name)
    db = tmp_path / "sim" / "x.sqlite"; db.parent.mkdir()

    def boom(*a, **k):
        raise RuntimeError("injected failure")
    monkeypatch.setattr(mod, attr, boom)
    with pytest.raises(RuntimeError, match="injected failure"):
        run(mod, ["--sim-db", str(db)], monkeypatch)
    assert list(db.parent.iterdir()) == []                                          # no DB, no -wal/-shm, no tmp, no report


@pytest.mark.parametrize("name", SCRIPTS)
def test_E2_second_run_on_same_path_refused_and_db_unchanged(name, tmp_path, monkeypatch, capsys):
    mod = load(name)
    db = tmp_path / "sim" / "once.sqlite"; db.parent.mkdir()
    assert run(mod, ["--sim-db", str(db)], monkeypatch) == 0
    s0 = tree_state(db.parent)
    with pytest.raises(SystemExit) as e:
        run(mod, ["--sim-db", str(db)], monkeypatch)
    assert e.value.code == 2 and "refus" in capsys.readouterr().err.lower()
    assert tree_state(db.parent) == s0


def test_E3_startup_identity_latch_fails_closed(tmp_path, monkeypatch, capsys):
    """If the official identity is uncertain, even a brand-new tmp path is refused (no default, no downgrade)."""
    mod = load("init_desk")
    monkeypatch.setattr(mod, "is_official_desk_db", lambda p: True)
    db = tmp_path / "sim" / "u.sqlite"; db.parent.mkdir()
    with pytest.raises(SystemExit) as e:
        run(mod, ["--sim-db", str(db)], monkeypatch)
    assert e.value.code == 2 and list(db.parent.iterdir()) == []
