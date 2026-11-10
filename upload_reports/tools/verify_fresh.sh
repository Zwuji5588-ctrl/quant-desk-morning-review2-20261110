#!/bin/bash
# 推送后 fresh clone 核验：HEAD、文件数、ARCHIVE_SHA256SUMS、来源映射、工作树、私有性、敏感扫描
# 用法: verify_fresh.sh <label>
set -uo pipefail
U=/workspace/phase3_6/github_upload; L=$1; OUT=$U/post_verify_$L; rm -rf $OUT $U/fresh_$L; mkdir -p $OUT
R=Zwuji5588-ctrl/quant-desk-morning-review2-20261110
S=$OUT/SUMMARY.txt; echo "fresh clone verification ($L) $(TZ=Asia/Shanghai date '+%F %T %Z')" > $S
gh api repos/$R --jq '"repo private=\(.private) visibility=\(.visibility) default_branch=\(.default_branch)"' >> $S
gh api repos/$R/branches --jq '.[]|"remote_branch \(.name) \(.commit.sha)"' >> $S
for pair in "b1 archive/phase3-acceptance-20261110 3b715fe7f9f3c1939c38b0c9a75fef2151188fd9" "b2 archive/phase4-forward-sim-prep-20261110 6ca412546f2981203323d6e367927a91dc122859" "b3 archive/phase5-phase6-deliverables-20261110 2d4c19d5dd8895a3173df8a23b713db695516e1f,14b86f61a379ce206af84d82b2e2f6b445cbd230"; do
  set -- $pair; b=$1; br=$2; tips=$3; D=$U/fresh_$L/$b
  gh repo clone $R $D -- -q --single-branch --branch $br 2>>$S
  cd $D; echo "== $br" >> $S
  echo "HEAD $(git rev-parse HEAD)  ls-remote $(git ls-remote origin refs/heads/$br | cut -f1)  commits_on_branch=$(git rev-list --count HEAD)" >> $S
  echo "tracked_files $(git ls-files | wc -l)" >> $S
  git ls-files | grep -v '^upload_reports/' | grep -vx 'ARCHIVE_SHA256SUMS' | sort > /tmp/lsf; awk '{print $2}' ARCHIVE_SHA256SUMS | sort > /tmp/sumf
  echo "files_vs_ARCHIVE_SHA256SUMS: tracked(excl upload_reports, sums)=$(wc -l </tmp/lsf) listed=$(wc -l </tmp/sumf) diff_lines=$(diff /tmp/lsf /tmp/sumf | grep -c '^[<>]')" >> $S
  sha256sum -c ARCHIVE_SHA256SUMS > $OUT/${b}_archive_sha256_check.txt 2>&1; echo "ARCHIVE_SHA256SUMS: OK=$(grep -c ': OK$' $OUT/${b}_archive_sha256_check.txt) FAILED=$(grep -c ': FAILED' $OUT/${b}_archive_sha256_check.txt)" >> $S
  pk=$( [ $b = b1 ] && echo phase3_pack || echo phase3_6_pack_20261110 )
  (cd $pk && sha256sum -c SHA256SUMS 2>&1) > $OUT/${b}_pack_sha256_check.txt; echo "pack SHA256SUMS: OK=$(grep -c ': OK$' $OUT/${b}_pack_sha256_check.txt) FAILED(含本分支缺省)=$(grep -c ': FAILED' $OUT/${b}_pack_sha256_check.txt) missing=$(grep -c 'No such file' $OUT/${b}_pack_sha256_check.txt)" >> $S
  if [ -d upload_reports ]; then sha256sum -c upload_reports/UPLOAD_REPORTS_SHA256SUMS > $OUT/${b}_reports_sha256_check.txt 2>&1; echo "upload_reports SHA256SUMS: OK=$(grep -c ': OK$' $OUT/${b}_reports_sha256_check.txt) FAILED=$(grep -c ': FAILED' $OUT/${b}_reports_sha256_check.txt)" >> $S; fi
  for t in ${tips//,/ }; do echo "source_tip $t in MANIFEST: $(grep -c $t MANIFEST.md)  bundle list-heads: $(for x in $(git ls-files '*.bundle'); do git bundle list-heads $x; done | grep -c $t)" >> $S; done
  echo "commit msg source line: $(git log -1 --format=%B $(git rev-list --max-parents=0 HEAD) | grep '^source:')" >> $S
  echo "worktree_clean: $( [ -z "$(git status --porcelain)" ] && echo yes || echo NO)" >> $S
  $U/scan_tree.sh $D $OUT/${b}_post_scan.txt; echo "post scan: $(grep -E 'no leaks|leaks found' $OUT/${b}_post_scan.txt) | path hits: $(sed -n '/\[2\]/,/路径扫描结束/p' $OUT/${b}_post_scan.txt | grep -v '==\|结束' | tr '\n' ' ')" >> $S
  cd $U
done
cat $S
