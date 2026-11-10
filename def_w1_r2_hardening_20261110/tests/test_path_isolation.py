"""WP-J2 path isolation unit + fault-injection tests (no official writes)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from common.path_isolation import (
    IsolationError,
    assert_safe_target,
    contains_traversal,
    is_official_sensitive,
    make_test_root,
    official_root,
    refuse_official_manifest,
    require_isolated_root,
    sanitize_copied_index,
    snapshot_official,
    diff_snapshots,
)


def test_make_test_root_not_official(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
    root = make_test_root()
    assert root.exists()
    assert not is_official_sensitive(root, test_root=root)
    assert "quant_desk_test_" in root.name


def test_refuse_official_db_and_ledger():
    tr = make_test_root()
    off = official_root()
    for rel in ("db/desk.sqlite", "reports/phase3k/hold_registry.jsonl",
                "reports/phase3/forward_ledger/forward_chain.jsonl",
                "reports/phase3e/runs_index.jsonl"):
        with pytest.raises(IsolationError):
            assert_safe_target(off / rel, test_root=tr)


def test_refuse_symlink_to_official(tmp_path):
    tr = tmp_path / "quant_desk_test_symlink"
    tr.mkdir()
    link = tr / "escape_db"
    link.symlink_to(official_root() / "db" / "desk.sqlite")
    with pytest.raises(IsolationError):
        assert_safe_target(link, test_root=tr)


def test_refuse_path_traversal_to_official(tmp_path):
    tr = tmp_path / "quant_desk_test_trav"
    tr.mkdir()
    raw = tr / ".." / ".." / ".." / "workspace" / "quant-desk" / "db" / "desk.sqlite"
    with pytest.raises(IsolationError):
        assert_safe_target(raw, test_root=tr)


def test_missing_test_root_refused():
    with pytest.raises(IsolationError):
        assert_safe_target("/tmp/whatever", test_root=None)


def test_missing_env_require_isolation(monkeypatch):
    monkeypatch.delenv("QD_TEST_ROOT", raising=False)
    monkeypatch.setenv("QD_REQUIRE_ISOLATION", "1")
    with pytest.raises(IsolationError):
        require_isolated_root("/tmp/not-used")


def test_allow_path_inside_test_root(tmp_path):
    tr = tmp_path / "quant_desk_test_ok"
    tr.mkdir()
    target = tr / "reports" / "phase3e" / "runs_index.jsonl"
    target.parent.mkdir(parents=True)
    target.write_text("")
    got = assert_safe_target(target, test_root=tr)
    assert got == target.resolve()


def test_sanitize_index_does_not_touch_official(tmp_path, monkeypatch):
    """DEF-W1 R2 重设计（原版本见 git 历史 / 归档 def-w1-hardlink-protection-20261110）：
    原版本对**真实**正式根调用 snapshot_official()，读取了真实 desk.sqlite 的字节。现在：
    OFFICIAL_ROOT 指向 tmp 中从零合成的正式根；sanitize 与两次 snapshot 都在内容访问守卫（按路径 + inode 身份）
    武装期间运行；守卫无命中即证明 sanitizer 与快照都没有读取合成正式库；内容哈希只在守卫外、只对合成库计算。"""
    import common.path_isolation as PI
    from w1r2_content_guard import DEFAULT_RELS, armed, build_synthetic_official_root, synthetic_content_sha, synthetic_logical_dump_sha

    root = build_synthetic_official_root(tmp_path / "synthetic_official_root/quant-desk")
    monkeypatch.setattr(PI, "OFFICIAL_ROOT", root)
    assert official_root() == root.resolve() and not str(official_root()).startswith("/workspace/")
    files = [root / rel for rel in DEFAULT_RELS]
    db = root / "db/desk.sqlite"
    sha_before, dump_before = synthetic_content_sha(db), synthetic_logical_dump_sha(db)
    copy = tmp_path / "qd"
    idx = copy / "reports/phase3e/runs_index.jsonl"
    idx.parent.mkdir(parents=True)
    idx.write_text('{"manifest":"/workspace/quant-desk/reports/phase3e/runs/x/run_manifest.json"}\n')
    with armed(files) as g:
        before = snapshot_official()
        info = sanitize_copied_index(copy)
        after = snapshot_official()
    assert g.hits == [], g.hits
    assert info["cleared"] is True
    assert idx.read_text() == ""
    assert diff_snapshots(before, after) == []
    assert before["db/desk.sqlite"]["exists"] is True
    assert synthetic_content_sha(db) == sha_before and synthetic_logical_dump_sha(db) == dump_before


def test_refuse_official_manifest_path(tmp_path):
    tr = tmp_path / "quant_desk_test_man"
    tr.mkdir()
    off_m = official_root() / "reports/phase3e/runs/scheduled-20261105T224111Z-ae5772/run_manifest.json"
    with pytest.raises(IsolationError):
        refuse_official_manifest(off_m, test_root=tr)


def test_contains_traversal():
    assert contains_traversal("../quant-desk/db/desk.sqlite")
    assert contains_traversal("/tmp/foo/../quant-desk/db")
    assert not contains_traversal("/tmp/quant_desk_test_abc/qd/db/desk.sqlite")
