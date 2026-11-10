#!/bin/bash
# 红灯运行：在 git archive 临时副本里，把新增契约测试跑在“会让它们变红”的代码上。只动 /tmp 副本，不碰正式工作区。
# R1 修复前入口（覆盖 e04428e:scripts/run_builder_gated.py）；R2 变异：入口改为“承认形式合法的 RELEASED”；
# R3 变异：对未列入例外的门禁文件 scripts/continuity_gate.py 做一处未授权改动。
# 用法：h3c_red_runs.sh REV
set -u
REV=$1; REPO=/workspace/quant-desk; PY=/workspace/quant-desk/.venv/bin/python
TESTS="tests/test_h3_contract_A_approved_exception.py tests/test_h3_contract_B_gate_baseline_v2.py tests/test_h3_phase3jk_negative_recontract.py"
one() {  # label mutate_cmd
  local T; T=$(mktemp -d /tmp/h3c_red.XXXX)
  git -C $REPO archive $REV | tar -x -C $T
  (cd $T && eval "$2")
  echo; echo "################################################################"
  echo "### $1"; echo "### rev=$REV tmp=$T  start_utc=$(date -u +%FT%TZ)"
  echo "### run_builder_gated.py sha256=$(sha256sum $T/scripts/run_builder_gated.py | cut -c1-64)  continuity_gate.py sha256=$(sha256sum $T/scripts/continuity_gate.py | cut -c1-64)"
  echo "### 命令: $PY -m pytest -q -rA -p no:cacheprovider $TESTS   (cwd=tmp, GIT_DIR=$REPO/.git)"
  (cd $T && GIT_DIR=$REPO/.git PYTHONDONTWRITEBYTECODE=1 $PY -m pytest -q -rA -p no:cacheprovider $TESTS 2>&1); rc=$?
  echo "### end_utc=$(date -u +%FT%TZ)  pytest exit=$rc"
  rm -rf $T
}
one "R1 pre-fix entry: overlay e04428e:scripts/run_builder_gated.py" "git -C $REPO show e04428e2d32291d75948f265b075e90bd8793770:scripts/run_builder_gated.py > scripts/run_builder_gated.py"
one "R2 mutation on fixed entry: honour a chain-valid RELEASED (M02 of DEF-H3)" "python3 - <<'PYEOF'
p='scripts/run_builder_gated.py'; s=open(p).read(); a='    return \"HOLD\"\n\n\n\ndef classify'
assert s.count(a)==1; open(p,'w').write(s.replace(a,'    return \"RELEASED\" if LAST_HOLD_CHAIN[0] == \"VALID_RELEASED_UNCONFIRMED\" else \"HOLD\"\n\n\n\ndef classify'))
PYEOF"
one "R3 mutation: unauthorised one-line change to non-whitelisted gate file scripts/continuity_gate.py" "printf '\n# unauthorised change (red-run mutation)\n' >> scripts/continuity_gate.py"
