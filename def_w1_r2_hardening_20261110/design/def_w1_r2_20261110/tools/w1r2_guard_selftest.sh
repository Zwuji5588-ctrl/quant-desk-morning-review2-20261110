#!/bin/bash
# usage: w1r2_guard_selftest.sh GUARD_DIR LOG
G=$1; LOG=$2; W=$(mktemp -d /tmp/w1r2_guard_selftest.XXXX); D=$(dirname "$0")
/workspace/quant-desk/.venv/bin/python -c "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute('create table t(x)');c.commit();c.close()" $W/synthetic_official.sqlite
mkdir $W/elsewhere; ln $W/synthetic_official.sqlite $W/elsewhere/hardlink.sqlite; ln -s $W/synthetic_official.sqlite $W/sym.sqlite; echo hi > $W/other.txt
exec 3<$W/synthetic_official.sqlite
W1R2_GUARD_LOG=$LOG W1R2_GUARD_PROTECT_EXTRA=$W/synthetic_official.sqlite PYTHONPATH=$G /workspace/quant-desk/.venv/bin/python $D/w1r2_guard_selftest.py $W/synthetic_official.sqlite $W/elsewhere/hardlink.sqlite $W/sym.sqlite $W/other.txt $W
exec 3<&-; rm -rf $W
