#!/bin/bash
# usage: formal_check.sh LABEL OUT   -- metadata-only formal check; desk.sqlite/-wal/-shm never opened; no content-hash snapshot
LABEL=$1; OUT=$2; W=/workspace/t44ua8/work; R1=/workspace/def_w1_r2/work; REF=/workspace/t44ua6/work
cd /workspace/quant-desk && { echo "# t44ua8 formal $LABEL (metadata + non-DB file hashes; DB never opened; no content-hash snapshot)  time_utc=$(date -u +%FT%TZ)"
echo "HEAD $(git rev-parse HEAD) branch $(git rev-parse --abbrev-ref HEAD)"
sha256sum -c --quiet $R1/formal_modified_sha_before.txt && echo "20 modified files: ALL OK"
sha256sum -c --quiet $R1/formal_ledgers_sha256_reference.txt && echo "32 ledgers: ALL OK"
sha256sum -c --quiet $R1/formal_registries_before.txt && echo "registries (hold/gate/ER): ALL OK"
git status --porcelain | cmp -s - $R1/formal_porcelain_before.txt && echo "porcelain identical (96)"
for f in db/desk.sqlite db/desk.sqlite-wal db/desk.sqlite-shm; do stat -c "%n dev=%d ino=%i nlink=%h size=%s mtime=%y ctime=%z" $f; done > $W/formal_db_stat_$LABEL.txt
cmp -s $W/formal_db_stat_$LABEL.txt $REF/formal_db_stat_before.txt && echo "db stat identical to t44ua6 baseline (dev/ino/nlink/size/mtime/ctime)"
ls -la --time-style=full-iso db/ | cmp -s - $REF/formal_db_dir_before.txt && echo "db/ listing identical to t44ua6 baseline"
echo "HOLD last state: $(tail -1 reports/phase3k/hold_registry.jsonl | /workspace/quant-desk/.venv/bin/python -c 'import json,sys;print(json.loads(sys.stdin.read())["state"])')"
} > $OUT 2>&1; cat $OUT
