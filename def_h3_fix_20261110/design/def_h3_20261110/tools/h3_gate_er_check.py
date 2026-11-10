#!/usr/bin/env python3
"""在隔离副本 COPY 中检查 gate_lock / ER 登记是否“识别”当前代码。两层：
(1) 与入口 run_builder_gated.gated() 第 125-130 行完全相同的比较（直接调用副本模块的函数）；
(2) 用 H3 测试里的假模块驱动副本入口 main()（门禁哈希函数不 mock，真实读副本登记），读 continuity_gate.json。
用法：h3_gate_er_check.py COPY LABEL   —— 只读写 COPY 和它下面的临时目录。"""
import importlib.util, json, sys, tempfile
from pathlib import Path
import pytest

copy, label = Path(sys.argv[1]).resolve(), sys.argv[2]
assert not str(copy).startswith("/workspace/quant-desk"), "必须是临时副本"
spec = importlib.util.spec_from_file_location("rbg_rehearsal", copy / "scripts/run_builder_gated.py")
G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
assert G.ROOT == copy and str(G.REGISTRY).startswith(str(copy)) and str(G.ER_REGISTRY).startswith(str(copy))
out = {"label": label, "run_builder_gated_sha256": __import__("hashlib").sha256((copy / "scripts/run_builder_gated.py").read_bytes()).hexdigest()}
try:
    cur, reg = G.gate_code_hash(), G.registered_hash()
    erc, err_ = G.er_hash(), (G._latest(G.ER_REGISTRY, "entry_restriction_lock") or {}).get("er_code_hash")
    out.update(gate_code_hash=cur, registered_gate_hash=reg, er_code_hash=erc, registered_er_hash=err_,
               direct="RECOGNIZED" if (cur == reg and erc == err_) else "BLOCKED(hash mismatch)")
except Exception as e:  # 与入口一致：任何异常都失败关闭
    out.update(direct=f"BLOCKED(exception {type(e).__name__}: {str(e)[:120]})")

sys.path.insert(0, str(copy / "tests"))
import test_def_h3_hold_chain_fail_closed as T  # noqa: E402  (副本中的测试文件：假模块驱动器)
with pytest.MonkeyPatch.context() as mp, tempfile.TemporaryDirectory(dir=str(copy.parent)) as td:
    real_reg = G.HOLD_REGISTRY
    calls, run = T._install_fakes(G, mp, Path(td), gate_ok=False)
    mp.setattr(G, "HOLD_REGISTRY", real_reg)          # 副本里的合成 HOLD 链
    rc = G.main()
    cg = json.loads((run.dir / "continuity_gate.json").read_text())
    out["entry_main"] = {"exit": rc, "fail_closed": cg.get("fail_closed"), "error": (cg.get("error") or "")[:160],
                         "gate_code_hash_reported": cg.get("gate_code_hash"), "operator_hold": cg.get("operator_hold"),
                         "passed_versions": cg.get("passed_versions"), "ledger_runner_calls": calls["orig"],
                         "full_window_issued": "full" in calls["issue"], "cg_evaluate_called": calls["cg_eval"]}
out["gate_check"] = "RECOGNIZED" if (out["direct"] == "RECOGNIZED" and out["entry_main"]["fail_closed"] is False) else "BLOCKED"
print(json.dumps(out, ensure_ascii=False, indent=1))
