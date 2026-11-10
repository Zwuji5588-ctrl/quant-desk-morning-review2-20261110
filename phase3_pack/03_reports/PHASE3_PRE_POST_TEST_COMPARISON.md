# 第三阶段：修复前 / 修复后测试逐项对照

**不同分支、不同提交的结果分开列，不混合。** 所有运行都在一次性 `git archive <提交>` 副本里进行（`scripts/phase3_archive_pytest.sh`）；原始日志在 `evidence/`。

## 1. 汇总（按提交）
| 被测代码 | 测试集 | 结果 | 退出码 | 日志 |
|---|---|---|---|---|
| c194df0（修复前） | 原 42 项（3f9b466） | 31 failed / 11 passed | 1 | wp31_original42_tests_on_c194df0_code_red.txt |
| c194df0 | 绿灯阶段新增 p1t09/p1t10 | 2 failed | 1 | wp31_green_added_p1t09_p1t10_on_c194df0_code.txt |
| 3a079d7（被审计 tip） | 原 42 项（原版文件 + 原版辅助） | 42 passed | 0 | wp31_original42_with_original_review2_helpers_on_tip_code.txt |
| 3a079d7 | tip 版 44 + 4 | 48 passed | 0 | wp31_tip_review3_tests_on_tip.txt |
| 3a079d7 | 全量 tests/ | **373 passed** | 0 | wp33_full_suite_review3_tip_3a079d7.txt |
| 3a079d7 | 第三阶段 25 项（--runxfail） | **22 failed / 3 passed**（3 个通过的是正向对照） | 1 | wp35_FINAL_defect_tests_all25_on_3a079d7_code_runxfail.txt |
| 3a079d7（恢复副本） | 全量 tests/ | 373 passed | 0 | wp34_independent_restore_review3_pack.txt |
| ad868a3（第三阶段修复 1） | 全量 | 389 passed, 3 xfailed | 0 | wp33_full_suite_acceptance_HEAD.txt |
| **2ecb19e（验收分支最终代码）** | 全量 tests/ | **395 passed, 3 xfailed** | 0 | wp35_FINAL_full_suite_on_2ecb19e.txt |
| 2ecb19e | 原 42 项（原版文件 + 原版辅助） | 42 passed | 0 | wp35_FINAL_original42_3f9b466_on_2ecb19e.txt |
| 2ecb19e | 第二轮 / 第一轮回归 | 82 passed | 0 | wp35_FINAL_regression_review2_round1_on_2ecb19e.txt |
| 2ecb19e | DSR 0.95 / HOLD / 闸门（与第三轮相同选择） | 7 passed | 0 | wp35_FINAL_dsr_hold_guard_on_2ecb19e.txt |

395 = 第三轮的 373 + 第三阶段 22 项（25 项减去 3 个 strict xfail）。3 xfailed 是还没修的缺陷 DEF-B1/H1/H2，用 strict 标记：一旦它们变成通过，全量测试会变红，所以标记不能掩盖变化。

## 2. 专项（最终代码 2ecb19e）
| 项 | 选择 | 结果 | 日志 |
|---|---|---|---|
| P0-A | p0a + r01 | 6 passed | wp35_FINAL_targeted_p0a_on_2ecb19e.txt |
| P0-B | p0b + m01 + x01 | 6 passed, 1 xfailed（DEF-B1） | wp35_FINAL_targeted_p0b_on_2ecb19e.txt |
| P1-T | p1t + a01..a12（精确选择） | 24 passed | wp35_FINAL_targeted_p1t_precise_on_2ecb19e.txt（`-k "p1t or a0 or a1"` 这一版会顺带匹配到 p0a，29 项，也保留了） |
| P1-H | p1h + x02 + x03 | 9 passed, 2 xfailed（DEF-H1/H2） | wp35_FINAL_targeted_p1h_on_2ecb19e.txt |
| P1-F | p1f + f01..f09 + m02..m04 | 25 passed | wp35_FINAL_targeted_p1f_on_2ecb19e.txt |

## 3. 第三阶段 25 项逐项（红 → 绿）
| 测试 | 类型 | 首次红灯 16f41b3 × 3a079d7 | 全部 25 项 × 3a079d7 代码 | 修复提交 ad868a3 | 最终 2ecb19e 全量 |
|---|---|---|---|---|---|
| `a01_integer_close_with_date_not_consistent` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a02_integer_crypto_close_not_consistent` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a03_lowercase_symbol_price_not_consistent` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a04_trading_pair_symbol_price_not_consistent` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a05_fullwidth_digits_not_consistent` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a06_unrecognised_asset_with_price_word_not_verified` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `a07_controls_still_consistent` | 对照（正向） | FAILED | FAILED | PASSED | PASSED |
| `a08_trading_pair_wrong_close_is_inconsistent` | 缺陷 | —（后加） | FAILED | —（后加） | PASSED |
| `a09_fullwidth_symbol_letters_bind` | 缺陷 | —（后加） | FAILED | —（后加） | PASSED |
| `a10_integer_on_line_without_symbol_not_verified` | 缺陷 | —（后加） | FAILED | —（后加） | PASSED |
| `a11_integer_statistics_and_counts_after_equals_are_not_prices` | 对照（正向） | —（后加） | PASSED | —（后加） | PASSED |
| `a12_integer_close_followed_by_punctuation_not_consistent` | 缺陷 | —（后加） | FAILED | —（后加） | PASSED |
| `f01_filled_status_without_fill_events_is_conflict` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f02_overfill_is_conflict` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f03_non_positive_fill_qty_is_conflict` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f04_duplicate_order_id_is_conflict` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f05_order_without_id_not_verified` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f06_status_lags_fill_events_not_verified` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f07_controls_partial_then_cancel_and_normal_fills_verified` | 对照（正向） | PASSED | PASSED | PASSED | PASSED |
| `f08_brief_reports_fill_quantity_separately` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `f09_events_without_id_do_not_produce_a_false_conflict` | 对照（正向） | —（后加） | PASSED | —（后加） | PASSED |
| `r01_save_brief_checker_code_not_taken_from_root` | 缺陷 | FAILED | FAILED | PASSED | PASSED |
| `x01_brief_lookup_ignores_consistency_status` | 未修复（strict xfail） | FAILED | FAILED | FAILED | XFAIL |
| `x02_hold_tail_truncation_detected` | 未修复（strict xfail） | FAILED | FAILED | FAILED | XFAIL |
| `x03_hold_registry_regenerated_from_scratch_detected` | 未修复（strict xfail） | FAILED | FAILED | FAILED | XFAIL |

a08–a11、f09 是第 1 轮第三阶段变异之后为杀死存活变异补的测试，不在首次红灯运行里；在 3a079d7 代码上，a08/a09/a10 失败（说明它们测的是缺陷），a11/f09 是正向对照，通过。a12 是 DEF-T5 的测试：在 9e2c15b（只有测试、还没修）上失败，修复后通过（wp33_DEF-T5_a12_RED/GREEN）。a07 在 3a079d7 上失败，是因为其中“spy 小写”那个对照被判成 NOT_VERIFIED（同一个 DEF-T2；方向是保守的，但仍是缺陷）。

## 4. 原 42 项逐项
见 `PHASE3_WP31_42_TEST_RETENTION_PROOF.md` §3（42 行：修复前 / 原版跑 tip / tip 版跑 tip / AST / assert 数）。

## 5. 变异测试
| 被测代码 | 变异集 | 结果 | 日志 |
|---|---|---|---|
| 3a079d7（第三轮自己的结果） | Q01–Q36 | 35/36 杀死（Q21 等价） | reports/morning_20261110/evidence/review3/mutation_round2.txt（原证据，没有改动） |
| ad868a3 | Q01–Q36（原脚本不改） | 35/36（Q21） | wp33_mutation_review3_36_on_acceptance_HEAD.txt |
| ad868a3 | P01–P18（第三阶段） | 12/18；存活 P02/P04/P05/P07/P08/P15 | wp33_mutation_phase3_18_on_acceptance_HEAD.txt |
| 692a287（补杀测试后） | P01–P18 | 17/18；存活 P07（原因：“= 55，”后面的逗号把整数排除了 → 由此发现 DEF-T5） | wp33_mutation_phase3_18_round2_on_692a287.txt |
| **2ecb19e** | Q01–Q36 | **35/36**（Q21 等价） | wp35_FINAL_mutation_review3_36_on_2ecb19e.txt |
| **2ecb19e** | P01–P18 | **18/18** | wp35_FINAL_mutation_phase3_18_round3_on_2ecb19e.txt |

还有两份作废日志如实保留：`wp33_mutation_review3_36_on_acceptance_HEAD_attempt1_FAILED_env_error.txt`（环境里 `GIT_DIR=` 被设成空串，git archive 失败，没有产生任何结果）和 `wp33_mutation_phase3_18_attempt1_ABORTED_by_operator.txt`（与另一个任务并发运行，被我中止，结果作废）。

## 6. 真实晨报回放（只读正式文件副本）
| 被测代码 | 状态 | 冲突 / 未验证 / 警告 / 价格声明 | 正式源文件不变 |
|---|---|---|---|
| 3a079d7（第三轮原证据） | INCONSISTENT | 6 / 14 / 2 / 17 | true |
| ad868a3 | INCONSISTENT | 6 / 14 / 2 / 17 | true |
| 2ecb19e | INCONSISTENT | 6 / 14 / 2 / 17 | true |
三次的结论条目完全一致；唯一差别是 banner 引用的原文片段经过 NFKC，全角标点变成了半角（例如“（”→“(”）。
