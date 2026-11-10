#!/bin/bash
# DEF-W1 复现：RED（修复前生产代码 7ea016c + 最终测试文件覆盖）、GREEN（修复 tip）、全量基线与全量修复（同一 3 项 deselect），均在 W1 审计守卫下运行。
# 用法：在 /workspace/quant-desk-w1 下执行 bash design/def_w1_hardlink_20261110/tools/w1_red_green.sh FIX_TIP
set -u; T=$1; D=$PWD/design/def_w1_hardlink_20261110; G=/tmp/w1_guard
[ -f $G/sitecustomize.py ] || { mkdir -p $G; cp $D/tools/w1_guard_sitecustomize.py $G/sitecustomize.py; }
DES="--deselect tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused --deselect tests/test_wpo_account_isolation.py::test_wpo_official_db_refused --deselect tests/test_path_isolation.py::test_sanitize_index_does_not_touch_official"
W1_GUARD_LOG=$D/logs/guard_events_red.log PYTHONPATH=$G bash scripts/phase3_archive_pytest.sh $D/logs/02_red_prefix.log "DEF-W1 RED" 7ea016c7f0193f1a6e0fa7bfc49921cefbc0df9f "$T:tests/test_def_w1_hardlink_protection.py" -- -rA -q tests/test_def_w1_hardlink_protection.py
W1_GUARD_LOG=$D/logs/guard_events_green.log PYTHONPATH=$G bash scripts/phase3_archive_pytest.sh $D/logs/03_green_fix.log "DEF-W1 GREEN" $T "" -- -rA -q tests/test_def_w1_hardlink_protection.py tests/test_wpr_wpo_synthetic_db.py tests/test_wpo_account_isolation.py tests/test_wpr_multiacct_partial_stress.py --deselect tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused --deselect tests/test_wpo_account_isolation.py::test_wpo_official_db_refused
W1_GUARD_LOG=$D/logs/guard_events_full_baseline.log PYTHONPATH=$G bash scripts/phase3_archive_pytest.sh $D/logs/10_full_baseline_5c8b7eb.log "DEF-W1 FULL baseline" 5c8b7eb7ffa89933491b78105b99556603f33c1e "" -- -rA -q tests $DES
W1_GUARD_LOG=$D/logs/guard_events_full_fix.log PYTHONPATH=$G bash scripts/phase3_archive_pytest.sh $D/DEF_W1_FULL_REGRESSION.log "DEF-W1 FULL fix" $T "" -- -rA -q tests $DES
/workspace/quant-desk/.venv/bin/python $D/tools/w1_compare_runs.py $D/logs/10_full_baseline_5c8b7eb.log $D/DEF_W1_FULL_REGRESSION.log
