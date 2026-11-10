# 缺陷测试矩阵（DEFECT_TEST_MATRIX）

列含义：
- **复现**：本轮已写成、已运行的“当前行为”测试（repro/），全部 PASS，证明缺陷存在；
- 正向、负向、故障注入、回归：实施时要写的测试，本轮只做设计，没有实现；
- 命名约定：实施时放在 `tests/test_remediation_<缺陷>.py`，修复前先提交红灯，再提交修复。

| 缺陷 | 复现（已运行） | 正向测试（设计） | 负向测试（设计） | 故障注入（设计） | 回归（设计） |
|---|---|---|---|---|---|
| DEF-B1 | R01: b1_lookup_passes_non_consistent ×2、legacy_record、registry_chain_not_verified、corrupt_registry_crashes、missing_registry、latest_record_wins（7）；R02 在正式 7c3e4b7 上相同 | CONSISTENT → 0 且 `--path-only` 打印路径；多版本取最新 CONSISTENT | INCONSISTENT / NOT_VERIFIED / 旧记录 / sha 不符 / 文件缺失 / 未知 run / 最新 INCONSISTENT / 横幅与记录冲突 → 非 0，stdout 无路径 | registry 缺失、为空、行损坏、改字段不重算、删中间、改 prev_hash、截断末行（标为局限）、文件权限 000 | phase3i_brief_tests、e2e_sim、x01 → 正向、全量 pytest |
| DEF-B2 | R01: save_brief_exit0_on_not_verified_and_retry_makes_v2、morning_brief_main_has_no_exit_status；E01 调度器证据 | CONSISTENT → 0；同输入重放返回原记录，退出码相同 | NOT_VERIFIED → 10、INCONSISTENT → 11（已落盘）；空正文 → 2（不落盘）；重放 10/11 不产生 `_v2` | fsync 后、registry 前崩溃；registry 不可写；并发保存 | phase3i、e2e_sim、review3 测试、job_runs 读取方（routine_gap_audit、builder_result） |
| DEF-B3 | R01: b3_morning_brief_overwrites_daily_file、b3_write_text_semantics_truncate；E01：11-03 三次运行写同一路径 | 首次生成写 `brief_{day}.md` 加记录；正文不同 → `_v2` 加 supersedes；正文相同 → 幂等 | 已存在的文件字节不变；registry 与文件不符 → B1 NOT_VERIFIED | link 前或后崩溃、并发、磁盘满、孤儿恢复 | morning_brief 系列、save_brief 系列、全量 |
| DEF-H1 | R01/R02: h1_tail_truncation_restores_old_state | 链与锚点一致 → HOLD | 截断 → HOLD 加 NOT_VERIFIED | 删末条、删多条、锚点过期、缺失、损坏 | x02 → 正向；DSR/HOLD 守卫 7 项 |
| DEF-H2 | R01/R02: h2_full_regeneration_accepted | 有用户检查点且一致的 RELEASED → RELEASED（仅临时副本） | 整链重生成、状态替换并重算 → HOLD | 远端不可达、远端历史被改写 | x03 → 正向 |
| DEF-H3（新） | R01/R02: h3_gated_entry_does_not_verify_chain、h_missing_or_corrupt_registry_is_hold_at_entry | 合法 HOLD 链 → HOLD | 追加未链接行、改 state、改 hash → HOLD | 空文件、部分写入的行 | run_builder_gated 闸门测试（phase3j/3k）、gate_code_hash 重新登记校验 |
| DEF-A2 | R01: a2_any_run_id_and_free_text_date_accepted ×3 | 合法、已完成、最新的 scheduled run 加匹配日期 → 保存 | 路径穿越、未知、未完成、日期格式错 → 2 不落盘；跨日期 → INCONSISTENT；旧运行 → NOT_VERIFIED；manual/test → formal=false | runs_index 缺失或损坏、run 目录被删 | e2e_sim、phase3i |
| DEF-A3 | R01: a3_sim_clock_written_as_fetch_time、a3_run_gate_forces_test_run_type | 测试根、标记文件、夹具齐全 → simulated，fetch_time 为真实时间 | 只设 QD_NOW_UTC → 拒绝且不写文件；根不符或无标记 → 拒绝；正式读到 simulated meta → DATA_ERROR | 标记为指向正式目录的符号链接、相对路径、`..`、夹具在根外 | phase3e/3f/3j/3k、wph_wpi、e2e_sim、CC_v1 / DGS_v1 |
| R3-2 | E01: 正式 3 个 builder_status 都没有 orders / fill_events（静态证据） | 全额、部分加后续、撤单、拒单 → 事件与数据库一致 | 重复 id、超额、FILLED 但事件不足、孤儿成交 → INCONSISTENT 或拒绝 | 提交后、写文件前 SIGKILL；半行 jsonl；outbox pending；重放 | wpK/M/P/R/S/T/U、P4 合成压力测试 |
| P4-F2 | R03: f2_non_tip_order_hash_tamper_undetected、f2_account_event_chain_tamper_undetected_by_report ×4（修改、删除、重复、交换）、f2_independent_verifier_only_in_tests | 随机多账户流加重放 → full_chain_ok | 每种篡改 → full_chain_ok=False，且后续 submit 和 apply_fill_event 被拒 | 修改、删除、重排、复制条目；改非最新订单 hash；改 tips 计数；fills 多或少；跨账户；末尾截断加回退 tip（需锚点） | P4 S1～S6（S3 gap → 正向）、wpO/R |
| P4-F1 | R03: f1_resubmit_partially_filled_creates_new_sim_fill、f1_same_coid_different_content_conflicts、f1_fill_event_id_reuse_with_different_content_rejected | 部分成交后重复 submit N 次，成交数、事件集、现金、tip 不变；schedule_remaining(E1) 恰好 1 次 | E1 内容不同 → 冲突；剩余 0、UNKNOWN、CANCELLED 时 schedule → 拒绝；超量 → 拒绝且状态不变 | schedule 持久化后崩溃；成交后、现金应用前崩溃；同一 E1 并发 | k3_09、k3_15～18（k3_15 契约改写需 U-09）、m1、wpp_*、s2c |
| P5 | —（计划） | manifest v2 必填字段齐全；归档幂等；哈希稳定 | dirty=true 或缺字段 → 拒绝出结论 | 篡改或删除归档字节 → NOT_REPRODUCIBLE，不回退到读当前正式 CSV | 第五阶段 invariants（49 行、DSR 0.95、不推荐） |
| P6 | R04: guard_patches_only_requests_session、separate_process_does_not_inherit_guard、python_dash_S_skips_site_pth、guard_blocks_exchange_post_before_network、guard_has_no_allow_path | 代理或防火墙拒绝测试域名（保留地址） | BP-1～BP-6 的绕过演示（第一层预期能被绕过，如实记录） | 停掉代理、DNS 绕过（只用保留地址） | 第六阶段 55 项 |

复现运行汇总

| 日志 | 修订 | 结果 | 退出码 |
|---|---|---|---|
| evidence/R01_phase3_repro_on_3b715fe.txt | 3b715fe（复现文件初版） | 20 passed | 0 |
| evidence/R01_phase3_repro_on_3b715fe_final.txt | 3b715fe（最终版复现文件，只把 BF 改为可选导入） | 20 passed | 0 |
| evidence/R02_hold_entry_repro_on_formal_7c3e4b7.txt | 正式 7c3e4b7 的临时副本（`-k` 选择 B1 和 H 系列） | 11 passed, 9 deselected | 0 |
| evidence/R03_phase4_repro_on_6ca4125.txt | 6ca4125 | 9 passed | 0 |
| evidence/R04_phase6_bypass_on_14b86f6.txt | 14b86f6 | 5 passed | 0 |
