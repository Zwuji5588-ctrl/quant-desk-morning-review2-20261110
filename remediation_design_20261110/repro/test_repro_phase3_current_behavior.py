"""整改设计 20261110 —— 第三阶段缺陷复现（只记录当前行为，非生产代码）。
运行方式：只在 `git archive <rev>` 生成的临时副本中运行（见 run_repro.sh），绝不在正式 /workspace/quant-desk 中运行。
每个 test_cur_* 断言的是“当前（有缺陷）的行为”：如果将来某项修复落地，对应测试会失败，提示更新设计文档。
本文件不在 tests/ 下，不属于正式测试套件，不会被 `pytest tests` 收集。"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
assert ROOT != Path("/workspace/quant-desk"), "复现脚本禁止在正式工作区运行"
sys.path.insert(0, str(ROOT / "src"))
PY = sys.executable
from paper import failstop as FS  # noqa: E402
try:
    from paper import brief_facts as BF  # noqa: E402
except ImportError:  # 正式 7c3e4b7 没有 brief_facts.py：只跑 H 系列的入口部分
    BF = None


def _reg(root: Path, recs: list[dict]) -> Path:
    (root / "reports").mkdir(parents=True, exist_ok=True)
    reg = root / "reports" / "brief_registry.jsonl"
    for r in recs:
        FS.chain_append(reg, r)
    return reg


def _brief(root: Path, name: str, text: str) -> dict:
    p = root / "reports" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": f"reports/{name}", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def _lookup(root: Path, *args: str):
    return subprocess.run([PY, str(ROOT / "scripts/brief_lookup.py"), "--root", str(root), *args], capture_output=True, text=True)


# ------------------------------------------------------------------ DEF-B1
@pytest.mark.parametrize("status", ["INCONSISTENT", "NOT_VERIFIED"])
def test_cur_b1_lookup_passes_non_consistent(tmp_path, status):
    rec = {**_brief(tmp_path, "brief_2026-11-10.md", "x\n"), "run_id": "R1", "data_date": "2026-11-09", "version": 1,
           "consistency": {"status": status, "problems": ["p"]}}
    _reg(tmp_path, [rec])
    p = _lookup(tmp_path, "--run-id", "R1")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "通过"          # 当前：通过 / 0
    q = _lookup(tmp_path, "--run-id", "R1", "--path-only")
    assert q.returncode == 0 and q.stdout.strip().endswith("brief_2026-11-10.md")  # 当前：--path-only 直接给路径


def test_cur_b1_legacy_record_without_consistency_passes(tmp_path):
    """正式 registry 的 2 条记录（7c3e4b7 旧 save_brief 写入）都没有 consistency 字段——兼容性关键点。"""
    _reg(tmp_path, [{**_brief(tmp_path, "brief_2026-11-06.md", "y\n"), "run_id": "R0", "data_date": "2026-11-05", "version": 1}])
    p = _lookup(tmp_path, "--data-date", "2026-11-05")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "通过"


def test_cur_b1_registry_chain_not_verified_by_lookup(tmp_path):
    """registry 是哈希链，但 brief_lookup 不校验链：把 INCONSISTENT 手改成 CONSISTENT（不重算 hash）仍然“通过”。"""
    rec = {**_brief(tmp_path, "brief_2026-11-10.md", "x\n"), "run_id": "R1", "data_date": "2026-11-09", "version": 1,
           "consistency": {"status": "INCONSISTENT"}}
    reg = _reg(tmp_path, [rec])
    reg.write_text(reg.read_text().replace('"INCONSISTENT"', '"CONSISTENT"'))
    assert FS.chain_verify(reg)["ok"] is False
    p = _lookup(tmp_path, "--run-id", "R1")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "通过"


def test_cur_b1_corrupt_registry_crashes(tmp_path):
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "brief_registry.jsonl").write_text("{not json\n")
    p = _lookup(tmp_path, "--run-id", "R1")
    assert p.returncode == 1 and "Traceback" in p.stderr and p.stdout == ""      # 非结构化失败（崩溃），没有 JSON 状态


def test_cur_b1_missing_registry_exit1(tmp_path):
    p = _lookup(tmp_path, "--run-id", "R1")
    assert p.returncode == 1 and "尚未验证" in p.stdout


def test_cur_b1_latest_record_wins_even_if_older_was_consistent(tmp_path):
    a = {**_brief(tmp_path, "brief_2026-11-10.md", "a\n"), "run_id": "R1", "data_date": "2026-11-09", "version": 1,
         "consistency": {"status": "CONSISTENT"}}
    b = {**_brief(tmp_path, "brief_2026-11-10_v2.md", "b\n"), "run_id": "R1", "data_date": "2026-11-09", "version": 2,
         "consistency": {"status": "INCONSISTENT"}}
    _reg(tmp_path, [a, b])
    j = json.loads(_lookup(tmp_path, "--run-id", "R1").stdout)
    assert j["path"].endswith("_v2.md") and j["status"] == "通过" and len(j["all_versions"]) == 2


# ------------------------------------------------------------------ DEF-B2 / DEF-A2
def _save(root: Path, *args: str, text="# brief\nSPY 收盘 = 999\n"):
    return subprocess.run([PY, str(ROOT / "scripts/save_brief.py"), "--root", str(root), *args], input=text.encode(),
                          capture_output=True)


@pytest.fixture()
def data_root(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "watchlist.yaml").write_bytes((ROOT / "config" / "watchlist.yaml").read_bytes())
    (tmp_path / "reports").mkdir()
    return tmp_path


def test_cur_b2_save_brief_exit0_on_not_verified_and_retry_makes_v2(data_root):
    p1 = _save(data_root, "--run-id", "scheduled-unknown", "--data-date", "2026-11-09")
    r1 = json.loads(p1.stdout)
    assert p1.returncode == 0 and r1["consistency"]["status"] != "CONSISTENT"     # 当前：非 CONSISTENT 也退出 0
    p2 = _save(data_root, "--run-id", "scheduled-unknown", "--data-date", "2026-11-09")
    r2 = json.loads(p2.stdout)
    assert p2.returncode == 0 and r2["version"] == 2 and r2["path"].endswith("_v2.md")   # 重试 → _v2（不覆盖，但产生重复版本）


def test_cur_b2_morning_brief_main_has_no_exit_status():
    src = (ROOT / "src/jobs/morning_brief.py").read_text()
    t = ast.parse(src)
    main = next(n for n in t.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    assert isinstance(main.returns, ast.Constant) and main.returns.value is None       # def main() -> None
    assert "sys.exit(main())" not in src                                                # __main__ 只调用 main()


@pytest.mark.parametrize("rid,dd", [("../../../../tmp/evil", "2026-11-09"), ("totally-made-up", "yesterday"),
                                    ("scheduled-20261109T224241Z-c72ed7", "not-a-date")])
def test_cur_a2_any_run_id_and_free_text_date_accepted(data_root, rid, dd):
    p = _save(data_root, "--run-id", rid, "--data-date", dd)
    r = json.loads(p.stdout)
    assert p.returncode == 0 and r["run_id"] == rid and r["data_date"] == dd
    assert r["consistency"]["status"] != "CONSISTENT"   # 缓解：未知运行不会得到 CONSISTENT，但记录仍被写入、退出 0


# ------------------------------------------------------------------ DEF-B3
def test_cur_b3_morning_brief_overwrites_daily_file():
    src = (ROOT / "src/jobs/morning_brief.py").read_text()
    assert 'path = PATHS["reports"] / f"brief_{day}.md"' in src and "path.write_text(text" in src
    assert "brief_registry" not in src and "O_EXCL" not in src


def test_cur_b3_write_text_semantics_truncate(tmp_path):
    p = tmp_path / "brief_2026-11-10.md"; p.write_text("routine agent saved this\n")
    p.write_text("morning_brief job wrote this\n")       # 与 morning_brief.py 相同的调用
    assert p.read_text() == "morning_brief job wrote this\n"


# ------------------------------------------------------------------ DEF-H1 / H2 / H3
def _hold(p: Path, state: str):
    return FS.chain_append(p, {"type": "hold", "state": state, "by": "TEST FIXTURE (synthetic, not an approval)"})


def _gated_module():
    spec = importlib.util.spec_from_file_location("rbg_copy", ROOT / "scripts/run_builder_gated.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_cur_h1_tail_truncation_restores_old_state(tmp_path):
    p = tmp_path / "hold_registry.jsonl"
    _hold(p, "HOLD"); _hold(p, "RELEASED"); _hold(p, "HOLD")
    assert BF is None or BF.hold_state_checked(p) == ("HOLD", None)
    p.write_text("".join(p.read_text().splitlines(keepends=True)[:-1]))       # 删掉最后一条
    assert FS.chain_verify(p)["ok"] is True
    assert BF is None or BF.hold_state_checked(p) == ("RELEASED", None)          # 截断后链依然合法、状态回退为 RELEASED
    m = _gated_module(); m.HOLD_REGISTRY = p
    assert m.hold_state() == "RELEASED"


def test_cur_h2_full_regeneration_accepted(tmp_path):
    p = tmp_path / "hold_registry.jsonl"
    _hold(p, "HOLD")
    p.unlink(); _hold(p, "RELEASED")                                              # 整份重新生成（无密钥、无锚点）
    assert FS.chain_verify(p) == {"ok": True, "records": 1, "tip_hash": json.loads(p.read_text())["hash"]}
    assert BF is None or BF.hold_state_checked(p) == ("RELEASED", None)
    m = _gated_module(); m.HOLD_REGISTRY = p
    assert m.hold_state() == "RELEASED"


def test_cur_h3_gated_entry_does_not_verify_chain(tmp_path):
    """新发现（设计阶段）：Builder 唯一入口 run_builder_gated.hold_state() 只读最后一条 type=hold 记录，不校验哈希链。
    在合法 HOLD 链后追加一行未链接的 RELEASED，brief_facts 判为不可验证，而 Builder 入口判为 RELEASED。"""
    p = tmp_path / "hold_registry.jsonl"
    _hold(p, "HOLD")
    with p.open("a") as f:
        f.write(json.dumps({"type": "hold", "state": "RELEASED"}) + "\n")
    assert FS.chain_verify(p)["ok"] is False
    if BF is not None:
        st, why = BF.hold_state_checked(p)
        assert st is None and "verification failed" in why
    m = _gated_module(); m.HOLD_REGISTRY = p
    assert m.hold_state() == "RELEASED"


def test_cur_h_missing_or_corrupt_registry_is_hold_at_entry(tmp_path):
    m = _gated_module()
    m.HOLD_REGISTRY = tmp_path / "absent.jsonl"; assert m.hold_state() == "HOLD"
    (tmp_path / "bad.jsonl").write_text("{x\n"); m.HOLD_REGISTRY = tmp_path / "bad.jsonl"; assert m.hold_state() == "HOLD"


# ------------------------------------------------------------------ DEF-A3
def test_cur_a3_sim_clock_written_as_fetch_time(tmp_path, monkeypatch):
    """只设 QD_NOW_UTC、不设 QD_FIXTURE_DIR：_download 走真实下载分支（这里用 monkeypatch 代替网络），
    写入“正式”数据路径（此处是临时副本自己的 data/）的 meta.fetch_time_utc = 模拟时间。"""
    import pandas as pd
    from common.paths import PATHS
    assert str(PATHS["data_raw_us"]).startswith(str(ROOT)), "PATHS 必须指向临时副本"
    from paper import sched_data as SD
    sim = "2026-11-09T21:30:00+00:00"
    monkeypatch.setenv("QD_NOW_UTC", sim)
    monkeypatch.delenv("QD_FIXTURE_DIR", raising=False)
    idx = pd.to_datetime(["2026-11-05", "2026-11-06", "2026-11-09"]); idx.name = "Date"
    df = pd.DataFrame({"Open": [1.0, 1.0, 1.0], "High": [1.0] * 3, "Low": [1.0] * 3, "Close": [1.0] * 3, "Volume": [1] * 3}, index=idx)
    called = {}
    def fake_download(sym):
        called["fixture_dir"] = os.environ.get("QD_FIXTURE_DIR")
        return df, {"source": "yfinance", "delayed": True, "adjusted": True}
    monkeypatch.setattr(SD, "_download", fake_download)
    monkeypatch.setattr(SD, "_validate", lambda s, d, o: [])
    for k in ("data_raw_us", "data_processed_us", "data_metadata"):
        Path(PATHS[k]).mkdir(parents=True, exist_ok=True)
    out = SD.refetch(["SPY"])
    assert called["fixture_dir"] is None                                  # 非测试分支（真实下载分支）
    assert out["SPY"]["official_file_replaced"] is True
    assert out["SPY"]["fetch_time_utc"] == sim
    meta = json.loads((Path(PATHS["data_metadata"]) / "us_SPY_1d.json").read_text())
    assert meta["fetch_time_utc"] == sim and "sim" not in json.dumps(meta)  # 元数据里没有任何“模拟时间”标记


def test_cur_a3_run_gate_forces_test_run_type(monkeypatch):
    monkeypatch.setenv("QD_NOW_UTC", "2026-11-09T21:30:00+00:00")
    src = (ROOT / "src/paper/run_gate.py").read_text()
    assert 'self.run_type = "test"' in src          # 已有缓解：Builder 运行被强制标为 test（但采集元数据仍被写入）
