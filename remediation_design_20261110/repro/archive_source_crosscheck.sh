#!/bin/bash
# Cross-check: archived per-file exports (GitHub archive branches) vs git objects of tips reconstructed from archived bundles.
A=/workspace/remediation_design/work/archive_clone; R=/workspace/remediation_design/work/src_repo
echo "remote heads:"; git ls-remote https://github.com/Zwuji5588-ctrl/quant-desk-morning-review2-20261110.git
for spec in "phase3-acceptance-20261110:source_branch_export/files:3b715fe7f9f3c1939c38b0c9a75fef2151188fd9" "phase4-forward-sim-prep-20261110:source_branch_export_phase4/files:6ca412546f2981203323d6e367927a91dc122859" "phase5-phase6-deliverables-20261110:phase5/source_branch_export/files:2d4c19d5dd8895a3173df8a23b713db695516e1f" "phase5-phase6-deliverables-20261110:phase6/source_branch_export/files:14b86f61a379ce206af84d82b2e2f6b445cbd230"; do
 IFS=: read br pre tip <<<"$spec"; ok=0; bad=0
 for f in $(git -C $A ls-tree -r --name-only origin/archive/$br -- $pre); do rel=${f#$pre/}
  a=$(git -C $A show origin/archive/$br:$f | sha256sum | cut -c1-64); b=$(git -C $R show $tip:$rel 2>/dev/null | sha256sum | cut -c1-64)
  if [ "$a" = "$b" ]; then ok=$((ok+1)); else bad=$((bad+1)); echo "  DIFF $rel"; fi; done
 echo "$br export vs bundle tip ${tip:0:7}: identical=$ok differ=$bad"
 for w in /workspace/quant-desk-phase3 /workspace/quant-desk-phase4 /workspace/quant-desk-phase5 /workspace/quant-desk-phase6; do [ "$(git -C $w rev-parse HEAD)" = "$tip" ] && echo "  local worktree $w HEAD=$tip MATCH; dirty files: $(git -C $w status --porcelain | wc -l)"; done
done
echo "formal /workspace/quant-desk HEAD=$(git -C /workspace/quant-desk rev-parse HEAD) branch=$(git -C /workspace/quant-desk branch --show-current) dirty-tracked=$(git -C /workspace/quant-desk status --porcelain -uno | wc -l)"
