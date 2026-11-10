#!/bin/bash
# 红灯运行：在 git archive 临时副本中运行本包新增测试。只改 /tmp 副本；不碰正式工作区；不打开正式 DB。
# 用法：gbv2_red_runs.sh TESTS_FIRST_REV GREEN_REV
set -u
R1=$1; R2=$2; REPO=/workspace/quant-desk; PY=/workspace/quant-desk/.venv/bin/python
TESTS="tests/test_gbv2_reference_prototype.py tests/test_h01_g01_v2_candidate.py tests/test_wpr_wpo_synthetic_db.py"
one() {  # label rev mutation-python (may be empty)
  local T; T=$(mktemp -d /tmp/gbv2_red.XXXX)
  git -C $REPO archive $2 | tar -x -C $T
  if [ -n "$3" ]; then (cd $T && python3 -c "$3") || { echo "### MUTATION APPLY FAILED: $1"; rm -rf $T; return; }; fi
  echo; echo "################################################################"
  echo "### $1"; echo "### rev=$2 start_utc=$(date -u +%FT%TZ)"
  echo "### reference sha256=$(sha256sum $T/reference/gate_baseline_v2/gbv2_reference.py | cut -c1-64)  account_isolation.py sha256=$(sha256sum $T/src/paper/account_isolation.py | cut -c1-64)"
  (cd $T && GIT_DIR=$REPO/.git PYTHONDONTWRITEBYTECODE=1 $PY -m pytest -q -rfE -p no:cacheprovider $TESTS 2>&1 | grep -E "^(FAILED|ERROR)|passed|failed" | sed -E 's/ - .{200}.*$/ …/'); echo "### end_utc=$(date -u +%FT%TZ)"
  rm -rf $T
}
sub() { echo "import sys; p='$1'; s=open(p).read(); a=$2; b=$3; assert s.count(a)==1, ('anchor', a); open(p,'w').write(s.replace(a,b))"; }
REF=reference/gate_baseline_v2/gbv2_reference.py
one "RED-0 tests-first commit: naive SKELETON reference (passes whenever the registries exist)" $R1 ""
one "RED-M01 reference mutation: no prev_hash link check" $R2 "$(sub $REF "'        if r[\"prev_hash\"] != prev:'" "'        if False:'")"
one "RED-M02 reference mutation: no record-hash recompute" $R2 "$(sub $REF "'        if r[\"hash\"] != _record_hash(r):'" "'        if False:'")"
one "RED-M03 reference mutation: no seq continuity check" $R2 "$(sub $REF "'        if not (_is_int(r[\"seq\"]) and r[\"seq\"] == i):'" "'        if False:'")"
one "RED-M04 reference mutation: accept unknown/missing baseline fields" $R2 "$(sub $REF "'        if set(r) != BASELINE_KEYS:'" "'        if False:'")"
one "RED-M05 reference mutation: accept any status (e.g. ADOPTED)" $R2 "$(sub $REF "'    if r[\"status\"] != STATUS_ALLOWED:'" "'    if False:'")"
one "RED-M06 reference mutation: no strict version sequence" $R2 "$(sub $REF "'    if vs != list(range(1, len(vs) + 1)):'" "'    if False:'")"
one "RED-M07 reference mutation: no pinned v1/v2 commit check" $R2 "$(sub $REF "'    if v in PINNED_VERSIONS and c != PINNED_VERSIONS[v]:'" "'    if False:'")"
one "RED-M08 reference mutation: pinned v2 may be dropped (truncation)" $R2 "$(sub $REF "'        if len(recs) < top:'" "'        if False:'")"
one "RED-M09 reference mutation: previous.record_hash not checked" $R2 "$(sub $REF "'            if prev[\"record_hash\"] != p[\"hash\"]:'" "'            if False:'")"
one "RED-M10 reference mutation: commit content not compared with record sha256" $R2 "$(sub $REF "'            if got != shas[p]:'" "'            if False:'")"
one "RED-M11 reference mutation: v1->v2 allowed-transition table ignored" $R2 "$(sub $REF "'    if v in ALLOWED_TRANSITIONS and changed != sorted(ALLOWED_TRANSITIONS[v]):'" "'    if False:'")"
one "RED-M12 reference mutation: rollback-as-upgrade not detected" $R2 "$(sub $REF "'            if isinstance(q[\"files\"], dict) and isinstance(q[\"er_files\"], dict) and {**q[\"files\"], **q[\"er_files\"]} == shas:'" "'            if False:'")"
one "RED-M13 reference mutation: working tree not compared with latest baseline" $R2 "$(sub $REF "'                if tree[f] != want[f]:'" "'                if False:'")"
one "RED-M14 reference mutation: gate_lock unknown fields/types accepted" $R2 "$(sub $REF "'        if set(r) != keys:'" "'        if False:'")"
one "RED-M15 reference mutation: ER .pth entry not checked" $R2 "$(sub $REF "'            if ef[str(pth)] != pth_sha:'" "'            if False:'")"
one "RED-M16 reference mutation: temp-path guard disabled" $R2 "$(sub $REF "'            _check_temp_path(p, label)'" "'            pass'")"
one "RED-M17 reference mutation: explicit-path whitelist accepts wildcards" $R2 "$(sub $REF "'    return (isinstance(p, str) and bool(p) and not any(c in p for c in \"*?[]\")'" "'    return True or (isinstance(p, str) and bool(p) and not any(c in p for c in \"*?[]\")'")"
one "RED-W01 production-code mutation IN /tmp COPY ONLY: refuse_official_db() made a no-op" $R2 "$(sub src/paper/account_isolation.py "'    refuse_official_db(conn)\n    result'" "'    pass\n    result'")"
one "RED-W02 production-code mutation IN /tmp COPY ONLY: is_official_desk_db() compares unresolved paths" $R2 "$(sub src/paper/account_isolation.py "'        if OFFICIAL_DESK_DB.exists() and resolved == OFFICIAL_DESK_DB.resolve():'" "'        if OFFICIAL_DESK_DB.exists() and Path(path) == OFFICIAL_DESK_DB:'")"
one "RED-W03 production-code mutation IN /tmp COPY ONLY: refusal moved after the first write" $R2 "$(sub src/paper/account_isolation.py "'    refuse_official_db(conn)\n    result'" "'    conn.execute(\"CREATE TABLE IF NOT EXISTS early_write(x)\")\n    refuse_official_db(conn)\n    result'")"
