"""t44ua6 §2：启动身份核验失败不得被吞掉（失败测试先行）。

每个场景在全新子进程中运行 tests/ca_startup_harness.py：通过真实模块初始化路径（meta-path finder 提供真实源码，
仅把 OFFICIAL_DESK_DB 字面量指向 tmp 合成替身）导入 paper.account_isolation；失败由内核在合成替身上产生
（chmod 000→EACCES、自环符号链接→ELOOP、父路径为普通文件→ENOTDIR、替身为目录、文件缺失而目录存在），
仅 EIO 由限定于替身路径的 os.stat 包装模拟。不直接设置任何失败标志。绝不触及真实正式库。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests/ca_startup_harness.py"
REFUSE_LABELS = ("attack_alias_of_original_after_recovery", "after_recovery_independent", "after_repin",
                 "after_env", "after_reload", "after_fresh_reimport")
WRITE_PREFIXES = ("INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "REPLACE", "BEGIN")


def run(scenario, tmp_path):
    work = tmp_path / scenario
    work.mkdir()
    out = tmp_path / f"{scenario}.json"
    r = subprocess.run([sys.executable, str(HARNESS), str(ROOT), scenario, str(work), str(out)],
                       capture_output=True, text=True, timeout=120, env=dict(os.environ))
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(out.read_text())


def assert_refused_before_any_sql(d, label):
    a = d[label]
    assert a["outcome"].startswith("OfficialDatabaseForbidden"), (label, a)
    assert a["n_sql"] == 0, (label, a["sql"])          # latched refusal precedes even PRAGMA database_list
    assert a["total_changes"] == 0 and a["unchanged"] and not a["migrated"], (label, a)


@pytest.mark.parametrize("scenario,kind,suffix", [
    ("eacces", "permission_denied", ""),
    ("eio", "io_error", ""),
    ("eloop", "identity_uncertain", ""),
    ("enotdir", "identity_uncertain", ""),
    ("not_regular", "identity_uncertain", ""),
    ("missing_dir_present", "official_missing_directory_present", ""),
    ("sidecar_eloop", "identity_uncertain", "-wal"),
])
def test_CA_S1_startup_identity_failure_latches_and_every_later_migration_fails_closed(scenario, kind, suffix, tmp_path):
    d = run(scenario, tmp_path)
    assert d["official_healthy_after_recovery"] is True
    kinds = [(f[0], f[1]) for f in d["startup_failures"]]
    assert (kind, suffix) in kinds, d["startup_failures"]
    for label in REFUSE_LABELS:                       # recovery, re-pin, env vars, reload, fresh re-import: all refused
        assert_refused_before_any_sql(d, label)
    assert d["is_official_independent"] is True       # fail closed: identity is uncertain for the whole process


def test_CA_S2_startup_failure_attack_alias_of_original_inode_refused(tmp_path):
    """修复前：启动 stat 失败被吞掉 → 恢复后旧 inode 的别名（nlink=1）被迁移（写入原正式 inode）。"""
    d = run("eacces", tmp_path)
    assert d["alias_nlink"] == 1 and d["alias_is_original_inode"] is True
    assert_refused_before_any_sql(d, "attack_alias_of_original_after_recovery")


def test_CA_S3_normal_start_records_identity_and_does_not_latch(tmp_path):
    d = run("normal", tmp_path)
    assert d["startup_failures"] == []
    a = d["attack_alias_of_original_after_recovery"]   # pinned at import -> alias of the original inode refused
    assert a["outcome"].startswith("OfficialDatabaseForbidden") and a["total_changes"] == 0 and a["unchanged"]
    for label in REFUSE_LABELS[1:]:
        assert d[label]["outcome"] == "MIGRATED" and d[label]["migrated"], (label, d[label])
    assert d["is_official_independent"] is False


def test_CA_S4_not_installed_file_and_directory_absent_keeps_semantics(tmp_path):
    d = run("not_installed", tmp_path)
    assert d["startup_failures"] == []
    for label in REFUSE_LABELS[1:]:
        assert d[label]["outcome"] == "MIGRATED" and d[label]["migrated"], (label, d[label])


def test_CA_S5_latch_api_is_add_only():
    import inspect
    sys.path.insert(0, str(ROOT / "src"))
    import paper.account_isolation as AI
    assert callable(getattr(AI, "startup_identity_failures", None))
    assert isinstance(AI.startup_identity_failures(), tuple)
    src = inspect.getsource(AI)
    for forbidden in ("os.environ", "getenv", "sys.argv"):
        assert forbidden not in src
    latch_cls = type(AI._STARTUP_LATCH)
    public = {n for n in dir(latch_cls) if not n.startswith("_")}
    assert public == {"record", "events"}, public      # no clear / reset / remove
    with pytest.raises(AttributeError):
        AI._STARTUP_LATCH._events = ()                  # instance attribute assignment is refused
    assert list(inspect.signature(AI.pin_official_identity).parameters) == []
