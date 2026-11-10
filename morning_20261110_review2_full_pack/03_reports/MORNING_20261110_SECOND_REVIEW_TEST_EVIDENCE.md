# 2026-11-10 第二轮审阅测试证据

解释器：`/workspace/quant-desk/.venv/bin/python`。工作目录：`/workspace/quant-desk-morning1110`。
所有测试都使用合成数据或临时目录：不联网，不读写正式 desk.sqlite、账本或 HOLD。时间均为 UTC，PST = UTC−8。

## 1. 测试先行
- 提交 ced8829 只包含新测试 `tests/test_morning1110_review2.py`，没有任何修复代码。
- 结果：**16 failed, 2 passed, 10 errors**（红）。见 `evidence/review2/review2_test_first_red_run.txt`。通过的 2 项是 n06（DSR 门槛）和 g01（闸门文件未变），属于守护项，修复前就应该通过。
- 修复过程中改了 2 处测试自身的缺陷，断言强度都没有降低：
  - `n04` 的合成加密数据少了 11-09，本身就是 WAITING_DATA，改为补到 11-09；
  - `b03` 原来取到的是摘要行，改为取符号明细行。
- 第一轮已有的测试只改了 `test_w03`：显式传入消费时刻，原因见修复报告。

## 2. 复跑结果（2026-11-10T00:4xZ）
| 命令 | 结果 | 原始输出 |
|---|---|---|
| `python -m pytest tests/test_morning1110_review2.py tests/test_morning1110_review2_mutation_gaps.py -v -p no:cacheprovider` | **31 passed, 0 failed** | `evidence/review2/review2_new_tests_verbose.txt` |
| `python -m pytest tests -q --tb=line -p no:cacheprovider`（全量） | **325 passed, 0 failed**（= 基线 243 + 第一轮 51 + 本轮 31） | `evidence/review2/full_suite_run.txt` |
| WAITING_DATA 状态传播专项（`-k` 选 23 个关键字，覆盖本轮 s/n/b/m 和第一轮 i04/i06/i10b/i11/i12/c07/d05/w02） | **30 passed, 0 failed** | `evidence/review2/waiting_data_propagation_tests.txt` |
| DSR 门槛与 HOLD 防护（h01、h02、g01、g02、n06、d05、i10b） | **7 passed, 0 failed** | `evidence/review2/dsr_hold_guard_tests.txt` |

## 3. 指令要求 → 测试
| 指令要求 | 测试 | 结果 |
|---|---|---|
| Scout：WAITING_DATA + accepted_frame 非空时不生成 volume_anomaly | s01（并断言 CC_v1 确实返回 WAITING_DATA 且 accepted_frame 非空），s06（真实 `scout.main`） | PASS |
| Scout：OK 时正常计算 | s02，s06 中 ETH 作正向对照 | PASS |
| Scout：DATA_ERROR 不计算 | s03 | PASS |
| Scout：stale_vs_now 不产生正常异动 | s04（美股），s01（加密） | PASS |
| Scout：缺元数据不放行（缺失 / 空 / 无时区） | s05 | PASS |
| Scout：原始数据和账本不变 | s06（sha 前后对比） | PASS |
| 夜审：WAITING 时指标只作历史参考，不得“通过”或升级 | n01，n03（真实 `main()`：audits 全部为“待验证”，graveyard 为 0，advance 为空，strategy_db 记录 historical_reference_only，横幅位于前 12 行，paper_orders 为 0） | PASS |
| 夜审：OK 正向对照 | n04（OK 时 raw_verdict 等于 verdict，无横幅） | PASS（WEAK：合成数据没有产生“通过”或“淘汰”，正向对照只覆盖“待验证”；“通过”和“淘汰”的映射由 n01 的纯函数测试覆盖） |
| 夜审：DATA_ERROR 停止 | n05（job_runs 为 error 且含 DATA_ERROR；audits 为 0；没有报告） | PASS |
| DSR 0.95 不变 | n06、h02 | PASS |
| 晨报：MSFT/QQQ 盘中价 | b01 | PASS |
| 晨报：加密未收盘 K 线 | b02 | PASS |
| 晨报：旧缓存 | b03 | PASS |
| 晨报：WAITING_DATA 显著显示 | b04（前 8 行），m02、m03 | PASS |
| 晨报：Nasdaq 日期不一致 | b05、m01（正文取原始响应），b06（原始响应 sha 不一致） | PASS |
| 晨报：outcome 与运行记录不一致 | b07（并且 job_runs 记为 error），b13 | PASS |
| 晨报：HOLD 不一致 | b08 | PASS |
| 晨报：一致性检查自身失败时显式报错 | b09 | PASS |
| 晨报：正常完整数据的正向对照 | b00（CONSISTENT，无横幅，job_runs 为 ok），b11（代理晨报逐字保存） | PASS |
| 代理晨报（save_brief.py）路径 | b10（真实 11-10 措辞 → INCONSISTENT），b12（缺事实块 → NOT_VERIFIED），b13 | PASS |
| 防护：注册闸门文件和 9a4cb1d 字节一致；新代码不引用正式路径 | g01、g02 | PASS |

## 4. 变异测试（`scripts/morning1110_review2_mutation.py`）
- 方法：每个变异体在 `git archive HEAD` 的临时副本里只做一处文本替换，然后运行三个 morning1110 测试文件。g01 和 h01 需要 .git，所以不选；它们在主工作树单独运行并通过。
- 第 1 轮（HEAD 43fcf5f，`evidence/review2/mutation_round1.txt`）：26 个变异体，杀死 22 个，存活 4 个（R02、R15、R25、R26）。
- 针对存活者补了测试 `tests/test_morning1110_review2_mutation_gaps.py`（m01–m03，提交 830e99a）。
- 第 2 轮（HEAD 830e99a，`evidence/review2/mutation_round2.txt`）：**26 个变异体，杀死 25 个，存活 1 个**；未变异基线 80 passed。
- 唯一存活的 **R02**（Scout 改用 `accepted_frame` 代替 `frame`）是**等价变异体**：`frame` 只在 verdict==OK 时有值，而那时它和 `accepted_frame` 相同，前面的守卫已经排除了其他情况。
- 第一轮的 M1–M18 结果保留在 `evidence/mutation_test_results.txt`，没有覆盖。本轮改动了 Scout，第一轮的 M16（Scout 使用未收盘 K 线）对应的场景已由 R01、R03 覆盖。

| 编号 | 变异 | 第 2 轮 |
|---|---|---|
| R01 | Scout 只拦 DATA_ERROR（原缺陷） | 杀死 |
| R02 | Scout 用 accepted_frame | 存活（等价） |
| R03 | Scout 跳过 stale_vs_now | 杀死 |
| R04 | 质量发现缺少完整截止日 | 杀死 |
| R05 | 夜审 WAITING 时保留原结论 | 杀死 |
| R06 | 夜审市场状态恒为 OK | 杀死 |
| R07 | 夜审去掉横幅 | 杀死 |
| R08 | 夜审 DATA_ERROR 不记 error | 杀死 |
| R09 | 夜审未知状态放行 | 杀死 |
| R10 | 夜审 WAITING 直通 | 杀死 |
| R11 | 非 OK 也可称收盘 | 杀死 |
| R12 | 关闭正文盘中扫描 | 杀死 |
| R13 | WAITING 行写成收盘 | 杀死 |
| R14 | 未收盘 K 线不标盘中 | 杀死 |
| R15 | Nasdaq 日期取自元数据 | 杀死（第 1 轮存活，m01 补上） |
| R16 | 不校验 Nasdaq sha | 杀死 |
| R17 | HOLD 不一致不报 | 杀死 |
| R18 | 检查崩溃判为 CONSISTENT | 杀死 |
| R19 | 缺事实块判为 CONSISTENT | 杀死 |
| R20 | 不加横幅 | 杀死 |
| R21 | 不核对 outcome | 杀死 |
| R22 | job_runs 恒为 ok | 杀死 |
| R23 | outcome 取自运行目录（变成同义反复） | 杀死 |
| R24 | save_brief 跳过检查 | 杀死 |
| R25 | 数据门禁段 WAITING 也称收盘价 | 杀死（第 1 轮存活，m02 补上） |
| R26 | 数据门禁段使用真实时钟 | 杀死（第 1 轮存活，m03 补上） |

## 5. 真实晨报回放
命令：`python scripts/morning1110_review2_brief_replay.py`（只用副本）。结果：INCONSISTENT，2 个错误（MSFT、QQQ 盘中价被当作收盘价），1 个未验证项（缺事实块），2 条警告。见 `evidence/review2/real_brief_replay.json`。

## 6. 新测试逐项清单（verbose）
- test_morning1110_review2.py::test_s01_waiting_data_with_nonempty_accepted_frame_never_yields_volume_anomaly PASSED
- test_morning1110_review2.py::test_s02_ok_computes_normal_volume_anomaly PASSED
- test_morning1110_review2.py::test_s03_data_error_fails_closed PASSED
- test_morning1110_review2.py::test_s04_stale_vs_now_no_normal_market_finding_us PASSED
- test_morning1110_review2.py::test_s05_missing_metadata_not_released PASSED
- test_morning1110_review2.py::test_s06_scout_main_waiting_data_keeps_quality_finding_raw_and_ledgers_unchanged PASSED
- test_morning1110_review2.py::test_n01_effective_verdict_waiting_blocks_pass_and_retire PASSED
- test_morning1110_review2.py::test_n02_market_status_worst_wins_and_banner PASSED
- test_morning1110_review2.py::test_n03_nightly_main_waiting_data_is_historical_reference_only PASSED
- test_morning1110_review2.py::test_n04_nightly_main_ok_positive_control_keeps_raw_verdicts PASSED
- test_morning1110_review2.py::test_n05_nightly_main_data_error_stops_and_records_error PASSED
- test_morning1110_review2.py::test_n06_dsr_gate_unchanged PASSED
- test_morning1110_review2.py::test_b00_positive_control_complete_data_consistent PASSED
- test_morning1110_review2.py::test_b01_msft_qqq_intraday_labelled_with_fetch_time_never_close PASSED
- test_morning1110_review2.py::test_b02_crypto_unclosed_bar_not_a_close PASSED
- test_morning1110_review2.py::test_b03_stale_cache_marked_waiting_not_close PASSED
- test_morning1110_review2.py::test_b04_waiting_data_summary_prominent PASSED
- test_morning1110_review2.py::test_b05_nasdaq_date_mismatch_with_raw_response_is_loud PASSED
- test_morning1110_review2.py::test_b06_nasdaq_raw_hash_mismatch_is_loud PASSED
- test_morning1110_review2.py::test_b07_outcome_mismatch_with_run_record_is_loud PASSED
- test_morning1110_review2.py::test_b08_hold_mismatch_is_loud PASSED
- test_morning1110_review2.py::test_b09_verifier_crash_is_shown_not_silent PASSED
- test_morning1110_review2.py::test_b10_save_brief_agent_prose_intraday_as_close_is_flagged PASSED
- test_morning1110_review2.py::test_b11_save_brief_correct_facts_saved_verbatim PASSED
- test_morning1110_review2.py::test_b12_save_brief_without_facts_is_not_verified_banner PASSED
- test_morning1110_review2.py::test_b13_save_brief_wrong_outcome_and_close_claim_from_waiting_symbol PASSED
- test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline PASSED
- test_morning1110_review2.py::test_g02_new_code_never_touches_hold_or_formal_paths PASSED
- test_morning1110_review2_mutation_gaps.py::test_m01_nasdaq_body_line_uses_raw_response_not_metadata PASSED
- test_morning1110_review2_mutation_gaps.py::test_m02_data_status_section_never_calls_waiting_value_a_close PASSED
- test_morning1110_review2_mutation_gaps.py::test_m03_data_status_section_uses_brief_time_not_wall_clock PASSED
