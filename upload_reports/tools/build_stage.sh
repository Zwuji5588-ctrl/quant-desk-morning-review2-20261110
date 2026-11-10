#!/bin/bash
# 构建三个归档分支的暂存目录（只读来源；不改动原始包/ZIP/分支）
set -euo pipefail
U=/workspace/phase3_6/github_upload; ST=$U/stage; rm -rf $ST; mkdir -p $ST/b1 $ST/b2 $ST/b3
REPO=/workspace/quant-desk; BASE=3a079d763d615437fdaaafcdf9956a1feaa3f8ef
export_src () { # $1 branch  $2 dest
  local br=$1 dst=$2 tip; tip=$(git -C $REPO rev-parse refs/heads/$br); mkdir -p $dst/files $dst/patches
  git -C $REPO diff --name-only --diff-filter=AM $BASE $tip > $dst/changed_files.txt
  git -C $REPO archive $tip $(cat $dst/changed_files.txt) | tar -x -C $dst/files
  git -C $REPO diff --name-status $BASE $tip > $dst/name_status_vs_base.txt
  git -C $REPO diff --stat $BASE $tip > $dst/diffstat_vs_base.txt
  git -C $REPO log --format='commit %H%nAuthor: %an <%ae>%nDate:   %aI%n%n%B' $BASE..$tip > $dst/commit_log_full.txt
  git -C $REPO log --format='%H %s' $BASE..$tip > $dst/commit_chain.txt
  git -C $REPO format-patch -q $BASE..$tip -o $dst/patches
  git -C $REPO bundle create $dst/incremental_${BASE:0:7}..${tip:0:7}.bundle $BASE..$br 2>/dev/null
  { git -C $REPO bundle verify $dst/incremental_${BASE:0:7}..${tip:0:7}.bundle 2>&1; echo "list-heads:"; git bundle list-heads $dst/incremental_${BASE:0:7}..${tip:0:7}.bundle; } > $dst/bundle_verify.txt
  printf 'source_branch=%s\nsource_tip=%s\nbase=%s\nexported_with=git archive <tip> <changed files> (A/M vs base)\n' $br $tip $BASE > $dst/SOURCE.txt
}
# ---- b1 phase3
python3 - <<'PY'
import zipfile; zipfile.ZipFile('/workspace/phase3_pack/phase3_acceptance_pack.zip').extractall('/workspace/phase3_6/github_upload/stage/b1')
PY
export_src sprint/morning-20261110-phase3-acceptance $ST/b1/source_branch_export
# ---- b2 phase4 (phase3_6 pack 子集：共享部分 + phase4)
P=$U/x36/phase3_6_pack_20261110
python3 - <<'PY'
import zipfile; zipfile.ZipFile('/workspace/phase3_6/pack/phase3_6_pack_20261110.zip').extractall('/tmp/p36x')
PY
mkdir -p $ST/b2/phase3_6_pack_20261110 $ST/b3/phase3_6_pack_20261110
for b in b2 b3; do
  for x in README.md SHA256SUMS 00_plan 01_formal_readonly_recheck 03_security_scan; do cp -a /tmp/p36x/phase3_6_pack_20261110/$x $ST/$b/phase3_6_pack_20261110/; done
  mkdir -p $ST/$b/phase3_6_pack_20261110/02_git; cp /tmp/p36x/phase3_6_pack_20261110/02_git/bundle_verify.txt $ST/$b/phase3_6_pack_20261110/02_git/
done
cp -a /tmp/p36x/phase3_6_pack_20261110/phase4 $ST/b2/phase3_6_pack_20261110/
cp /tmp/p36x/phase3_6_pack_20261110/02_git/phase4_* $ST/b2/phase3_6_pack_20261110/02_git/
for n in 5 6; do cp -a /tmp/p36x/phase3_6_pack_20261110/phase$n $ST/b3/phase3_6_pack_20261110/; cp /tmp/p36x/phase3_6_pack_20261110/02_git/phase${n}_* $ST/b3/phase3_6_pack_20261110/02_git/; done
rm -rf /tmp/p36x
export_src sprint/phase4-forward-sim-prep $ST/b2/source_branch_export_phase4
mkdir -p $ST/b3/phase5 $ST/b3/phase6
export_src sprint/phase5-strategy-review $ST/b3/phase5/source_branch_export
export_src sprint/phase6-live-readiness $ST/b3/phase6/source_branch_export
# ---- plans on every branch
for b in b1 b2 b3; do mkdir -p $ST/$b/plans/phase3-phase6; cp /workspace/phase3_6/PHASE3_6_MASTER_PLAN.md /workspace/phase3_6/TASK_BOARD_20261110.md /workspace/phase3_6/EVIDENCE_INDEX.md /workspace/phase3_6/INSTRUCTION_PHASE3_6_20261110.txt /workspace/phase3_6/INSTRUCTION_UPLOAD_PHASE3_6_20261110.txt $ST/$b/plans/phase3-phase6/; done
echo built
