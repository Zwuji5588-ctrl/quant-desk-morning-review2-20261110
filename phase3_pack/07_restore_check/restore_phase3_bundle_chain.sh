#!/bin/bash
# Restore the phase-3 acceptance branch from bundles only: round-2 full bundle (base, read locally) → review3 incremental
# bundle (from the review3 pack zip) → phase3 incremental bundle (this pack). Sparse checkout without real_holdings/; full suite.
set -u
PY=/workspace/quant-desk/.venv/bin/python; S=/workspace/phase3_pack/stage/phase3_pack
T=$(mktemp -d /tmp/p3_restore2.XXXX); echo "TMP=$T"
mkdir $T/r3 && (cd $T/r3 && $PY -m zipfile -e /workspace/morning_20261110_review3_pack/morning_20261110_review3_pack.zip .)
git clone -q --no-checkout /workspace/morning_20261110_review2_full_pack/content/01_git/sprint_morning-20261110-data-gates_full.bundle $T/repo && cd $T/repo
git fetch -q $T/r3/review3_pack/01_git/review3_incremental_c194df0..tip.bundle sprint/morning-20261110-review3-hardening:refs/heads/review3
git bundle verify $S/01_git/phase3_incremental_3a079d7..tip.bundle 2>&1
git fetch -q $S/01_git/phase3_incremental_3a079d7..tip.bundle sprint/morning-20261110-phase3-acceptance:refs/heads/phase3
TIP=$(git rev-parse phase3); OT=$(git -C /workspace/quant-desk rev-parse refs/heads/sprint/morning-20261110-phase3-acceptance)
echo "restored phase3 tip=$TIP original=$OT $([ $TIP = $OT ] && echo MATCH || echo MISMATCH)"
echo "tree restored=$(git rev-parse phase3^{tree}) original=$(git -C /workspace/quant-desk rev-parse $OT^{tree}) $([ $(git rev-parse phase3^{tree}) = $(git -C /workspace/quant-desk rev-parse $OT^{tree}) ] && echo MATCH || echo MISMATCH)"
git merge-base --is-ancestor 3a079d763d615437fdaaafcdf9956a1feaa3f8ef phase3 && echo "3a079d7 ancestor: yes"
git sparse-checkout init --no-cone; printf '/*\n!/real_holdings/\n' > .git/info/sparse-checkout; git checkout -q phase3
echo "HEAD=$(git rev-parse HEAD) real_holdings: $(ls -d real_holdings 2>/dev/null || echo absent)"
git fsck --no-dangling; echo "fsck exit=$?"
PYTHONDONTWRITEBYTECODE=1 $PY -m pytest tests -q -rA -p no:cacheprovider 2>&1; echo "pytest exit=$?"
cd /; rm -rf "$T" && echo "removed $T"
