#!/bin/bash
# DEF-H3 独立验证（指令第六节）：在全新临时目录重建隔离环境，不复用任何之前运行产生的登记文件或临时目录。
# 1) git archive FIX → 新目录；删除副本中的全部登记/HOLD 文件；2) 独立运行 H3 测试；3) 运行原始 H3 复现；
# 4) 在新目录中用原有登记脚本生成全新合成登记 + 合成 HOLD 链，再追加一条“完整重算、形式合法”的 RELEASED，
#    驱动副本入口 main()（假模块，门禁哈希不 mock）→ 必须 HOLD、执行器 0 次。
set -u
FIX=$1; REPO=/workspace/quant-desk; PY=/workspace/quant-desk/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d /tmp/h3_independent.XXXX); C=$T/qd; mkdir -p $C
export PYTHONDONTWRITEBYTECODE=1
echo "# DEF-H3 independent fresh rebuild  start_utc=$(date -u +%FT%TZ)  fix=$(git -C $REPO rev-parse $FIX)  tmp=$T"
git -C $REPO archive $FIX | tar -x -C $C
rm -f $C/reports/phase3j/gate_registry.jsonl $C/reports/phase3k/entry_restriction_registry.jsonl $C/reports/phase3k/hold_registry.jsonl
echo "fresh copy run_builder_gated.py sha256: $(sha256sum $C/scripts/run_builder_gated.py | cut -c1-64)"
echo "registries present after cleanup: $(ls $C/reports/phase3j/gate_registry.jsonl $C/reports/phase3k/*registry*.jsonl 2>/dev/null | wc -l)"
echo; echo "### 1) H3 tests (fresh copy)"
(cd $C && env -u GIT_DIR $PY -m pytest -q -rA -p no:cacheprovider tests/test_def_h3_hold_chain_fail_closed.py > $T/h3.out 2>&1); rc=$?; grep -c "^PASSED" $T/h3.out | sed 's/^/PASSED lines: /'; tail -n 1 $T/h3.out; echo "pytest exit=$rc"
echo; echo "### 2) original H3 repro on fresh copy (expect h1/h2/h3 entry assertions FAIL = bug gone)"
mkdir -p $C/design/remediation_20261110/repro  # repro file is part of the archived tree
(cd $C && env -u GIT_DIR $PY -m pytest -q -rA -p no:cacheprovider design/remediation_20261110/repro/test_repro_phase3_current_behavior.py -k "h1 or h2 or h3 or missing_or_corrupt" 2>&1 | grep -E "^(PASSED|FAILED)|passed|failed")
echo; echo "### 3) fresh synthetic registries + recomputed RELEASED chain → entry main()"
(cd $C && env -u GIT_DIR PYTHONPATH=$C/src $PY scripts/phase3j_register_gate.py >/dev/null && env -u GIT_DIR PYTHONPATH=$C/src $PY scripts/phase3k_register_er.py --hold >/dev/null)
(cd /tmp && PYTHONPATH=$C/src $PY -c "
import sys; sys.path.insert(0,'$C/src'); from paper import failstop as FS; from pathlib import Path
p=Path('$C/reports/phase3k/hold_registry.jsonl'); FS.chain_append(p, {'type':'hold','state':'RELEASED','by':'TEST FIXTURE fresh copy (not an approval)'})
print('synthetic HOLD chain:', FS.chain_verify(p))")
(cd /tmp && env -u GIT_DIR PYTHONPATH=$C/src $PY $HERE/h3_gate_er_check.py $C "INDEPENDENT fresh copy: new registration + valid recomputed RELEASED" 2>&1 | sed "s#$T#<tmp>#g")
(cd /tmp && PYTHONPATH=$C/src $PY -c "
import importlib.util; from pathlib import Path
s=importlib.util.spec_from_file_location('g','$C/scripts/run_builder_gated.py'); g=importlib.util.module_from_spec(s); s.loader.exec_module(g)
print('hold_chain_status =', g.hold_chain_status(g.HOLD_REGISTRY)[0], '| hold_state() =', g.hold_state())" | sed "s#$T#<tmp>#g")
rm -rf $T; echo "removed $T; end_utc=$(date -u +%FT%TZ)"
