# 全量回归与逐项对比

两次运行完全相同的命令与 deselect（3 项），均在 `git archive` 临时副本中执行，W1 审计守卫开启（PYTHONPATH=/tmp/w1_guard）：

```
--deselect tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused     # 打开正式库（以往轮次同样排除）
--deselect tests/test_wpo_account_isolation.py::test_wpo_official_db_refused             # 打开正式库（以往轮次同样排除）
--deselect tests/test_path_isolation.py::test_sanitize_index_does_not_touch_official    # 本轮新增排除：读取正式 desk.sqlite 字节（见 PRIOR_BREACH_DISCLOSURE.md）
```

| 运行 | 修订 | 结果 | 日志 |
|---|---|---|---|
| 基线 | 5c8b7eb | 788 passed, 2 failed, 3 xfailed, 3 deselected | logs/10_full_baseline_5c8b7eb.log |
| 修复 | 0301e3f | 834 passed, 4 failed, 3 xfailed, 3 deselected | DEF_W1_FULL_REGRESSION.log |

逐项对比（`tools/w1_compare_runs.py`，输出 logs/11_regression_diff.txt）：
* 基线中存在而修复中消失的测试：**0**（无删除/改名/跳过）。
* 新增 48 个（全部在 tests/test_def_w1_hardlink_protection.py），48 PASSED。
* 同一测试结果变化：**2 个，均为预期的行为变化**：
  * `test_wpr_wpo_synthetic_db.py::test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused` PASSED→FAILED：该测试把“硬链接**不被**拒绝”记录为缺口（注释写明“若将来修复，此测试会变红，提示更新契约”）。修复后硬链接被拒绝，按要求**未修改**该测试。
  * `test_wpr_wpo_synthetic_db.py::test_wprwpo_P2b_attach_under_memory_main_does_not_write` PASSED→FAILED：原断言“:memory: 主库 ATTACH 正式库 → IsolationMigrationBlocked（偶然安全）”；修复后 ATTACH 的正式库被明确识别并抛 OfficialDatabaseForbidden（更强）。断言的“无写、SHA 不变”部分在新测试 D1 中以 OfficialDatabaseForbidden 验证通过。未修改该测试。
* 预先存在的 2 个失败不变：`test_h01_registered_gate_files_unchanged_from_baseline`、`test_g01_registered_gate_files_unchanged_from_baseline`（与 t44ua3 相同，gate 文件基线问题，与本修复无关）。
* xfail 集合相同（3 vs 3），无 XPASS。

与 t44ua3 报告（789 passed）的差异：本轮基线 788 passed，差 1 = 新增排除的 test_sanitize_index_does_not_touch_official。
