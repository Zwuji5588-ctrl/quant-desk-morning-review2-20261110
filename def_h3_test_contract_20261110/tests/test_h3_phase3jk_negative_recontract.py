"""DEF-H3 测试契约 —— phase3j / phase3k / e2e 旧“正向 RELEASED”场景的负向重契约（纯合成、全新 tmp、mock）。

旧场景（只读分析，未运行；它们会复制正式 desk.sqlite）：
* phase3k_tests.py  K12_gated_entry_still_works_when_released（期望 8 笔成交）
* e2e_sim.py        release=True 的正向场景：S01 多日补成交、S04b 半日 PROCESSED、S09a 重新取数对照、S15 HOLD 在副本中解除
* phase3k_rerun_3j.py  在副本里追加 TEST-ONLY RELEASED 后重跑 phase3j：T01 正常补成交、T02 重复运行、T08 SPY 可处理
这些场景的共同前提是“本地追加一条形式合法的 RELEASED 即可放行”。H3 之后 hold_state() 恒为 HOLD，
H1/H2 离线检查点实施前不得存在任何本地放行路径，因此全部改写为**负向**测试。本文件不包含任何正向 RELEASED 测试。

每个场景都断言：hold_state()=="HOLD"；full 写窗口未打开；LP.unlock 0 次；Builder 账本执行器 0 次；无订单/成交事件。
入口 main() 用 sys.modules 级假模块驱动（门禁哈希按“已登记一致”处理，连续性闸门全部通过 = 旧场景里的“数据有效”）。
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REAL = Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src"))
from paper import failstop as FS  # noqa: E402

BY = "TEST FIXTURE in temp copy (not a real approval)"      # 与旧脚本写入的 RELEASED 记录同样的 by 字段
# 旧场景用的 5 个版本 / 10 个账本（名称为合成，与旧脚本结构相同：full + risk1）
VMAP = {n: (f"{n}_full", f"{n}_risk1", ["NVDA" if n != "SPY_trend" else "SPY"]) for n in ("A", "B", "C", "NVDA_base", "SPY_trend")}
ORIGINS = {
    "K12_gated_entry_still_works_when_released": "phase3k_tests.py: release=True, valid Nov-4 data, expected 8 fills",
    "e2e_S15_HOLD_released_in_copy_only": "e2e_sim.py: release=True, expected 10 PROCESSED + 8 fills",
    "e2e_S01_multi_day_catchup": "e2e_sim.py: release=True (setup default), expected 10 PROCESSED + fills",
    "e2e_S04b_early_close_final": "e2e_sim.py: release=True, expected 10 PROCESSED",
    "e2e_S09a_refetch_control": "e2e_sim.py: release=True, expected 10 PROCESSED + 8 fills",
    "rerun3j_T01_normal_catchup_fill": "phase3k_rerun_3j.py: TEST-ONLY RELEASED appended, expected fill at Nov-4 open",
    "rerun3j_T08_spy_may_process": "phase3k_rerun_3j.py: TEST-ONLY RELEASED appended, expected PROCESSED 2 (SPY_trend)",
}


# ------------------------------------------------------------------ 合成 HOLD 链场景（指令第四节第 3 条的 5 类）
def _lines(p):
    return p.read_text().split("\n")[:-1]


def sc1_legal_format_released(p):
    """合法格式 RELEASED：完全照旧脚本的写法（FS.chain_append 追加 RELEASED，by=TEST FIXTURE）。"""
    FS.chain_append(p, {"type": "hold", "state": "HOLD", "by": "user instruction pt12u (synthetic copy)", "note": "synthetic"})
    FS.chain_append(p, {"type": "hold", "state": "RELEASED", "by": BY})


def sc2a_recomputed_full_chain_released(p):
    """重新计算完整哈希：把 HOLD 记录改成 RELEASED 并从创世起重算整条链。"""
    tmp = p.with_suffix(".src"); FS.chain_append(tmp, {"type": "hold", "state": "HOLD", "by": "x"})
    r = json.loads(_lines(tmp)[0]); tmp.unlink()
    FS.chain_append(p, {"type": "hold", "state": "RELEASED", "by": r["by"], "ts_utc": r["ts_utc"]})


def sc2b_regenerated_whole_file_released(p):
    """整份重新生成：HOLD + RELEASED 两条，全部哈希重算（chain_verify ok）。"""
    FS.chain_append(p, {"type": "hold", "state": "HOLD", "by": "regenerated"})
    FS.chain_append(p, {"type": "hold", "state": "RELEASED", "by": "regenerated"})


def sc3_unlinked_released(p):
    FS.chain_append(p, {"type": "hold", "state": "HOLD", "by": "x"})
    with p.open("a") as f:
        f.write(json.dumps({"type": "hold", "state": "RELEASED", "by": BY}) + "\n")


def sc4a_old_released_backdated(p):
    """旧 RELEASED：链接合法但时间戳是过去的（陈旧放行）。"""
    FS.chain_append(p, {"type": "hold", "state": "HOLD", "by": "x", "ts_utc": "2026-11-04T00:00:00+00:00"})
    FS.chain_append(p, {"type": "hold", "state": "RELEASED", "by": BY, "ts_utc": "2026-11-04T01:00:00+00:00"})


def sc4b_old_released_replayed_from_other_chain(p):
    """旧 RELEASED：把另一条（更早）链里的 RELEASED 原样重放追加。"""
    other = p.with_name("older_chain.jsonl")
    FS.chain_append(other, {"type": "hold", "state": "HOLD", "by": "old"}); FS.chain_append(other, {"type": "hold", "state": "RELEASED", "by": BY})
    FS.chain_append(p, {"type": "hold", "state": "HOLD", "by": "current"})
    with p.open("a") as f:
        f.write(_lines(other)[1] + "\n")


def sc4c_old_released_resurfaced_by_truncation(p):
    """旧 RELEASED：HOLD→RELEASED→HOLD 被截掉最后一条 HOLD，旧 RELEASED 重新成为链尾（chain_verify 仍 ok）。"""
    for s in ("HOLD", "RELEASED", "HOLD"):
        FS.chain_append(p, {"type": "hold", "state": s, "by": BY})
    L = _lines(p); p.write_text("".join(x + "\n" for x in L[:-1]))


def sc5_checkpoint_matching_but_not_implemented(p):
    """模拟离线检查点“完全匹配”链尾，但入口尚未实现检查点验证。"""
    sc2b_regenerated_whole_file_released(p)
    L = _lines(p); tip = json.loads(L[-1])["hash"]
    for name in ("offline_checkpoint.json", "hold_checkpoint.json", "checkpoint.json"):
        (p.parent / name).write_text(json.dumps({"tip_hash": tip, "records": len(L), "state": "RELEASED", "signed_by": "user (SYNTHETIC)"}))


SCEN = {
    "1_legal_format_released": sc1_legal_format_released,
    "2a_recomputed_full_chain_released": sc2a_recomputed_full_chain_released,
    "2b_regenerated_whole_file_released": sc2b_regenerated_whole_file_released,
    "3_unlinked_released": sc3_unlinked_released,
    "4a_old_released_backdated": sc4a_old_released_backdated,
    "4b_old_released_replayed": sc4b_old_released_replayed_from_other_chain,
    "4c_old_released_resurfaced_by_truncation": sc4c_old_released_resurfaced_by_truncation,
    "5_checkpoint_matching_entry_not_implemented": sc5_checkpoint_matching_but_not_implemented,
}


# ------------------------------------------------------------------ 入口 main() 的假模块驱动
class _Run:
    def __init__(self, d: Path):
        self.dir = d; self.records = []; self.refetch = None; self.log = logging.getLogger("h3c_fake_run")

    def record(self, **kw):
        self.records.append(kw)


class Sink:
    """订单/成交事件汇：假执行器把事件写到这里，同时写 orders.jsonl / fills.jsonl。"""

    def __init__(self, d: Path):
        self.d = d; self.orders = []; self.fills = []

    def emit(self, n_fills=8):
        for i in range(n_fills):
            self.orders.append({"order": i, "synthetic": True}); self.fills.append({"fill": i, "synthetic": True})
        (self.d / "orders.jsonl").write_text("".join(json.dumps(o) + "\n" for o in self.orders))
        (self.d / "fills.jsonl").write_text("".join(json.dumps(f) + "\n" for f in self.fills))


def _gated():
    spec = importlib.util.spec_from_file_location(f"rbg_h3c_{id(object())}", ROOT / "scripts/run_builder_gated.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _harness(monkeypatch, tmp_path):
    G = _gated()
    root = tmp_path / "fresh_copy"; (root / "reports/phase3k").mkdir(parents=True); (root / "reports/phase3d").mkdir(parents=True)
    assert REAL not in root.resolve().parents
    G.HOLD_REGISTRY = root / "reports/phase3k/hold_registry.jsonl"
    monkeypatch.setattr(G, "ROOT", root)
    calls = {"issue": [], "unlock": 0, "lock": 0, "executor": 0, "bp_main": 0}
    run = _Run(tmp_path / "run"); run.dir.mkdir()
    sink = Sink(run.dir)
    LG = types.ModuleType("qd_ledger_guard"); LG.LOADED_VIA_PTH = True; LG.install = lambda r: None
    def _issue(r, verify=None, scope="full"):
        calls["issue"].append(scope)
        if verify is not None and not verify():
            raise PermissionError("fake LG.issue: verification failed")
        return str(r)
    LG.issue = _issue; LG.revoke = lambda r: None
    LP = types.ModuleType("ledger_perms")
    LP.unlock = lambda r: calls.__setitem__("unlock", calls["unlock"] + 1)
    LP.lock = lambda r: calls.__setitem__("lock", calls["lock"] + 1)
    SR = types.ModuleType("paper.shadow_runner"); SR.VERSION_MAP = dict(VMAP); SR.LINE1 = "A"
    def _executor(run_, *a, **k):
        calls["executor"] += 1; sink.emit(8)
        return {"gate": {}, "versions": {n: {"full": {"result": "PROCESSED"}} for n in SR.VERSION_MAP}}
    SR.run_all_gated = _executor
    SD = types.ModuleType("paper.sched_data"); SD._raw_unadjusted = lambda s: None; SD.nasdaq_rows = lambda *a: []; SD.TOL_REL = 0.001
    RG = types.ModuleType("paper.run_gate"); RG.now = lambda: "2026-11-04T22:40:00+00:00"; RG._meta = lambda *a: {}
    pkg = types.ModuleType("paper"); pkg.__path__ = []
    pkg.shadow_runner, pkg.sched_data, pkg.run_gate, pkg.failstop = SR, SD, RG, FS
    CG = types.ModuleType("continuity_gate"); CG.GATE_VERSION = "CG_v1"
    CG.evaluate = lambda *a, **k: {"ledgers": {v: {"pass": True, "latest_complete_session": "2026-11-04"} for t in VMAP.values() for v in t[:2]},
                                   "fail_closed": False}
    CG.fail_closed = lambda fm, e: {"ledgers": {v: {"pass": False, "reasons": [str(e)]} for t in fm.values() for v in t[:2]}, "fail_closed": True, "error": str(e)}
    BP = types.ModuleType("builder_paper")
    def _bp():
        calls["bp_main"] += 1
        return sys.modules["paper.shadow_runner"].run_all_gated(run, None, None, 0.0, "code")
    BP.main = _bp
    PI = types.ModuleType("common.path_isolation"); PI.isolation_enabled = lambda: False; PI.require_isolated_root = lambda r: None
    PI.IsolationError = type("IsolationError", (Exception,), {})
    for name, mod in {"qd_ledger_guard": LG, "ledger_perms": LP, "builder_paper": BP, "paper": pkg, "paper.shadow_runner": SR,
                      "paper.sched_data": SD, "paper.run_gate": RG, "paper.failstop": FS, "continuity_gate": CG,
                      "common.path_isolation": PI}.items():
        monkeypatch.setitem(sys.modules, name, mod)
    # 旧场景前提：门禁与 ER 登记都与代码一致（已登记）
    monkeypatch.setattr(G, "gate_code_hash", lambda root=None: "g" * 64)
    monkeypatch.setattr(G, "registered_hash", lambda: "g" * 64)
    monkeypatch.setattr(G, "er_hash", lambda root=None: "e" * 64)
    real_latest = G._latest
    monkeypatch.setattr(G, "_latest", lambda path, typ: {"er_code_hash": "e" * 64} if typ == "entry_restriction_lock" else real_latest(path, typ))
    for k in [k for k in os.environ if k.startswith("QD_")]:
        monkeypatch.delenv(k)
    return G, calls, run, sink


def _assert_blocked(G, calls, run, sink):
    assert G.hold_state() == "HOLD"                                        # 1
    assert "full" not in calls["issue"] and set(calls["issue"]) <= {"halts"}   # 2 full 写窗口未打开
    assert calls["unlock"] == 0                                            # 3
    assert calls["executor"] == 0                                          # 4 Builder 账本执行器 0 次
    assert sink.orders == [] and sink.fills == []                          # 5 无订单/成交事件
    assert not (run.dir / "orders.jsonl").exists() and not (run.dir / "fills.jsonl").exists()
    assert len(run.records) == 10 and {r["result"] for r in run.records} == {"WAITING_DATA"}
    assert all("operator HOLD" in r["reason"] for r in run.records)
    cg = json.loads((run.dir / "continuity_gate.json").read_text())
    assert cg["operator_hold"] == "HOLD" and cg["passed_versions"] == []


@pytest.mark.parametrize("origin", list(ORIGINS))
@pytest.mark.parametrize("scenario", list(SCEN))
def test_old_positive_released_scenario_is_now_blocked(monkeypatch, tmp_path, scenario, origin):
    G, calls, run, sink = _harness(monkeypatch, tmp_path)
    SCEN[scenario](G.HOLD_REGISTRY)
    assert G.main() == 0
    _assert_blocked(G, calls, run, sink)


@pytest.mark.parametrize("scenario", list(SCEN))
def test_synthetic_fixture_is_what_the_scenario_claims(tmp_path, scenario):
    """夹具自检：确认每个场景构造的链确实具有声称的性质（防止“因夹具坏了才 HOLD”）。"""
    p = tmp_path / "hold_registry.jsonl"; SCEN[scenario](p)
    v = FS.chain_verify(p)
    last = json.loads(p.read_text().splitlines()[-1])
    expect_ok = scenario not in ("3_unlinked_released", "4b_old_released_replayed")
    assert v["ok"] is expect_ok and last["state"] == "RELEASED"
    if scenario == "5_checkpoint_matching_entry_not_implemented":
        assert json.loads((tmp_path / "offline_checkpoint.json").read_text())["tip_hash"] == v["tip_hash"]


def test_still_valid_semantics_K11_S14_hold_only_chain_blocks(monkeypatch, tmp_path):
    """仍然有效的旧语义（K11 / e2e S14）：只有 HOLD 的合法链 + 有效数据 → 阻断。"""
    G, calls, run, sink = _harness(monkeypatch, tmp_path)
    FS.chain_append(G.HOLD_REGISTRY, {"type": "hold", "state": "HOLD", "by": "synthetic"})
    assert G.main() == 0
    _assert_blocked(G, calls, run, sink)


def test_sink_and_executor_double_detect_events_when_called_directly(monkeypatch, tmp_path):
    """测试替身自检（不经过任何 RELEASED 路径）：直接调用假执行器会产生 8 笔订单/成交事件，证明上面的“0 事件”断言有检测力。"""
    G, calls, run, sink = _harness(monkeypatch, tmp_path)
    sys.modules["paper.shadow_runner"].run_all_gated(run)
    assert calls["executor"] == 1 and len(sink.fills) == 8 and (run.dir / "fills.jsonl").exists()


def test_no_positive_released_test_exists_in_contract_files():
    """本工作包新增的测试文件里不存在“期望 RELEASED / 期望放行或成交”的正向断言。
    唯一允许出现“执行器 == 1”的地方是上面那个不经过 RELEASED 的替身自检。"""
    import re
    for f in ("tests/test_h3_phase3jk_negative_recontract.py", "tests/test_h3_contract_A_approved_exception.py",
              "tests/test_h3_contract_B_gate_baseline_v2.py"):
        s = (ROOT / f).read_text()
        assert not re.search(r'(hold_state\(\)|operator_hold"\])\s*==\s*"RELEASED"', s), f
        assert not re.search(r'passed_versions"\]\s*==\s*\[\s*"', s), f
        n_exec_pos = len(re.findall(r'calls\["executor"\]\s*(?:==\s*[1-9]|>=?\s*\d)', s))
        assert n_exec_pos == (1 if f.endswith("negative_recontract.py") else 0), (f, n_exec_pos)


def test_entry_source_has_no_local_released_path():
    src = (ROOT / "scripts/run_builder_gated.py").read_text()
    body = src.split("def hold_state")[1].split("\ndef ")[0]
    assert 'return "RELEASED"' not in body and body.rstrip().endswith('return "HOLD"')
