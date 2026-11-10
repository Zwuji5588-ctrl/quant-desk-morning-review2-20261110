# 第三阶段 WP3-1：原 42 项修复前测试保留性证明

- 审计对象：`sprint/morning-20261110-review3-hardening`，tip `3a079d763d615437fdaaafcdf9956a1feaa3f8ef`（开工时核对一致，见 `evidence/wp30_baseline_and_worktree.txt`）。
- 审计分支：`sprint/morning-20261110-phase3-acceptance`（从 3a079d7 新建，工作树 `/workspace/quant-desk-phase3`）。原分支没有任何改动。
- 方法：只读的 `git show` / `git archive`；AST 逐函数比较（`scripts/phase3_test_retention_ast.py`）；每次测试运行都在一次性 `git archive` 临时副本里进行（`scripts/phase3_archive_pytest.sh`），日志包含命令、开始/结束时间、时长、退出码，未经过滤。
- **结论：PASS。** 原 42 项测试都还在：没有被删除、跳过、标记 xfail 或放宽。其中 41 项的 AST 与原版完全相同；1 项（p0a03）只是在攻击用环境变量里多加了 `QD_NOW_UTC`，属于加严，断言没有变化。原版 42 项**原封不动**地跑修复后代码：42/42 通过；连同原版第二轮辅助模块一起跑，也是 42/42 通过。

## 1. 测试数量随提交变化（`evidence/wp31_collection_and_skip_scan.txt`）
| 提交 | test_morning1110_review3.py | test_morning1110_review3_mutation_gaps.py | test_morning1110_review2.py |
|---|---|---|---|
| c194df0（基线） | 0 | 0 | 28 |
| 3f9b466（PATCH 1/5，测试先行） | **42** | 0 | 28 |
| a927cea（PATCH 2/5，修复） | **44** = 42 + p1t09 + p1t10 | 0 | 28（3 处适配，见 §4） |
| b703d39（PATCH 3/5） | 44 | 0（空文件） | 28 |
| 14f573a（PATCH 4/5） | 44 | **4**（m01–m04） | 28 |
| 3a079d7（PATCH 5/5，文档） | 44 | 4 | 28 |

- **44 比 42 多出的两项**（AST 证明只有这两项是新增的：`new_only_tests`）：
  - `test_p1t09_close_statement_for_unrecognised_asset_not_verified`：“标普500 收盘 2026-11-09 = 752.69”这类无法识别资产的收盘声明，必须是 NOT_VERIFIED 且没有 problems。
  - `test_p1t10_labelled_statistics_are_not_prices_but_prices_still_checked`：符号旁边的“夏普/DSR”统计量不算价格，结果是 CONSISTENT；同一行里的错误收盘价（999.99）仍然必须是 INCONSISTENT。
  - 两项都在绿灯阶段加入，**不在红灯运行里**；docstring 里写明了 "Added in the green phase"。在修复前代码上跑这两项都失败（`evidence/wp31_green_added_p1t09_p1t10_on_c194df0_code.txt`：2 failed，退出码 1），说明它们测的是新行为，不是凑数。
- **48 = 44 + 4**：m01–m04 是 14f573a 为杀死变异 Q09/Q30/Q33/Q34 加的补充测试，在另一个文件里。

## 2. 运行证据
| 日志 | 内容 | 结果 | 退出码 |
|---|---|---|---|
| `wp31_original42_tests_on_c194df0_code_red.txt` | 原版 42 项 × 修复前代码 c194df0（独立复现红灯） | 31 failed, 11 passed | 1 |
| `wp31_original42_tests_3f9b466_on_tip_code.txt` | 原版 42 项（3f9b466 文件不改）× tip 代码 | **42 passed** | 0 |
| `wp31_original42_with_original_review2_helpers_on_tip_code.txt` | 原版 42 项 + 原版第二轮辅助模块 × tip 代码 | **42 passed** | 0 |
| `wp31_tip_review3_tests_on_tip.txt` | tip 版 44 + 4 × tip 代码 | 48 passed | 0 |
| `wp31_green_added_p1t09_p1t10_on_c194df0_code.txt` | 新增 2 项 × 修复前代码 | 2 failed | 1 |
| `wp31_original_review2_tests_c194df0_on_tip_code.txt` | 第二轮原版 28 项（未适配）× tip 代码 | 6 failed, 22 passed | 1（原因见 §4） |
| `wp31_b11_original_body_on_tip_code.txt` | b11 用原正文 × tip | 1 failed（NOT_VERIFIED：价格未写日期） | 1 |

红灯的 31 失败 / 11 通过与第三轮报告的数字一致（独立复现）。11 个红灯时就通过的测试与第三轮报告列的完全相同：p0a03、p0a04、p0a05、p0b02、p0b04、p1t04、p1t05、p1t08、p1h01、p1h09、p1f13。

## 3. 42 项逐项对照（AST：`evidence/wp31_ast_review3_3f9b466_vs_tip.json`）
| # | 测试（3f9b466 原版） | 修复前代码 c194df0 | 原版跑 tip 代码 | tip 版跑 tip 代码 | AST 函数体与原版相同 | assert 数 原/现 | 删除的 assert | 装饰器/skip/xfail |
|---|---|---|---|---|---|---|---|---|
| 1 | `p0a01_cli_rejects_now_argument_nothing_saved` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 2 | `p0a02_no_time_override_surface_in_source_or_help` | FAILED | PASSED | PASSED | 是 | 4/4 | 0 | 无 |
| 3 | `p0a03_stale_at_real_clock_never_consistent_even_with_past_time_attempt` | PASSED | PASSED | PASSED | 否（见下） | 6/6 | 0 | 无 |
| 4 | `p0a04_positive_control_same_brief_consistent_only_when_clock_injected_` | PASSED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 5 | `p0a05_failure_keeps_original_body_under_not_verified_banner_subprocess` | PASSED | PASSED | PASSED | 是 | 4/4 | 0 | 无 |
| 6 | `p0b01_nasdaq_prose_date_mismatch_only_is_not_verified_save_brief` | FAILED | PASSED | PASSED | 是 | 3/3 | 0 | 无 |
| 7 | `p0b02_positive_control_matching_nasdaq_prose_date_consistent` | PASSED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 8 | `p0b03_morning_brief_nasdaq_prose_mismatch_only_not_ok` | FAILED | PASSED | PASSED | 是 | 3/3 | 0 | 无 |
| 9 | `p0b04_morning_brief_positive_control_matching_nasdaq_prose_ok` | PASSED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 10 | `p0b05_status_three_states_warning_only_is_not_verified` | FAILED | PASSED | PASSED | 是 | 4/4 | 0 | 无 |
| 11 | `p1t01_correct_facts_wrong_prose_price` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 12 | `p1t02_correct_facts_stale_history_as_latest_close` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 13 | `p1t02b_waiting_data_history_written_as_latest_close` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 14 | `p1t03_correct_facts_wrong_date` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 15 | `p1t04_correct_facts_unlabelled_intraday` | PASSED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 16 | `p1t04b_intraday_labelled_but_no_fetch_time` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 17 | `p1t05_positive_control_fully_correct_prose_and_facts` | PASSED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 18 | `p1t06_unbound_or_dateless_price_is_not_verified` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 19 | `p1t07_morning_brief_visible_text_checked_not_only_facts_block` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 20 | `p1t08_morning_brief_machine_text_passes_free_text_scan` | PASSED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 21 | `p1h01_intact_chain_verified` | PASSED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 22 | `p1h02_tampered_middle_line` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 23 | `p1h03_tampered_last_line` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 24 | `p1h04_deleted_middle_and_first_record` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 25 | `p1h05_invalid_prev_hash_even_with_valid_own_hash` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 26 | `p1h06_missing_empty_corrupt_and_unchained` | FAILED | PASSED | PASSED | 是 | 4/4 | 0 | 无 |
| 27 | `p1h07_reuses_authoritative_failstop_chain_verify` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 28 | `p1h08_run_record_and_morning_brief_not_verified_on_tamper_readonly` | FAILED | PASSED | PASSED | 是 | 3/3 | 0 | 无 |
| 29 | `p1h09_save_brief_registry_not_verified_on_tampered_hold` | PASSED | PASSED | PASSED | 是 | 3/3 | 0 | 无 |
| 30 | `p1f01_orders_placed_are_not_fills` | FAILED | PASSED | PASSED | 是 | 3/3 | 0 | 无 |
| 31 | `p1f02_partial_fill` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 32 | `p1f03_consecutive_fills_complete_order` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 33 | `p1f04_duplicate_fill_event_id` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 34 | `p1f05_order_submitted_not_filled` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 35 | `p1f06_cancelled_and_partial_then_cancelled` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 36 | `p1f07_unknown_order_keeps_fills_not_verified` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 37 | `p1f08_fill_without_event_id_not_verified` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 38 | `p1f09_zero_activity_run_fills_zero_verified` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 39 | `p1f10_processed_bars_without_fill_records_not_verified` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 40 | `p1f11_brief_claiming_orders_as_fills_is_inconsistent_save_brief` | FAILED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |
| 41 | `p1f12_morning_brief_shows_orders_and_fills_separately` | FAILED | PASSED | PASSED | 是 | 2/2 | 0 | 无 |
| 42 | `p1f13_order_lifecycle_modules_unchanged_from_round2` | PASSED | PASSED | PASSED | 是 | 1/1 | 0 | 无 |

red: 31 failed 11 passed; tip(orig): 42

唯一一处函数体变化（p0a03，`stmt_diff`）：
- 原：`env = dict(os.environ, QD_NOW=…, SAVE_BRIEF_NOW=…, BRIEF_NOW=…, NOW=…, FAKETIME=…, QD_CONSUMER_NOW=PAST_NOW)`
- 现：同上，再加 `QD_NOW_UTC=PAST_NOW.replace('Z', '+00:00')`
- 这是**加严**：多了一个尝试回拨时间的变量。6 条 assert 一字未改。原版 p0a03 跑 tip 也通过。

42 项合计 assert：原 83 条，现 83 条，删除 0 条。没有 `pytest.mark.skip/xfail`、`pytest.skip()`、`importorskip`、`pytestmark`、`collect_ignore`。c194df0..tip 区间没有改 conftest / pytest.ini / pyproject。tip 全仓库里只有两处 `pytest.skip`，都在本区间以外的旧文件（wpo/wpr，缺正式 desk.sqlite 时跳过），与本轮无关。

## 4. 第二轮测试的 3 处修改（`evidence/wp31_ast_review2_c194df0_vs_tip.json`）
28 项测试全部保留；改动的 module 级函数只有 `_save` 和 `_write_run`；测试函数体只有 b11 改了。
| 修改 | 内容 | 原版在 tip 代码上为什么失败 | 是否放宽断言 |
|---|---|---|---|
| `_write_run` HOLD 夹具 | 不再手写一行没有哈希的 `{"type":"hold","state":"HOLD","seq":0}`，改用 `failstop.chain_append` 生成合法链 | P1-H 之后，没有链的 HOLD 一律 NOT_VERIFIED（这正是要修的行为）→ b00、b04 失败（日志里的原因是 `hash chain verification failed (at seq 0)`） | 否。用到它的测试的断言一字未改；夹具改成正式格式 |
| `_save` | 原：子进程 `save_brief.py … --now NOW_BRIEF`，断言 `returncode == 0`，从 stdout 读记录。现：进程内 `SB.main([...]) == 0`，用 monkeypatch 替换 `_utcnow`，从 registry 最后一行读记录 | P0-A 删掉了 `--now` → argparse 退出码 2 → b10–b13 失败 | 否。`assert returncode == 0` 换成等价的 `assert main(...) == 0`；registry 最后一行包含 save_brief 打印记录的全部字段，外加 `chain_append` 加的 seq/ts_utc/prev_hash/hash；测试读取的 consistency/path 字段两者相同。真实子进程 + 真实时钟的覆盖在 p0a01/02/03/05 |
| b11 正文 | `SPY 收盘 752.69` → `SPY 收盘 2026-11-09 = 752.69` | 新规则下没有日期的价格是 NOT_VERIFIED（`wp31_b11_original_body_on_tip_code.txt` 显示 “价格 752.69 未写明日期”） | 否。断言仍是 `saved == body and status == "CONSISTENT"`；改的是输入，让它符合更严格的规则。“没有日期 → NOT_VERIFIED”本身由 p1t06 断言 |

6 个失败（b00、b04、b10、b11、b12、b13）正好落在这 3 处修改上，没有别的失败。
