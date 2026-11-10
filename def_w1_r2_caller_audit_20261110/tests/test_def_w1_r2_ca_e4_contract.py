"""t44ua6 §6：E4 测试契约（新语义：只有正式文件**和**正式目录都不存在时才是“未安装”）。

既有覆盖（保留、未放宽）：W1 test_E4（R2 中增加 rmdir，已披露）、R2 A4（缺失+目录存在→is_official True）、
R2 N6（文件缺失且目录 stat 失败→拒绝，os.stat 包装）。此处增加三项独立负向/正向测试，失败由内核在合成替身上产生。
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import paper.account_isolation as AI  # noqa: E402

WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|BEGIN)\b", re.I)


@pytest.fixture
def official(monkeypatch, tmp_path):
    off = tmp_path / "synthetic_formal/quant-desk/db/desk.sqlite"
    off.parent.mkdir(parents=True)
    c = sqlite3.connect(off); c.execute("CREATE TABLE marker(v)"); c.commit(); c.close()
    monkeypatch.setattr(AI, "OFFICIAL_DESK_DB", off)
    return off


def independent(tmp_path):
    p = tmp_path / "indep/work.sqlite"; p.parent.mkdir()
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
              "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, "
              "status TEXT DEFAULT 'active', updated_at_utc TEXT NOT NULL, notes TEXT)")
    c.execute("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc) "
              "VALUES ('us','USD',1,1,1,1,'2026-11-10T00:00:00+00:00')")
    c.commit(); c.close()
    return p


def attempt(p):
    c = sqlite3.connect(p); c.row_factory = sqlite3.Row
    stmts = []; c.set_trace_callback(stmts.append); tc0 = c.total_changes
    try:
        AI.migrate_account_isolation(c); out = "ok"
    except Exception as e:  # noqa: BLE001
        out = type(e).__name__
    c.set_trace_callback(None); d = c.total_changes - tc0; c.close()
    return out, stmts, d


def test_CA_E4N1_official_file_missing_directory_present_refused(official, tmp_path):
    os.remove(official)
    assert official.parent.is_dir()
    p = independent(tmp_path)
    out, stmts, d = attempt(p)
    assert out == "OfficialDatabaseForbidden" and not [s for s in stmts if WRITE.search(s)] and d == 0
    assert AI.is_official_desk_db(p) is True


def test_CA_E4N2_official_directory_unverifiable_refused(official, tmp_path):
    """真实 EACCES：正式目录的父目录 chmod 000 → 文件与目录都无法 stat（不是 ENOENT）→ 必须拒绝。"""
    p = independent(tmp_path)
    gp = official.parent.parent
    os.chmod(gp, 0)
    try:
        out, stmts, d = attempt(p)
        is_off = AI.is_official_desk_db(p)
    finally:
        os.chmod(gp, 0o755)
    assert out == "OfficialDatabaseForbidden" and not [s for s in stmts if WRITE.search(s)] and d == 0
    assert is_off is True


def test_CA_E4N3_official_file_and_directory_absent_independent_db_migrates(official, tmp_path):
    os.remove(official); os.rmdir(official.parent)
    assert not official.parent.exists()
    p = independent(tmp_path)
    out, stmts, d = attempt(p)
    assert out == "ok" and d > 0
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    assert "account_id" in [r[1] for r in c.execute("PRAGMA table_info(paper_accounts)")]
    c.close()
    assert AI.is_official_desk_db(p) is False
