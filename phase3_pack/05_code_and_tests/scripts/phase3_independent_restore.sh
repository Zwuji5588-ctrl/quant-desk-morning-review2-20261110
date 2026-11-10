#!/bin/bash
# Phase 3 WP3-4: independent restore test of the review3 pack (read-only towards all sources; everything in a temp dir).
#  1. verify the review3 pack zip sha256 and its SHA256SUMS after unzip
#  2. base repo = clone of the round-2 artifact bundle (morning_20261110_review2_full_pack, sha256 re-checked) → must contain c194df0
#  3. fetch the review3 INCREMENTAL bundle (c194df0..tip) from the pack; verify tip commit and tree hash against the original repo
#  4. check out the tip with sparse-checkout excluding real_holdings/ (cleaned sources only in the working tree)
#  5. git fsck, then the full test suite in the restored tree
set -u
ZIP=/workspace/morning_20261110_review3_pack/morning_20261110_review3_pack.zip
ZIP_SHA=b6592225bb58baf5a869d453f93cead645185ac7c44db7a8b36e162b4cf86b84
R2PACK=/workspace/morning_20261110_review2_full_pack/content
TIP=3a079d763d615437fdaaafcdf9956a1feaa3f8ef
PY=/workspace/quant-desk/.venv/bin/python
T=$(mktemp -d /tmp/p3_restore.XXXX); echo "TMP=$T"
echo "== 1. review3 pack"; echo "zip sha256: $(sha256sum $ZIP | cut -d' ' -f1) expected $ZIP_SHA"
[ "$(sha256sum $ZIP | cut -d' ' -f1)" = "$ZIP_SHA" ] && echo "ZIP_SHA MATCH" || { echo "ZIP_SHA MISMATCH"; exit 2; }
mkdir $T/pack && (cd $T/pack && $PY -m zipfile -e $ZIP . ) && (cd $T/pack/review3_pack && sha256sum -c --quiet SHA256SUMS && echo "pack SHA256SUMS: ALL OK ($(wc -l < SHA256SUMS) files)") || { echo "pack SHA256SUMS FAILED"; exit 3; }
B3=$T/pack/review3_pack/01_git/review3_incremental_c194df0..tip.bundle
echo "== 2. base from round-2 artifact bundle"
(cd $R2PACK && grep "_full.bundle" SHA256SUMS | sha256sum -c) || { echo "round-2 bundle sha mismatch"; exit 4; }
git clone -q --no-checkout $R2PACK/01_git/sprint_morning-20261110-data-gates_full.bundle $T/repo 2>&1
cd $T/repo || exit 5
git cat-file -e c194df06db9febd04367423198268ed0d2e8270a^{commit} && echo "base contains c194df0: yes"
echo "base refs:"; git for-each-ref --format='%(objectname) %(refname)'
echo "== 3. incremental bundle"
git bundle verify $B3 2>&1
git bundle list-heads $B3
git fetch -q $B3 "sprint/morning-20261110-review3-hardening:refs/heads/review3_restored" 2>&1
R=$(git rev-parse review3_restored); echo "restored tip=$R expected $TIP $([ $R = $TIP ] && echo MATCH || echo MISMATCH)"
RT=$(git rev-parse review3_restored^{tree}); OT=$(git -C /workspace/quant-desk rev-parse $TIP^{tree})
echo "restored tree=$RT original tree=$OT $([ $RT = $OT ] && echo MATCH || echo MISMATCH)"
echo "commit chain c194df0..tip (restored):"; git log --format='%H %an <%ae> %s' c194df06db9febd04367423198268ed0d2e8270a..review3_restored
echo "== 4. sparse checkout without real_holdings/"
git sparse-checkout init --no-cone 2>&1; printf '/*\n!/real_holdings/\n' > .git/info/sparse-checkout
git checkout -q review3_restored 2>&1
echo "HEAD=$(git rev-parse HEAD)"; echo "real_holdings in working tree: $(ls -d real_holdings 2>/dev/null || echo absent)"
echo "files in working tree (excl .git): $(find . -path ./.git -prune -o -type f -print | wc -l)"
echo "== 5. fsck"; git fsck --no-dangling 2>&1; echo "fsck exit=$?"
echo "== 6. full suite in restored tree"
PYTHONDONTWRITEBYTECODE=1 $PY -m pytest tests -q -rA -p no:cacheprovider 2>&1
echo "pytest exit=$?"
echo "== cleanup"; cd /; rm -rf "$T" && echo "removed $T"
