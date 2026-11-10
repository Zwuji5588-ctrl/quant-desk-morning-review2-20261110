# 测试基线对比（aa5a98c → 本分支 e58ed86）

两次全量运行都在 `git archive` 临时副本中执行（`scripts/phase3_archive_pytest.sh`），使用相同的 deselect：
`tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused`、`tests/test_wpo_account_isolation.py::test_wpo_official_db_refused`（正式 DB 相关，未运行）。

| 项目 | aa5a98c（基线） | 本分支 | 差值 |
|---|---|---|---|
| pytest 汇总 | 2 failed, 474 passed, 2 deselected, 3 xfailed | 2 failed, 613 passed, 2 deselected, 3 xfailed | +139 passed |
| 收集到的结果数（-rA 逐项） | 479 | 618 | +139 |
| `tests/test_*.py` 文件数 | 24 | 27 | +3 |
| `def test_` 函数数（grep） | 407 | 442 | +35（参数化后 +139 项） |
| tests/ 下受版本管理的文件 | 29 | 35 | +6（3 测试 + 1 辅助 + 2 夹具） |
| skip/skipif/xfail/importorskip 标记（git grep） | 5 | 5 | **0** |
| 新增测试项 | — | A 37 + B 34 + phase3jk 68 = **139** | |
| 改写的原有测试 | — | **0**（29 个原 tests 文件 sha256 全部一致） | |
| 删除的测试 | — | **0**（基线中有、本分支没有的测试：0） | |
| 同一测试结果变化 | — | **0** | |
| 旧脚本测试（phase3j/3k/e2e/rerun_3j/phase3f） | 5 个文件 | 字节一致，未运行 | 0 |

## 既有失败与 xfail（两边完全相同）
- FAILED `tests/test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline`（与 DEF-H3 修复的预期冲突，见 H3_H01_G01_COMPATIBILITY.md）
- FAILED `tests/test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`（同上）
- XFAIL `test_phase3_acceptance_defects.py::test_x01_brief_lookup_ignores_consistency_status`（DEF-B1）
- XFAIL `test_phase3_acceptance_defects.py::test_x02_hold_tail_truncation_detected`（DEF-H1）
- XFAIL `test_phase3_acceptance_defects.py::test_x03_hold_registry_regenerated_from_scratch_detected`（DEF-H2）

## 未运行
- 2 个正式 DB 测试（deselect）：test_wpr_official_path_refused、test_wpo_official_db_refused。
- phase3j / phase3k / e2e / rerun_3j 旧脚本（会复制或读取正式 DB）。

## 本地 RELEASED 放行路径
- 入口 `hold_state()` 无 `return "RELEASED"`（测试 `test_entry_source_has_no_local_released_path` 断言）；新增测试中无正向 RELEASED 断言。本地 RELEASED 放行路径数：**0**。

证据：`logs/10_full_baseline_aa5a98c.log`、`H3_FULL_REGRESSION.log`、`logs/11_compare_baseline_vs_contract.txt`、`logs/20_invariants.txt`。
