#!/bin/bash
# Phase 3: run pytest in a throw-away `git archive REV` copy, optionally overlaying single files from other revisions.
# usage: phase3_archive_pytest.sh OUTLOG LABEL REV "OVERLAY_REV:PATH ..." -- pytest-args...
# Read-only towards the repository: only `git archive` / `git show`; GIT_DIR points at the shared object store read-only
# (some tests run `git` commands). The temp copy is deleted afterwards. Logged with run_logged.sh (command/start/end/duration/exit).
set -u
out=$1; label=$2; rev=$3; overlays=$4; shift 5
REPO=/workspace/quant-desk; PY=/workspace/quant-desk/.venv/bin/python
RL=$(dirname "$0")/phase3_run_logged.sh
d=$(mktemp -d /tmp/p3_${rev:0:7}.XXXX)
git -C "$REPO" archive "$rev" | tar -x -C "$d"
for o in $overlays; do r=${o%%:*}; p=${o#*:}; git -C "$REPO" show "$r:$p" > "$d/$p"; done
GIT_DIR=$REPO/.git bash "$RL" "$out" "$label | archive=$rev overlays=[$overlays] tmp=$d" "$d" -- "$PY" -m pytest "$@" -p no:cacheprovider
rm -rf "$d"
