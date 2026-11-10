#!/bin/bash
REPO=https://github.com/Zwuji5588-ctrl/quant-desk-morning-review2-20261110.git
echo "## baseline verify $(date -u +%FT%TZ)"
echo "### visibility: $(gh repo view Zwuji5588-ctrl/quant-desk-morning-review2-20261110 --json isPrivate,visibility)"
git ls-remote $REPO | tee ls_remote_before.txt
G=/workspace/quant-desk/.git
check() { # localbranch expected_local archivebranch expected_archive prefix paths...
  lb=$1; el=$2; ab=$3; ea=$4; pre=$5; shift 5
  lt=$(git --git-dir=$G rev-parse $lb); at=$(git ls-remote $REPO refs/heads/$ab | cut -f1)
  echo "### $lb local=$lt expected=$el $([ $lt = $el ] && echo MATCH || echo MISMATCH)"
  echo "### $ab remote=$at expected=$ea $([ "$at" = $ea ] && echo MATCH || echo MISMATCH)"
  T=$(mktemp -d /tmp/gbv2_v.XXXX); git clone -q --single-branch -b $ab $REPO $T/c
  echo "clone HEAD=$(git -C $T/c rev-parse HEAD) parents=$(($(git -C $T/c rev-list --parents -n1 HEAD | wc -w)-1)) files=$(git -C $T/c ls-files | wc -l)"
  (cd $T/c && sha256sum -c --quiet ARCHIVE_SHA256SUMS && echo "ARCHIVE_SHA256SUMS OK ($(wc -l < ARCHIVE_SHA256SUMS))")
  ok=0; bad=0
  for f in $(git --git-dir=$G ls-tree -r --name-only $el -- "$@"); do
    a=$(git --git-dir=$G show $el:$f | sha256sum | cut -c1-64); b=$(sha256sum "$T/c/$pre/$f" 2>/dev/null | cut -c1-64)
    [ "$a" = "$b" ] && ok=$((ok+1)) || { bad=$((bad+1)); echo "DIFF $f"; }
  done; echo "per-file local tip vs archive: match $ok / mismatch $bad"; rm -rf $T
}
check sprint/def-h3-fail-closed-20261110 aa5a98c331fa413487ef0ff0f4fef736ded00564 archive/def-h3-fix-20261110 1e25f78c4f45e4a7fa253381f92cabf986e792e0 def_h3_fix_20261110 design/def_h3_20261110 scripts/run_builder_gated.py tests/test_def_h3_hold_chain_fail_closed.py
check sprint/def-h3-test-contract-20261110 61b014be78166d23f6c4680a7d81c37a5d40cde8 archive/def-h3-test-contract-20261110 88d261802f13b1722b5590a95ad2b52cf9a9d485 def_h3_test_contract_20261110 design/def_h3_test_contract_20261110 tests/test_h3_contract_A_approved_exception.py tests/test_h3_contract_B_gate_baseline_v2.py tests/test_h3_phase3jk_negative_recontract.py tests/h3_contract_support.py tests/fixtures_h3_contract
