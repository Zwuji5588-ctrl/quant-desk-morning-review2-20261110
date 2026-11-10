"""Phase 5 产物不变量：49 行不删不挑、DSR 门槛 0.95 不变、无“通过”、分级可由规则重算、证据表来自原报告。"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import phase5_strategy_review as P  # noqa: E402

D = ROOT / "reports" / "phase5" / "data"


def _ev():
    return json.loads((D / "C2_evidence_table.json").read_text())


def test_dsr_gate_unchanged():
    assert P.DSR_GATE == 0.95 and _ev()["dsr_gate"] == 0.95


def test_all_49_rows_present_and_match_source():
    ev = _ev()
    src = json.loads((ROOT / "reports" / "phase2" / "credibility_report.json").read_text())
    assert hashlib.sha256((ROOT / "reports" / "phase2" / "credibility_report.json").read_bytes()).hexdigest() == ev["source_sha256"]
    a = {(r["market"], r["variant"], r["symbol"]) for r in ev["rows"]}
    b = {(r["market"], r["id"], r["symbol"]) for r in src["results"]}
    assert len(ev["rows"]) == 49 and a == b
    s = {(r["market"], r["id"], r["symbol"]): r for r in src["results"]}
    for r in ev["rows"]:
        o = s[(r["market"], r["variant"], r["symbol"])]
        assert abs(r["dsr"] - o["dsr"]["dsr"]) < 1e-12
        assert abs(r["oos_total_return"] - o["oos_total_return"]) < 1e-12
        assert r["lags_buy_hold"] == (o["oos_total_return"] < o["bh_oos"])


def test_no_pass_and_grades_recomputable():
    for r in _ev()["rows"]:
        assert r["grade"] != "通过"
        g, why = P.grade(r)
        assert (g, why) == (r["grade"], r["grade_reasons"])
        if r["dsr"] < 0.95:
            assert r["grade"] in ("可继续观察", "研究中", "证据不足", "未通过")


def test_grade_rule_counterexamples():
    base = {"verdict_phase2": "待验证", "oos_total_return": 0.1, "combined_cost_ret": 0.05, "round_trips": 20, "top1_pnl_share": 0.2,
            "delay_2bar_ret": 0.01, "gap_adverse_ret": 0.0, "dsr": 0.99}
    assert P.grade(base)[0] == "可继续观察"  # 即使 DSR≥0.95，也不会自动“通过”（无前瞻证据）
    assert P.grade({**base, "combined_cost_ret": 0.0})[0] == "未通过"
    assert P.grade({**base, "verdict_phase2": "淘汰"})[0] == "未通过"
    assert P.grade({**base, "round_trips": 7})[0] == "证据不足"
    assert P.grade({**base, "delay_2bar_ret": 0.0})[0] == "研究中"


def test_reproduction_summary_recorded():
    c3 = json.loads((D / "C3_reproduction.json").read_text())
    assert len(c3["rows"]) == 49
    assert c3["summary"]["repro_dsr_ge_0.95"] == sum((r["repro_dsr"] or 0) >= 0.95 for r in c3["rows"])


def test_risk_report_has_no_post_hoc_subset():
    c4 = json.loads((D / "C4_risk.json").read_text())
    for m in c4["markets"].values():
        assert not any("grade" in k for k in m), "组合分析不得按事后分级挑子组合"
