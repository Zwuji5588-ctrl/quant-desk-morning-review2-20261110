#!/bin/bash
# 整改设计复现运行器：在 git archive 临时副本中运行复现测试（非生产、只读正式库对象存储）。
# 用法：run_repro.sh <rev> <test_file> [pytest args...]
set -u
REV=$1; TF=$2; shift 2
GD=/workspace/quant-desk/.git; PY=/workspace/quant-desk/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d /tmp/remed_repro.XXXX); echo "TMP=$T REV=$(git --git-dir=$GD rev-parse $REV)"
git --git-dir=$GD archive $REV | tar -x -C $T
mkdir -p $T/design/remediation_20261110/repro && cp "$HERE/$TF" $T/design/remediation_20261110/repro/
echo "test file sha256: $(sha256sum "$HERE/$TF" | cut -c1-64)"
cd $T && env -u GIT_DIR PYTHONDONTWRITEBYTECODE=1 $PY -m pytest -q -rA -p no:cacheprovider "design/remediation_20261110/repro/$TF" "$@"; rc=$?
cd /; rm -rf "$T"; echo "removed $T"; echo "pytest exit=$rc"; exit $rc
