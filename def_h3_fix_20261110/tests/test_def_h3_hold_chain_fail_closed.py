"""DEF-H3（U-05 已批准）：Builder 唯一入口 run_builder_gated.hold_state() 必须整链校验 HOLD 记录并失败关闭。

本轮安全语义（指令第三节）：
* 任何情况下 hold_state() 只返回 "HOLD"：本工作包没有实现、也不得实现离线检查点，
  因此即使是完整重算、形式合法的 RELEASED 链也不能放行。
* hold_chain_status() 给出诊断结论（只用于日志和测试），绝不作为放行依据：
  VALID_HOLD / VALID_RELEASED_UNCONFIRMED / INVALID:<原因>。

所有测试只使用 tmp_path 中的合成数据和 mock，不读写正式 HOLD 文件、正式数据库或任何真实交易接口。
测试分两组：
* test_entry_*：只断言入口判定 hold_state() == "HOLD"（修复前在攻击用例上为 RELEASED → 红灯）。
* test_verdict_*：断言整链校验的诊断结论（依赖新增的 hold_chain_status；修复前不存在 → 红灯）。
"""
from __future__ import annotations

import importlib.util
import json
import logging
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REAL = Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src"))
from paper import failstop as FS  # noqa: E402  (只用 chain_append 生成合成链)

FAKE_BY = "TEST FIXTURE in tmp_path (synthetic, not an approval)"


# ----------------------------------------------------------------------------- helpers
def _gated():
    """每个测试单独加载一份入口模块（不作为 __main__，不调用 main，除非测试显式调用）。"""
    spec = importlib.util.spec_from_file_location(f"rbg_h3_{id(object())}", ROOT / "scripts/run_builder_gated.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def G(tmp_path):
    m = _gated()
    reg = tmp_path / "reports/phase3k/hold_registry.jsonl"
    reg.parent.mkdir(parents=True)
    m.HOLD_REGISTRY = reg
    # 防御：确认测试绝不指向正式 HOLD 文件
    assert REAL not in reg.resolve().parents
    return m


def _app(p: Path, state: str, **extra) -> dict:
    return FS.chain_append(p, {"type": "hold", "state": state, "by": FAKE_BY, **extra})


def _lines(p: Path) -> list[str]:
    return p.read_text().split("\n")[:-1]


def _write_lines(p: Path, lines: list[str]):
    p.write_text("".join(x + "\n" for x in lines))


def _verdict(G):
    st = G.hold_chain_status(G.HOLD_REGISTRY)
    assert isinstance(st, tuple) and len(st) == 2
    return st


# ----------------------------------------------------------------------------- scenario builders
def s01_single_hold(p):
    _app(p, "HOLD")


def s02_multi_hold(p):
    _app(p, "HOLD"); _app(p, "HOLD", note="second"); _app(p, "HOLD", note="third")


def s03_unlinked_released(p):
    _app(p, "HOLD")
    with p.open("a") as f:
        f.write(json.dumps({"type": "hold", "state": "RELEASED"}) + "\n")


def s04_state_flipped_no_rehash(p):
    _app(p, "HOLD")
    r = json.loads(_lines(p)[0]); r["state"] = "RELEASED"
    _write_lines(p, [json.dumps(r)])


def _hhr(p):
    _app(p, "HOLD"); _app(p, "HOLD", note="mid"); _app(p, "RELEASED")


def s05_middle_hash_modified(p):
    _hhr(p)
    L = _lines(p); r = json.loads(L[1]); r["hash"] = "f" * 64; L[1] = json.dumps(r)
    _write_lines(p, L)


def s06_prev_hash_modified(p):
    _hhr(p)
    L = _lines(p); r = json.loads(L[2]); r["prev_hash"] = "e" * 64; L[2] = json.dumps(r)
    _write_lines(p, L)


def s07_middle_deleted(p):
    _hhr(p)
    L = _lines(p); del L[1]
    _write_lines(p, L)


def s08_reordered(p):
    _hhr(p)
    L = _lines(p)
    _write_lines(p, [L[1], L[0], L[2]])


def s09_duplicated(p):
    _hhr(p)
    L = _lines(p)
    _write_lines(p, L + [L[2]])


def s10_empty(p):
    p.write_text("")


def s11_missing(p):
    if p.exists():
        p.unlink()


def s12_tail_incomplete(p):
    _app(p, "HOLD")
    with p.open("a") as f:
        f.write('{"type": "hold", "state": "RELEASED", "seq": 1, "prev_hash": "')


def s13_middle_corrupt(p):
    _hhr(p)
    L = _lines(p); L[1] = L[1][: len(L[1]) // 2]
    _write_lines(p, L)


def s14_unknown_state(p):
    _app(p, "HOLD"); _app(p, "PAUSED")


def s15_recomputed_released(p):
    _app(p, "HOLD"); _app(p, "RELEASED")       # 完整重算、形式合法的 RELEASED 链（没有离线检查点）


def s15b_regenerated_released_only(p):
    _app(p, "RELEASED")                          # 整份重新生成为只有一条合法 RELEASED


def s16_checkpoint_missing(p):
    s15_recomputed_released(p)                   # 没有任何检查点文件


def _ckpt(p: Path, body: str | bytes):
    for name in ("offline_checkpoint.json", "hold_checkpoint.json", "checkpoint.json"):
        q = p.parent / name
        q.write_bytes(body if isinstance(body, bytes) else body.encode())


def s17_checkpoint_mismatch(p):
    s15_recomputed_released(p)
    _ckpt(p, json.dumps({"tip_hash": "0" * 63 + "1", "records": 2, "state": "RELEASED", "signed_by": "user"}))


def s18_checkpoint_corrupt(p):
    s15_recomputed_released(p)
    _ckpt(p, b"\x00\xffnot-json{")


def s18b_checkpoint_matching(p):
    """额外：即使放一个与链尾完全匹配的“检查点”文件，本工作包也不识别任何检查点 → 仍 HOLD。"""
    s15_recomputed_released(p)
    L = _lines(p); tip = json.loads(L[-1])["hash"]
    _ckpt(p, json.dumps({"tip_hash": tip, "records": len(L), "state": "RELEASED", "signed_by": "user"}))


def sx_blank_line_in_middle(p):
    _app(p, "HOLD"); _app(p, "RELEASED")
    L = _lines(p)
    p.write_text(L[0] + "\n\n" + L[1] + "\n")


def sx_no_trailing_newline(p):
    _app(p, "HOLD"); _app(p, "RELEASED")
    p.write_text(p.read_text().rstrip("\n"))


def sx_extra_unknown_field(p):
    _app(p, "HOLD"); _app(p, "RELEASED", approved=True)


def sx_wrong_type(p):
    _app(p, "HOLD"); FS.chain_append(p, {"type": "release", "state": "RELEASED", "by": FAKE_BY})


def sx_seq_gap(p):
    """seq 被改但 hash 全部重算：链接与哈希都合法，只有 seq 不连续 → 必须 INVALID。"""
    _app(p, "HOLD")
    r0 = json.loads(_lines(p)[0])
    b = {"type": "hold", "state": "RELEASED", "by": FAKE_BY, "seq": 5, "ts_utc": r0["ts_utc"], "prev_hash": r0["hash"]}
    b["hash"] = FS._sha(b)
    with p.open("a") as f:
        f.write(json.dumps(b) + "\n")


def sx_cr_inside_line(p):
    """两条合法链记录用裸 \\r 连在同一“行”：failstop._read(splitlines) 会看到 2 条合法记录，按 \\n 计只有 1 行 → 必须 INVALID。"""
    _app(p, "HOLD"); _app(p, "RELEASED")
    L = _lines(p)
    p.write_text(L[0] + "\r" + L[1] + "\n")


def sx_padded_line(p):
    _app(p, "HOLD"); _app(p, "RELEASED")
    L = _lines(p)
    p.write_text(L[0] + "\n" + " " + L[1] + "\n")


def sx_directory(p):
    p.mkdir()


SCEN = {
    "01_single_hold": (s01_single_hold, "VALID_HOLD"),
    "02_multi_hold": (s02_multi_hold, "VALID_HOLD"),
    "03_unlinked_released": (s03_unlinked_released, "INVALID:fields"),
    "04_state_flipped_no_rehash": (s04_state_flipped_no_rehash, "INVALID:hash"),
    "05_middle_hash_modified": (s05_middle_hash_modified, "INVALID:hash"),
    "06_prev_hash_modified": (s06_prev_hash_modified, "INVALID:prev_hash"),
    "07_middle_deleted": (s07_middle_deleted, "INVALID:seq"),
    "08_reordered": (s08_reordered, "INVALID:seq"),
    "09_duplicated": (s09_duplicated, "INVALID:seq"),
    "10_empty": (s10_empty, "INVALID:empty"),
    "11_missing": (s11_missing, "INVALID:error"),
    "12_tail_incomplete": (s12_tail_incomplete, "INVALID:incomplete_tail"),
    "13_middle_corrupt": (s13_middle_corrupt, "INVALID:error"),
    "14_unknown_state": (s14_unknown_state, "INVALID:type_or_state"),
    "15_recomputed_released": (s15_recomputed_released, "VALID_RELEASED_UNCONFIRMED"),
    "15b_regenerated_released_only": (s15b_regenerated_released_only, "VALID_RELEASED_UNCONFIRMED"),
    "16_checkpoint_missing": (s16_checkpoint_missing, "VALID_RELEASED_UNCONFIRMED"),
    "17_checkpoint_mismatch": (s17_checkpoint_mismatch, "VALID_RELEASED_UNCONFIRMED"),
    "18_checkpoint_corrupt": (s18_checkpoint_corrupt, "VALID_RELEASED_UNCONFIRMED"),
    "18b_checkpoint_matching": (s18b_checkpoint_matching, "VALID_RELEASED_UNCONFIRMED"),
    "x_blank_line_in_middle": (sx_blank_line_in_middle, "INVALID:blank_or_padded_line"),
    "x_no_trailing_newline": (sx_no_trailing_newline, "INVALID:incomplete_tail"),
    "x_extra_unknown_field": (sx_extra_unknown_field, "INVALID:fields"),
    "x_wrong_type": (sx_wrong_type, "INVALID:type_or_state"),
    "x_seq_gap": (sx_seq_gap, "INVALID:seq"),
    "x_cr_inside_line": (sx_cr_inside_line, "INVALID:line_split"),
    "x_padded_line": (sx_padded_line, "INVALID:blank_or_padded_line"),
    "x_directory": (sx_directory, "INVALID:error"),
}


# ----------------------------------------------------------------------------- 1–18：入口判定
@pytest.mark.parametrize("name", list(SCEN))
def test_entry_hold_state_is_hold(G, name):
    build, _ = SCEN[name]
    build(G.HOLD_REGISTRY)
    assert G.hold_state() == "HOLD"


# ----------------------------------------------------------------------------- 1–18：整链校验诊断
@pytest.mark.parametrize("name", list(SCEN))
def test_verdict_full_chain(G, name):
    build, expect = SCEN[name]
    build(G.HOLD_REGISTRY)
    verdict, why = _verdict(G)
    assert verdict == expect, (verdict, why)       # 精确到失败原因（变异测试要求）
    assert G.hold_state() == "HOLD"


def test_verdict_matches_failstop_chain_verify_on_valid_chain(G):
    s02_multi_hold(G.HOLD_REGISTRY)
    fv = FS.chain_verify(G.HOLD_REGISTRY)
    verdict, why = _verdict(G)
    assert fv["ok"] and fv["records"] == 3 and verdict == "VALID_HOLD"
    assert fv["tip_hash"] in why and "records=3" in why


def test_verdict_rejects_chain_failstop_accepts_but_has_blank_line(G):
    """failstop._read 会跳过空行；入口必须更严格：非空行数 == 已校验记录数且不允许任何空行。"""
    sx_blank_line_in_middle(G.HOLD_REGISTRY)
    assert FS.chain_verify(G.HOLD_REGISTRY)["ok"] is True      # 正式校验器本身接受
    assert _verdict(G)[0].startswith("INVALID:")
    assert G.hold_state() == "HOLD"


# ----------------------------------------------------------------------------- 故障注入：校验器异常 → HOLD
def test_fault_failstop_raises_is_hold(G, monkeypatch):
    s15_recomputed_released(G.HOLD_REGISTRY)
    monkeypatch.setattr(FS, "chain_verify", lambda p: (_ for _ in ()).throw(OSError("injected")))
    assert G.hold_state() == "HOLD"
    assert _verdict(G)[0] == "INVALID:error"


def test_fault_failstop_returns_garbage_is_hold(G, monkeypatch):
    s02_multi_hold(G.HOLD_REGISTRY)
    monkeypatch.setattr(FS, "chain_verify", lambda p: {"ok": "yes"})
    assert G.hold_state() == "HOLD"
    assert _verdict(G)[0] == "INVALID:failstop_chain_verify"


def test_fault_failstop_disagrees_on_tip_is_hold(G, monkeypatch):
    """两次读取之间文件被替换（TOCTOU）：内存校验与 failstop 校验的 tip 不一致 → INVALID。"""
    s02_multi_hold(G.HOLD_REGISTRY)
    real = FS.chain_verify
    monkeypatch.setattr(FS, "chain_verify", lambda p: {**real(p), "tip_hash": "a" * 64})
    assert _verdict(G)[0] == "INVALID:failstop_chain_verify"
    assert G.hold_state() == "HOLD"


def test_fault_failstop_not_ok_is_hold(G, monkeypatch):
    s02_multi_hold(G.HOLD_REGISTRY)
    real = FS.chain_verify
    monkeypatch.setattr(FS, "chain_verify", lambda p: {**real(p), "ok": False})
    assert _verdict(G)[0] == "INVALID:failstop_chain_verify"
    assert G.hold_state() == "HOLD"


def test_fault_failstop_record_count_disagrees_is_hold(G, monkeypatch):
    s02_multi_hold(G.HOLD_REGISTRY)
    real = FS.chain_verify
    monkeypatch.setattr(FS, "chain_verify", lambda p: {**real(p), "records": 4})
    assert _verdict(G)[0] == "INVALID:failstop_chain_verify"
    assert G.hold_state() == "HOLD"


def test_cr_split_chain_is_valid_for_failstop_but_invalid_at_entry(G):
    sx_cr_inside_line(G.HOLD_REGISTRY)
    fv = FS.chain_verify(G.HOLD_REGISTRY)
    assert fv["ok"] is True and fv["records"] == 2              # 正式校验器按 splitlines 接受
    assert _verdict(G)[0] == "INVALID:line_split"
    assert G.hold_state() == "HOLD"


def test_fault_unreadable_bytes_is_hold(G):
    G.HOLD_REGISTRY.write_bytes(b"\xff\xfe\x00garbage\n")
    assert G.hold_state() == "HOLD"
    assert _verdict(G)[0] == "INVALID:error"


def test_hold_state_signature_unchanged(G):
    import inspect
    sig = inspect.signature(G.hold_state)
    assert list(sig.parameters) == [] and G.hold_state() == "HOLD"


def test_no_bypass_switches_in_entry_source():
    src = (ROOT / "scripts/run_builder_gated.py").read_text()
    for bad in ("--force", "ignore-hold", "ignore_hold", "skip-chain", "skip_chain", "argparse", "sys.argv", "QD_HOLD", "QD_SKIP"):
        assert bad not in src, bad


# ----------------------------------------------------------------------------- 19/20：入口 main() 的端到端 mock
class _Run:
    def __init__(self, d: Path):
        self.dir = d; self.records = []; self.refetch = None
        self.log = logging.getLogger("h3_fake_run")

    def record(self, **kw):
        self.records.append(kw)


def _install_fakes(G, monkeypatch, tmp_path, *, gate_ok=True):
    """把 main() 依赖的模块全部替换为 sys.modules 级别的假模块，ROOT 指向 tmp_path。"""
    calls = {"issue": [], "unlock": 0, "lock": 0, "orig": 0, "revoke": 0, "bp_main": 0, "cg_eval": 0, "fail_closed": []}
    root = tmp_path / "root"; (root / "reports/phase3d").mkdir(parents=True)
    monkeypatch.setattr(G, "ROOT", root)
    VMAP = {"A": ("A_full", "A_risk1", ["NVDA"]), "B": ("B_full", "B_risk1", ["SPY"])}

    LG = types.ModuleType("qd_ledger_guard"); LG.LOADED_VIA_PTH = True
    LG.install = lambda r: None
    def _issue(r, verify=None, scope="full"):
        calls["issue"].append(scope)
        if verify is not None and not verify():
            raise PermissionError("fake LG.issue: verification failed")
        return str(r)
    LG.issue = _issue
    LG.revoke = lambda r: calls.__setitem__("revoke", calls["revoke"] + 1)
    LP = types.ModuleType("ledger_perms")
    LP.unlock = lambda r: calls.__setitem__("unlock", calls["unlock"] + 1)
    LP.lock = lambda r: calls.__setitem__("lock", calls["lock"] + 1)

    SR = types.ModuleType("paper.shadow_runner"); SR.VERSION_MAP = dict(VMAP); SR.LINE1 = "A"
    def _orig(run, *a, **k):
        calls["orig"] += 1
        (run.dir / "orders.jsonl").write_text('{"order": "SYNTHETIC"}\n')
        (run.dir / "fills.jsonl").write_text('{"fill": "SYNTHETIC"}\n')
        return {"gate": {}, "versions": {n: {"full": {"result": "SUCCESS"}} for n in SR.VERSION_MAP}}
    SR.run_all_gated = _orig
    SD = types.ModuleType("paper.sched_data"); SD._raw_unadjusted = lambda s: None; SD.nasdaq_rows = lambda *a: []; SD.TOL_REL = 0.001
    RG = types.ModuleType("paper.run_gate"); RG.now = lambda: "2026-11-10T00:00:00+00:00"; RG._meta = lambda *a: {}
    pkg = types.ModuleType("paper"); pkg.__path__ = []
    pkg.shadow_runner, pkg.sched_data, pkg.run_gate, pkg.failstop = SR, SD, RG, FS
    CG = types.ModuleType("continuity_gate"); CG.GATE_VERSION = "CG_v1"
    def _eval(*a, **k):
        calls["cg_eval"] += 1
        return {"ledgers": {v: {"pass": True, "latest_complete_session": "2026-11-09"} for t in VMAP.values() for v in t[:2]}, "fail_closed": False}
    CG.evaluate = _eval
    def _fc(full_map, e):
        calls["fail_closed"].append(str(e))
        return {"ledgers": {v: {"pass": False, "reasons": [str(e)]} for t in full_map.values() for v in t[:2]}, "fail_closed": True, "error": str(e)}
    CG.fail_closed = _fc
    run = _Run(tmp_path / "run"); run.dir.mkdir()
    BP = types.ModuleType("builder_paper")
    def _bp_main():
        calls["bp_main"] += 1
        return sys.modules["paper.shadow_runner"].run_all_gated(run, None, None, 0.0, "code")
    BP.main = _bp_main
    PI = types.ModuleType("common.path_isolation")
    PI.isolation_enabled = lambda: False
    PI.require_isolated_root = lambda r: None
    class IsolationError(Exception): ...
    PI.IsolationError = IsolationError
    for name, mod in {"qd_ledger_guard": LG, "ledger_perms": LP, "builder_paper": BP, "paper": pkg, "paper.shadow_runner": SR,
                      "paper.sched_data": SD, "paper.run_gate": RG, "paper.failstop": FS, "continuity_gate": CG,
                      "common.path_isolation": PI}.items():
        monkeypatch.setitem(sys.modules, name, mod)
    if gate_ok:
        monkeypatch.setattr(G, "gate_code_hash", lambda root=None: "g" * 64)
        monkeypatch.setattr(G, "registered_hash", lambda: "g" * 64)
        monkeypatch.setattr(G, "er_hash", lambda root=None: "e" * 64)
        real_latest = G._latest
        monkeypatch.setattr(G, "_latest", lambda path, typ: {"er_code_hash": "e" * 64} if typ == "entry_restriction_lock" else real_latest(path, typ))
    for k in [k for k in list(__import__("os").environ) if k.startswith("QD_")]:
        monkeypatch.delenv(k)
    return calls, run


@pytest.mark.parametrize("name", ["03_unlinked_released", "04_state_flipped_no_rehash", "15_recomputed_released",
                                  "15b_regenerated_released_only", "18b_checkpoint_matching", "01_single_hold", "11_missing"])
def test_19_ledger_guard_issue_cannot_bypass_hold(G, monkeypatch, tmp_path, name):
    """所有门禁哈希均“匹配”、连续性闸门全部通过、HOLD 文件含 RELEASED：写窗口 LG.issue(scope=full) 不得被调用，
    LP.unlock 不得被调用；唯一被允许的是 halts-only 窗口。"""
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    SCEN[name][0](G.HOLD_REGISTRY)
    assert G.main() == 0
    assert "full" not in calls["issue"], calls
    assert set(calls["issue"]) <= {"halts"}
    assert calls["unlock"] == 0
    cg = json.loads((run.dir / "continuity_gate.json").read_text())
    assert cg["operator_hold"] == "HOLD" and cg["passed_versions"] == [] and cg["blocked_versions"] == ["A", "B"]


@pytest.mark.parametrize("name", ["03_unlinked_released", "15_recomputed_released", "17_checkpoint_mismatch", "13_middle_corrupt"])
def test_20_builder_ledger_runner_never_called_when_blocked(G, monkeypatch, tmp_path, name):
    """阻断时：锁定的账本执行器（shadow_runner.run_all_gated 原函数，产生信号/订单/成交）调用次数为 0，
    没有任何订单或成交文件，所有版本记为 WAITING_DATA 且原因含 operator HOLD。"""
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    SCEN[name][0](G.HOLD_REGISTRY)
    assert G.main() == 0
    assert calls["orig"] == 0
    assert not (run.dir / "orders.jsonl").exists() and not (run.dir / "fills.jsonl").exists()
    assert len(run.records) == 4 and {r["result"] for r in run.records} == {"WAITING_DATA"}
    assert all("operator HOLD" in r["reason"] for r in run.records)


def test_20b_harness_sanity_runner_called_only_if_hold_state_released(G, monkeypatch, tmp_path):
    """测试替身自检：若把 hold_state 强制替换为 RELEASED，同一套 mock 会调用执行器——证明 19/20 的 0 次不是 mock 失效造成的。
    （这是测试内的 monkeypatch，不是产品路径。）"""
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    s01_single_hold(G.HOLD_REGISTRY)
    monkeypatch.setattr(G, "hold_state", lambda: "RELEASED")
    assert G.main() == 0
    assert calls["orig"] == 1 and "full" in calls["issue"] and calls["unlock"] == 1


def test_19b_issue_window_rechecks_hold_state(G, monkeypatch, tmp_path):
    """纵深防御：即使第一次 hold_state() 被（测试内 monkeypatch）伪造成 RELEASED，写窗口 LG.issue(scope=full) 的
    verify 仍会重新调用 hold_state()；第二次返回 HOLD → issue 拒绝，执行器 0 次。"""
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    s15_recomputed_released(G.HOLD_REGISTRY)
    seq = iter(["RELEASED"])
    real_hs = G.hold_state
    monkeypatch.setattr(G, "hold_state", lambda: next(seq, None) or real_hs())
    with pytest.raises(PermissionError):
        G.main()
    assert calls["orig"] == 0 and calls["issue"].count("full") == 1


def test_20c_hold_state_exception_inside_entry_is_hold(G, monkeypatch, tmp_path):
    """hold_state 内部依赖抛异常（failstop 被替换为坏模块）→ 入口仍 HOLD，执行器 0 次。"""
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    s15_recomputed_released(G.HOLD_REGISTRY)
    bad = types.ModuleType("paper.failstop")
    monkeypatch.setitem(sys.modules, "paper.failstop", bad)
    sys.modules["paper"].failstop = bad
    assert G.main() == 0
    assert calls["orig"] == 0 and "full" not in calls["issue"]


def test_20d_bypass_like_argv_and_env_do_not_release(G, monkeypatch, tmp_path):
    calls, run = _install_fakes(G, monkeypatch, tmp_path)
    s15_recomputed_released(G.HOLD_REGISTRY)
    monkeypatch.setattr(sys, "argv", ["run_builder_gated.py", "--force", "--ignore-hold", "--skip-chain-check"])
    monkeypatch.setenv("QD_SKIP_HOLD", "1"); monkeypatch.setenv("QD_FORCE_RELEASE", "1")
    assert G.main() == 0
    assert calls["orig"] == 0 and "full" not in calls["issue"]


def test_tests_never_point_at_formal_files(G):
    assert REAL not in Path(G.HOLD_REGISTRY).resolve().parents
    assert ROOT.resolve() != REAL.resolve(), "H3 测试禁止在正式工作区运行"
