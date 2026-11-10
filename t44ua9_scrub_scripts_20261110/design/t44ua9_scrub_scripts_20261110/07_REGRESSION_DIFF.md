# 07 全量回归与差异

命令（guard：PYTHONPATH=/tmp/w1r2_guard，W1R2_GUARD_LOG=/workspace/t44ua9/logs/guard_full_dfc3ebe.log；git-archive 临时副本）：
`bash scripts/phase3_archive_pytest.sh … dfc3ebe "" -- -rA -q tests --deselect tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused --deselect tests/test_wpo_account_isolation.py::test_wpo_official_db_refused`
（2 个 deselect 是会访问正式库的测试，与历轮一致。）

| 运行 | 结果 |
|---|---|
| 基线 t44ua8 tip db4bf69（`/workspace/t44ua8/logs/full_tip_db4bf69.log`） | 1035 passed / 2 failed（h01、g01）/ 3 xfailed |
| 本轮 dfc3ebe（`logs/full_tip_dfc3ebe.log`，2026-11-10 20:44:13–20:45:20 UTC+8，67 秒） | **1078 passed / 2 failed（h01、g01）/ 3 xfailed** |

逐项对比（`logs/regression_diff_db4bf69_vs_dfc3ebe.txt`，tools/compare_runs.py）：
- 基线中有、本轮缺失：0；同名测试结果变化：0；xfail 集合相同（3 vs 3）。
- 新增 43 项，全部 PASSED，全部来自 tests/test_t44ua9_scripts_sim_db.py。
- guard 日志未产生（guard 只在事件发生时写日志 → 0 次正式库访问事件）。

源码差异（8ff85d2..dfc3ebe）：3 个脚本 + 1 个新测试 + 文档清理 + 删除 6 个追踪压缩包；**tests/ 下原有文件 0 改动，src/ 0 改动**。
dfc3ebe 之后的提交只增加 design/t44ua9_scrub_scripts_20261110/ 文档。
