# 全量回归逐项比较（W1R2 系统守卫；2 个 deselect：test_wpr_official_path_refused、test_wpo_official_db_refused；重设计的 sanitize 测试**运行**）
- 基线 dc00bb1：`logs/10_full_baseline_dc00bb1.log` —— 878 passed / 2 failed（h01、g01）/ 3 xfailed。
- 修复 tip：`CA_FULL_REGRESSION.log` —— 934 passed / 2 failed（h01、g01）/ 3 xfailed。
- `logs/11_regression_diff.txt`：删除 0；新增 56 全部 PASSED（startup 11、callers 30、availability 12、E4 3）；结果变化 0；xfail 集合一致。
- h01/g01：与基线相同的既有失败（scripts/run_builder_gated.py 与登记 gate 基线字节不同；本轮未改动）。
- 定向绿：`logs/06_green_tip.log` 206 passed / 2 deselected。
