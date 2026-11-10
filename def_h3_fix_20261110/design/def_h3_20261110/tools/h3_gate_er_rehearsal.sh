#!/bin/bash
# DEF-H3 gate_lock / ER 登记隔离演练（指令第五节）。全部在 mktemp 临时副本中进行；绝不复制回正式目录。
# 用法：h3_gate_er_rehearsal.sh FIX_REV
set -u
FIX=$1; BASE=e04428e2d32291d75948f265b075e90bd8793770
REPO=/workspace/quant-desk; PY=/workspace/quant-desk/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd); CHK=$HERE/h3_gate_er_check.py
T=$(mktemp -d /tmp/h3_rehearsal.XXXX); C=$T/copy; mkdir -p $C $T/saved
export PYTHONDONTWRITEBYTECODE=1
say(){ echo; echo "### $*"; }
reg(){ (cd "$1" && env -u GIT_DIR PYTHONPATH="$1/src" $PY scripts/phase3j_register_gate.py && env -u GIT_DIR PYTHONPATH="$1/src" $PY scripts/phase3k_register_er.py "${@:2}") 2>&1 | sed "s#$T#<tmp>#g"; }
chk(){ (cd /tmp && env -u GIT_DIR PYTHONPATH="$1/src" $PY $CHK "$1" "$2") 2>&1 | sed "s#$T#<tmp>#g"; }
echo "# DEF-H3 gate/ER isolated rehearsal  start_utc=$(date -u +%FT%TZ)  base=$BASE fix=$FIX tmp=$T"
echo "formal registries sha256 BEFORE (read-only):"; sha256sum $REPO/reports/phase3j/gate_registry.jsonl $REPO/reports/phase3k/entry_restriction_registry.jsonl $REPO/reports/phase3k/hold_registry.jsonl $REPO/reports/phase3f/schedule_registry.jsonl
git -C $REPO archive $BASE | tar -x -C $C
git -C $REPO show $FIX:tests/test_def_h3_hold_chain_fail_closed.py > $C/tests/test_def_h3_hold_chain_fail_closed.py
rm -f $C/reports/phase3j/gate_registry.jsonl $C/reports/phase3k/entry_restriction_registry.jsonl $C/reports/phase3k/hold_registry.jsonl
say "STEP 1  未修改代码 + 合成登记（用原有登记脚本 phase3j_register_gate.py / phase3k_register_er.py --hold 在副本中生成）"
reg $C --hold
cp $C/reports/phase3j/gate_registry.jsonl $T/saved/gate_registry.step1.jsonl; cp $C/reports/phase3k/entry_restriction_registry.jsonl $T/saved/er_registry.step1.jsonl; cp $C/reports/phase3k/hold_registry.jsonl $T/saved/hold_registry.step1.jsonl
echo "saved step-1 registries:"; (cd $T/saved && sha256sum *)
chk $C "S0 old code + old registration"
say "STEP 2  修改代码：覆盖修复后的 scripts/run_builder_gated.py（来自 $FIX）"
cp $C/scripts/run_builder_gated.py $T/saved/run_builder_gated.OLD.py
git -C $REPO show $FIX:scripts/run_builder_gated.py > $C/scripts/run_builder_gated.py
say "STEP 3  修改后代码 SHA256"; sha256sum $T/saved/run_builder_gated.OLD.py $C/scripts/run_builder_gated.py | sed "s#$T#<tmp>#g"
say "S1 新代码 + 只有旧登记（旧 hash）→ 必须 BLOCKED"; chk $C "S1 new code, old registration only"
say "STEP 4  在临时登记副本中按原有格式追加新登记（原有脚本，append-only）"; reg $C
for v in wrong wrong_er missing_gate missing_er corrupt_gate corrupt_er; do cp -a $C $T/v_$v; done   # 反例都从“新登记已正确”的状态出发，每次只注入一个故障
echo "registries after append (line counts):"; wc -l $C/reports/phase3j/gate_registry.jsonl $C/reports/phase3k/entry_restriction_registry.jsonl | sed "s#$T#<tmp>#g"
say "STEP 5  S2 新登记识别正确代码 hash → RECOGNIZED（门禁通过；但 HOLD 仍阻断：执行器 0 次）"; chk $C "S2 new code + new registration"
say "STEP 6  反例"
(cd /tmp && PYTHONPATH=$C/src $PY -c "
import sys; sys.path.insert(0,'$C/src'); from paper import failstop as FS; from pathlib import Path
r=FS.chain_append(Path('$T/v_wrong/reports/phase3j/gate_registry.jsonl'), {'type':'gate_lock','gate_version':'CG_v1','gate_code_hash':'0'*64,'note':'REHEARSAL wrong hash'})
print('appended wrong-hash gate_lock seq', r['seq'])")
chk $T/v_wrong "S3a wrong gate hash appended after the correct one (latest gate_lock = 000…)"
(cd /tmp && PYTHONPATH=$C/src $PY -c "
import sys; sys.path.insert(0,'$C/src'); from paper import failstop as FS; from pathlib import Path
r=FS.chain_append(Path('$T/v_wrong_er/reports/phase3k/entry_restriction_registry.jsonl'), {'type':'entry_restriction_lock','er_version':'ER_v1','er_code_hash':'f'*64,'note':'REHEARSAL wrong hash'})
print('appended wrong-hash entry_restriction_lock seq', r['seq'])")
chk $T/v_wrong_er "S3b wrong ER hash appended after the correct one"
rm $T/v_missing_gate/reports/phase3j/gate_registry.jsonl; chk $T/v_missing_gate "S4a gate registry missing"
rm $T/v_missing_er/reports/phase3k/entry_restriction_registry.jsonl; chk $T/v_missing_er "S4b ER registry missing"
printf '{"type": "gate_lock", "gate_code_hash": "trunc' >> $T/v_corrupt_gate/reports/phase3j/gate_registry.jsonl; chk $T/v_corrupt_gate "S5a gate registry corrupt tail (after a valid new registration)"
printf '{not json\n' >> $T/v_corrupt_er/reports/phase3k/entry_restriction_registry.jsonl; chk $T/v_corrupt_er "S5b ER registry corrupt line (after a valid new registration)"
say "S5c 旧 hash 重新出现在旧登记里不等于放行：old 记录仍在登记中，但最新 gate_lock 才算数（见 S6a）"
say "STEP 7  回滚演练：恢复旧代码"
cp $T/saved/run_builder_gated.OLD.py $C/scripts/run_builder_gated.py
chk $C "S6a rolled back to OLD code, latest registration = NEW hash → BLOCKED"
echo "--- append restore registration (same scripts, append-only)"; reg $C
chk $C "S6b OLD code + restore registration → RECOGNIZED (old code: no H3 protection)"
echo "registries after restore (line counts):"; wc -l $C/reports/phase3j/gate_registry.jsonl $C/reports/phase3k/entry_restriction_registry.jsonl | sed "s#$T#<tmp>#g"
say "副本内 HOLD 合成链"; cat $C/reports/phase3k/hold_registry.jsonl
echo; echo "formal registries sha256 AFTER (read-only):"; sha256sum $REPO/reports/phase3j/gate_registry.jsonl $REPO/reports/phase3k/entry_restriction_registry.jsonl $REPO/reports/phase3k/hold_registry.jsonl $REPO/reports/phase3f/schedule_registry.jsonl
rm -rf $T; echo "removed tmp; end_utc=$(date -u +%FT%TZ)"
