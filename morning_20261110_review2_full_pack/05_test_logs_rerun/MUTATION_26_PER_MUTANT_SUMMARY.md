# 26 个变异逐项结果（RE-RUN，2026-11-10T01:46–01:48Z，基于 git archive HEAD=c194df0；原始输出见 05_test_logs_rerun/RERUN_mutation_26.txt；第二轮原始结果见 04_test_logs_original/mutation_round2.txt）

| 编号 | 变异 | 结果 | 失败测试（杀死依据）/ 存活原因 |
|---|---|---|---|
| R01 | Scout 只拦 DATA_ERROR（原缺陷），WAITING 用 accepted_frame | 杀死 | test_s01_waiting_data_with_nonempty_accepted_frame_never_yields_volume_anomaly, test_s04_stale_vs_now_no_normal_market_finding_us, test_s06_scout_main_waiting_data_keeps_quality_finding_raw_and_ledgers_unchanged |
| R02 | Scout 使用 accepted_frame 而非 OK frame | 存活 | 等价变异体：frame 仅在 verdict==OK 时非空且此时与 accepted_frame 相同；前置守卫已排除其他情况，行为不可区分 |
| R03 | Scout 不传消费时刻（跳过 stale_vs_now） | 杀死 | test_s01_waiting_data_with_nonempty_accepted_frame_never_yields_volume_anomaly, test_s04_stale_vs_now_no_normal_market_finding_us, test_s06_scout_main_waiting_data_keeps_quality_finding_raw_and_ledgers_unchanged |
| R04 | Scout 质量发现丢失完整截止日 | 杀死 | test_s01_waiting_data_with_nonempty_accepted_frame_never_yields_volume_anomaly |
| R05 | 夜审 WAITING 时保留原结论 | 杀死 | test_n01_effective_verdict_waiting_blocks_pass_and_retire |
| R06 | 夜审市场状态恒为 OK | 杀死 | test_n02_market_status_worst_wins_and_banner, test_n03_nightly_main_waiting_data_is_historical_reference_only |
| R07 | 夜审去掉过期横幅 | 杀死 | test_n02_market_status_worst_wins_and_banner, test_n03_nightly_main_waiting_data_is_historical_reference_only |
| R08 | 夜审 DATA_ERROR 不记 error | 杀死 | test_n05_nightly_main_data_error_stops_and_records_error |
| R09 | 夜审未知状态不报错（DATA_ERROR 放行） | 杀死 | test_n01_effective_verdict_waiting_blocks_pass_and_retire |
| R10 | 夜审 advance 不看数据状态且结论直通 | 杀死 | test_n01_effective_verdict_waiting_blocks_pass_and_retire |
| R11 | 晨报事实：非 OK 也可称收盘 | 杀死 | test_b13_save_brief_wrong_outcome_and_close_claim_from_waiting_symbol |
| R12 | 晨报散文扫描关闭 | 杀死 | test_b10_save_brief_agent_prose_intraday_as_close_is_flagged |
| R13 | 晨报 WAITING 行写成收盘 | 杀死 | test_b03_stale_cache_marked_waiting_not_close |
| R14 | 晨报未收盘K线不标盘中 | 杀死 | test_b01_msft_qqq_intraday_labelled_with_fetch_time_never_close, test_b02_crypto_unclosed_bar_not_a_close, test_b04_waiting_data_summary_prominent |
| R15 | Nasdaq 日期取自元数据而非原始响应 | 杀死 | test_m01_nasdaq_body_line_uses_raw_response_not_metadata |
| R16 | Nasdaq 原始响应 sha 不校验 | 杀死 | test_b06_nasdaq_raw_hash_mismatch_is_loud |
| R17 | HOLD 不一致不报 | 杀死 | test_b08_hold_mismatch_is_loud |
| R18 | 检查自身崩溃判为 CONSISTENT | 杀死 | test_b09_verifier_crash_is_shown_not_silent |
| R19 | 缺事实块判为 CONSISTENT | 杀死 | test_b12_save_brief_without_facts_is_not_verified_banner |
| R20 | 横幅不加到晨报 | 杀死 | test_b05_nasdaq_date_mismatch_with_raw_response_is_loud, test_b06_nasdaq_raw_hash_mismatch_is_loud, test_b07_outcome_mismatch_with_run_record_is_loud, test_b08_hold_mismatch_is_loud, test_b09_verifier_crash_is_shown_not_silent, test_b10_save_brief_agent_prose_intraday_as_close_is_flagged |
| R21 | outcome 不核对 | 杀死 | test_b07_outcome_mismatch_with_run_record_is_loud, test_b13_save_brief_wrong_outcome_and_close_claim_from_waiting_symbol, test_i13_brief_consistent_with_run_and_flags_intraday_close_claims |
| R22 | morning_brief job_runs 恒为 ok | 杀死 | test_b05_nasdaq_date_mismatch_with_raw_response_is_loud, test_b07_outcome_mismatch_with_run_record_is_loud, test_b09_verifier_crash_is_shown_not_silent |
| R23 | morning_brief outcome 取自运行目录（同义反复） | 杀死 | test_b07_outcome_mismatch_with_run_record_is_loud |
| R24 | save_brief 跳过一致性检查 | 杀死 | test_b10_save_brief_agent_prose_intraday_as_close_is_flagged, test_b11_save_brief_correct_facts_saved_verbatim, test_b12_save_brief_without_facts_is_not_verified_banner, test_b13_save_brief_wrong_outcome_and_close_claim_from_waiting_symbol |
| R25 | 数据门禁段 WAITING 也称收盘价 | 杀死 | test_m02_data_status_section_never_calls_waiting_value_a_close |
| R26 | 数据门禁段使用真实时钟 | 杀死 | test_m03_data_status_section_uses_brief_time_not_wall_clock |

合计：26 个变异，杀死 25，存活 1（R02，等价）。未变异基线：80 passed, 2 deselected, 12 warnings in 16.55s
第 1 轮（HEAD 43fcf5f）为 22/26 杀死，存活 R02/R15/R25/R26；830e99a 补测试 m01–m03 后 R15/R25/R26 被杀死（见 04_test_logs_original/mutation_round1.txt、mutation_round2.txt）。
