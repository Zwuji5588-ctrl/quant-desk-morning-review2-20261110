"""DEF-W1 R2：snapshot_official 只使用文件系统元数据（不读取内容）——全部针对 tmp 合成正式根。"""
from __future__ import annotations

import builtins
import inspect
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import common.path_isolation as PI  # noqa: E402
from w1r2_content_guard import DEFAULT_RELS, armed, build_synthetic_official_root  # noqa: E402

META_KEYS = {"exists", "size", "mtime_ns", "ctime_ns", "dev", "ino", "nlink", "mode"}


@pytest.fixture
def synth_root(tmp_path, monkeypatch):
    root = build_synthetic_official_root(tmp_path / "synthetic_official_root/quant-desk")
    monkeypatch.setattr(PI, "OFFICIAL_ROOT", root)
    assert PI.official_root() == root.resolve()
    return root


def test_R2_SNAP1_snapshot_uses_no_content_access_on_any_file(synth_root, monkeypatch):
    files = [synth_root / r for r in DEFAULT_RELS]

    def boom(*a, **k):
        raise AssertionError("content read attempted by snapshot_official")

    monkeypatch.setattr(Path, "read_bytes", boom)
    monkeypatch.setattr(Path, "read_text", boom)
    with armed(files) as g:
        snap = PI.snapshot_official()
    assert g.hits == [], g.hits
    assert set(snap) == set(DEFAULT_RELS)


def test_R2_SNAP2_snapshot_returns_metadata_only_fields(synth_root):
    snap = PI.snapshot_official()
    for rel, v in snap.items():
        assert set(v) == META_KEYS, (rel, v)
        assert "sha256" not in v
        assert v["exists"] is True
        st = os.stat(synth_root / rel)
        assert (v["dev"], v["ino"], v["size"], v["mtime_ns"], v["ctime_ns"]) == (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def test_R2_SNAP3_content_change_with_restored_mtime_still_detected(synth_root):
    p = synth_root / "reports/phase3k/hold_registry.jsonl"
    before = PI.snapshot_official()
    # 时间戳粒度：内核 ctime 取粗粒度时钟（约 1 个 tick，通常 ≤ 4 ms）。同一 tick 内“同尺寸改写 + 恢复 mtime”
    # 在元数据层面不可区分 —— 这是已记录的局限（见 R2 局限文档）；这里让写入发生在快照之后的下一个 tick。
    import time
    time.sleep(0.05)
    st = os.stat(p)
    data = p.read_text()
    p.write_text(data.replace("true", "TRUE"))          # same size
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))     # restore mtime
    after = PI.snapshot_official()
    assert after["reports/phase3k/hold_registry.jsonl"]["size"] == before["reports/phase3k/hold_registry.jsonl"]["size"]
    assert after["reports/phase3k/hold_registry.jsonl"]["mtime_ns"] == before["reports/phase3k/hold_registry.jsonl"]["mtime_ns"]
    assert PI.diff_snapshots(before, after) == ["reports/phase3k/hold_registry.jsonl"]   # ctime_ns differs


def test_R2_SNAP4_replacement_and_removal_detected(synth_root):
    before = PI.snapshot_official()
    p = synth_root / "reports/phase3e/runs_index.jsonl"
    tmp = p.with_suffix(".new"); tmp.write_text(p.read_text()); os.replace(tmp, p)
    os.unlink(synth_root / "reports/builder_paper_20261105.json")
    after = PI.snapshot_official()
    assert after["reports/builder_paper_20261105.json"] == {"exists": False}
    assert PI.diff_snapshots(before, after) == ["reports/builder_paper_20261105.json", "reports/phase3e/runs_index.jsonl"]


def test_R2_SNAP5_hardlink_to_armed_db_is_blocked_by_identity(synth_root, tmp_path):
    """守卫自检：按 inode 身份识别硬链接（不只按路径字符串）。"""
    db = synth_root / "db/desk.sqlite"
    alias = tmp_path / "elsewhere/alias.bin"; alias.parent.mkdir()
    os.link(db, alias)
    with armed([db]) as g:
        with pytest.raises(PermissionError):
            open(alias, "rb").close()
    assert len(g.hits) == 1


def test_R2_SNAP6_source_contains_no_content_access():
    """静态：函数体（AST，不含文档字符串文字）中不出现任何内容访问接口。"""
    import ast
    import textwrap
    tree = ast.parse(textwrap.dedent(inspect.getsource(PI.snapshot_official)))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
    forbidden = {"read_bytes", "read_text", "open", "hashlib", "sha256", "sqlite3", "connect", "mmap", "shutil",
                 "copy", "copyfile", "copy2", "readlines", "read"}
    assert not (names & forbidden), names & forbidden


def test_R2_SNAP7_caller_inventory_is_known_and_uses_only_diff_or_metadata():
    out = subprocess.run(["grep", "-rln", "--include=*.py", "snapshot_official", "src", "scripts", "tests"], cwd=ROOT,
                         capture_output=True, text=True).stdout.split()
    assert sorted(out) == sorted([
        "src/common/path_isolation.py",
        "scripts/wpj_iss0006_persist_tests.py",
        "tests/test_path_isolation.py",
        "tests/test_def_w1_r2_snapshot_metadata.py",
    ]), out
    for f in ("scripts/wpj_iss0006_persist_tests.py", "tests/test_path_isolation.py"):
        s = (ROOT / f).read_text()
        assert '["sha256"]' not in s and "['sha256']" not in s, f
