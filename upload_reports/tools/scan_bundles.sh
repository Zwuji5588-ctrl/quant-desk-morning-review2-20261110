#!/bin/bash
# 扫描增量 bundle 中的对象：对象清单（来自 bundle 自身的 pack 索引）、路径检查、导出 blob 后 gitleaks + 正则
set -uo pipefail
U=/workspace/phase3_6/github_upload; OUT=$U/scan_bundles; rm -rf $OUT; mkdir -p $OUT
for bf in ${ONLY:-$(find $U/stage -name "*.bundle" | sort)}; do
  n=$(echo $bf | sed "s#$U/stage/##; s#/#__#g"); W=$(mktemp -d); git init -q --bare $W/r
  # bundle = 头部 + 空行 + packfile
  python3 - "$bf" "$W/pack.pack" <<'PY'
import sys; d=open(sys.argv[1],'rb').read(); i=d.index(b'\n\n')+2; open(sys.argv[2],'wb').write(d[i:])
PY
  { echo "== $bf"; echo "sha256 $(sha256sum $bf | cut -d' ' -f1)"; git bundle list-heads $bf; } > $OUT/$n.txt
  if git -C $W/r index-pack --stdin < $W/pack.pack > /dev/null 2>$W/err; then
    echo "index-pack: ok (pack 非 thin，可独立列出对象)" >> $OUT/$n.txt
  else
    echo "index-pack(无 fix-thin) 失败：$(head -1 $W/err) —— 改用 --fix-thin 需基点对象，故以来源仓库 rev-list 对象清单作对照" >> $OUT/$n.txt
    git -C $W/r index-pack --stdin --fix-thin < $W/pack.pack > /dev/null 2>>$W/err || true
  fi
  idx=$(ls $W/r/objects/pack/*.idx 2>/dev/null | head -1)
  tip=$(git bundle list-heads $bf | awk '{print $1}'); base=3a079d763d615437fdaaafcdf9956a1feaa3f8ef
  git -C /workspace/quant-desk rev-list --objects $base..$tip > $W/revlist.txt
  echo "rev-list --objects base..tip 对象数: $(wc -l < $W/revlist.txt)" >> $OUT/$n.txt
  if [ -n "$idx" ]; then git verify-pack -v $idx | awk '$2~/^(commit|tree|blob|tag)$/{print $1,$2}' | sort > $W/packobjs.txt; echo "bundle pack 内对象数: $(wc -l < $W/packobjs.txt)（按类型：$(awk '{print $2}' $W/packobjs.txt | sort | uniq -c | tr '\n' ' ')）" >> $OUT/$n.txt
     comm -23 <(awk '{print $1}' $W/packobjs.txt) <(awk '{print $1}' $W/revlist.txt | sort) > $W/extra.txt; echo "bundle 中但不在 rev-list base..tip 的对象数: $(wc -l < $W/extra.txt)" >> $OUT/$n.txt; fi
  echo "-- blob 路径（rev-list）:" >> $OUT/$n.txt
  mkdir -p $W/blobs
  git -C /workspace/quant-desk cat-file --batch-check='%(objectname) %(objecttype)' < <(awk '{print $1}' $W/revlist.txt) | awk '$2=="blob"{print $1}' > $W/blobids
  grep -Ff $W/blobids $W/revlist.txt | awk '{print $2}' | sort -u > $W/blobpaths.txt; cat $W/blobpaths.txt >> $OUT/$n.txt
  bad=$(grep -Ei 'real_holdings|\.sqlite|\.db$|-wal$|-shm$|\.zip$|\.bundle$|\.pem$|\.key$|id_rsa|\.env$|snapshot\.json|credential|secret' $W/blobpaths.txt || true)
  echo "-- 敏感路径命中: ${bad:-无}" >> $OUT/$n.txt
  while read id; do git -C /workspace/quant-desk cat-file blob $id > $W/blobs/$id; done < $W/blobids
  /tmp/gitleaks/gitleaks dir $W/blobs --no-banner >> $OUT/$n.txt 2>&1; echo "gitleaks rc=$?" >> $OUT/$n.txt
  echo "-- 树对象中出现的条目名含 real_holdings（仅名称，不含内容）:" >> $OUT/$n.txt
  git -C /workspace/quant-desk cat-file --batch-check='%(objectname) %(objecttype)' < <(awk '{print $1}' $W/revlist.txt) | awk '$2=="tree"{print $1}' | while read t; do git -C /workspace/quant-desk ls-tree $t | grep -i real_holdings; done | sort -u >> $OUT/$n.txt
  rm -rf $W
done
ls $OUT
