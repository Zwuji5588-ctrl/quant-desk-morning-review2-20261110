# 源文件与行号对照表（SOURCE_FILE_AND_LINE_MAP）

本表中的行号都写成 `提交:路径:行` 的形式，可以用 `git show <提交>:<路径> | sed -n '<行>p'` 原样复核。

## 0. 源码来源与一致性证明

| 来源 | 提交（完整） | 核验方式 | 结果 |
|---|---|---|---|
| GitHub 归档 `archive/phase3-acceptance-20261110` | 远端 tip 23a6785e1a98b8b8606a3894bd536d02141ccbdb；内含 bundle 头 3b715fe7f9f3c1939c38b0c9a75fef2151188fd9 | 全新 clone 后，以 review3 3a079d7 为前置导入归档 bundle，得到的提交 SHA 与本地完全相同；归档逐文件导出与 `git show 3b715fe:<path>` 逐一比较 sha256 | 77/77 一致 |
| GitHub 归档 `archive/phase4-forward-sim-prep-20261110` | 远端 tip a44fcfd4872c8d64b1ee1e0e69f2ef117c8813f3；bundle 头 6ca412546f2981203323d6e367927a91dc122859 | 同上 | 10/10 一致 |
| GitHub 归档 `archive/phase5-phase6-deliverables-20261110` | 远端 tip 4651f873ad66d25e34251a5fdeed2c70df9ab213；bundle 头 2d4c19d5dd8895a3173df8a23b713db695516e1f（第五阶段）与 14b86f61a379ce206af84d82b2e2f6b445cbd230（第六阶段） | 同上 | 24/24、13/13 一致 |
| 本地 worktree | phase3 3b715fe / phase4 6ca4125 / phase5 2d4c19d / phase6 14b86f6，四个 worktree 都干净 | HEAD 与归档 bundle 头一致 | MATCH |
| 正式库（只读） | 7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853（master） | 只用 `git show 7c3e4b7:<path>` 读取对象，不读工作区文件 | — |

证据：`evidence/E00_archive_source_crosscheck.txt`，脚本是 `repro/archive_source_crosscheck.sh`。
说明：归档里只有增量 bundle（前置提交是 3a079d7），所以“归档实际源码”指的是“从归档 bundle 重建出的提交对象”。提交 SHA 覆盖了整棵源码树，因此与本地同 SHA 的提交逐字节相同。

## 1. 第三阶段缺陷

| 缺陷 | 位置（提交:路径:行） | 内容 |
|---|---|---|
| DEF-B1 | 3b715fe:scripts/brief_lookup.py:10 | 读取 registry 时不校验哈希链；JSON 损坏直接抛异常 |
| DEF-B1 | 3b715fe:scripts/brief_lookup.py:11-13 | 按 run_id / data_date 字符串匹配，取最后一条 `hit[-1]` |
| DEF-B1 | 3b715fe:scripts/brief_lookup.py:14-17 | 只核对 sha256，`status` 只看 sha；`--path-only` 在 sha 一致时直接打印路径并 exit 0 |
| DEF-B1 | 7c3e4b7:scripts/brief_lookup.py | 与 3b715fe 是同一个 blob（5ab8621d），正式代码同样有此缺陷 |
| DEF-B1 调用者 | 3b715fe:scripts/e2e_sim.py:97 | `brief_lookup.py --path-only` 的输出交给 verify_first_run |
| DEF-B1 调用者 | 3b715fe:scripts/phase3i_brief_tests.py:27-32 | 旧测试：依赖 “sha 一致 → exit 0”、“被篡改 → exit 1” |
| DEF-B1 调用者 | 3b715fe:tests/test_phase3_acceptance_defects.py:211-215 | x01 strict xfail（缺陷演示） |
| DEF-B1 调用者 | 3b715fe:scripts/verify_first_run.py:73-79 | 接收 `--brief` 路径；没给时按日期推断 `brief_{bday}.md` |
| DEF-B2 | 3b715fe:scripts/save_brief.py:82 | `return 0`：无论 consistency 是什么状态 |
| DEF-B2 | 3b715fe:src/jobs/morning_brief.py:145 / 379-380 | `def main() -> None`；`__main__` 只调用 `main()`，不传递退出码 |
| DEF-B2 | 3b715fe:src/jobs/morning_brief.py:351-356 | 本分支已把非 CONSISTENT 写成 job_runs.status='error'（正式 7c3e4b7 没有） |
| DEF-B2 | 7c3e4b7:src/jobs/morning_brief.py:221 | 正式：一律写 status='ok' |
| DEF-B2 存储约定 | 3b715fe:src/paper/builder_result.py:9-12,82 | job_runs.status 只用 'ok'/'error' 两个值（下游按 `status='error'` 查询） |
| DEF-B2 下游 | 3b715fe:src/paper/routine_gap_audit.py:85,119-122 | 按 status=='error' 判断例程是否失败 |
| DEF-B3 | 3b715fe:src/jobs/morning_brief.py:336,350 | `path = PATHS["reports"] / f"brief_{day}.md"`；`path.write_text(...)` 截断覆盖，不写 brief_registry |
| DEF-B3 | 7c3e4b7:src/jobs/morning_brief.py:218-219 | 正式代码相同 |
| DEF-B3 对照 | 3b715fe:scripts/save_brief.py:69-80 | save_brief 已用 O_EXCL 加 `_vN`，并写入哈希链 registry |
| DEF-H1/H2 | 3b715fe:src/paper/failstop.py:45-53 | `chain_append`：读、改、追加，不加锁，无密钥 |
| DEF-H1/H2 | 3b715fe:src/paper/failstop.py:56-62 | `chain_verify`：从创世块开始验证，没有外部锚点 |
| DEF-H1/H2 | 3b715fe:src/paper/brief_facts.py:98-120 | `hold_state_checked`：只用 chain_verify；docstring 已写明“删掉末尾记录后链仍合法” |
| DEF-H3（新） | 3b715fe:scripts/run_builder_gated.py:33-38,41-47 | `_latest` 与 `hold_state`：只取最后一条 type=hold 记录，**不校验哈希链** |
| DEF-H3（新） | 3b715fe:scripts/run_builder_gated.py:140-144,153 | Builder 唯一入口用 hold_state() 决定是否放行，也用作写窗口 LG.issue 的验证条件 |
| DEF-H3（新） | 7c3e4b7:scripts/run_builder_gated.py:33,41,105,118 | 正式代码相同 |
| DEF-A2 | 3b715fe:scripts/save_brief.py:28 | `--run-id`、`--data-date` 都是自由文本，必填但不做校验 |
| DEF-A2 | 3b715fe:scripts/save_brief.py:45 | `root/"reports/phase3e/runs"/run_id` 直接拼路径（可以 `../`） |
| DEF-A2 | 3b715fe:scripts/save_brief.py:77-80 | run_id、data_date 原样写入 registry |
| DEF-A3 | 3b715fe:src/paper/sched_data.py:70-72 | `_now_sim()` 只要有 QD_NOW_UTC 就使用 |
| DEF-A3 | 3b715fe:src/paper/sched_data.py:75-100 | `_download`：没有 QD_FIXTURE_DIR 时走真实 yfinance 下载 |
| DEF-A3 | 3b715fe:src/paper/sched_data.py:136,140,163-172 | 写入正式路径：meta `fetch_time_utc` 等于模拟时间，meta 里没有模拟标记 |
| DEF-A3 缓解 | 3b715fe:scripts/run_builder_gated.py:101-104 | 在真实工作区拒绝任何 QD_* 变量（正式 7c3e4b7:64-67 相同） |
| DEF-A3 缓解 | 3b715fe:src/paper/run_gate.py:31-34,63-66 | 有 QD_NOW_UTC 时 run_type 强制为 test |
| DEF-A3 依赖 | 3b715fe:src/jobs/builder_paper.py:176 | Builder 调用 `_SD.refetch(["NVDA","SPY"])` |
| DEF-A3 登记 | 正式 reports/phase3f/schedule_registry.jsonl（只读） | 以 file_sha256 登记了 `src/paper/sched_data.py`，改文件需要重新登记 |
| R3-2 | 3b715fe:src/jobs/builder_paper.py:110-124 | `orders_placed = 0` 写死，不向 PaperEngine 下单 |
| R3-2 | 3b715fe:src/jobs/builder_paper.py:216-226 | builder_status.json 里没有 `orders` / `fill_events` 键 |
| R3-2 消费方 | 3b715fe:src/paper/brief_facts.py:256-296 | `_orders_and_fills` 已经支持 `orders` / `fill_events` 两个键 |
| R3-2 已有能力 | 3b715fe:src/paper/partial_fills.py:102-127 | `paper_fills` 有 fill_event_id 唯一索引 `uq_paper_fills_event_id` |

## 2. 第四阶段缺陷

| 缺陷 | 位置 | 内容 |
|---|---|---|
| P4-F2 | 6ca4125:src/paper/order_txn.py:1065-1089（与 3b715fe 同一个 blob c59c12f6） | `account_ledger_tip_expected` 只取最新成交订单的 ledger_hash；注释说明中间哈希会被覆盖 |
| P4-F2 | 6ca4125:src/paper/order_txn.py:1130-1259（tip 比对 1234-1250） | `consistency_report`：现金、持仓由 fills 重算；tip 只比对一条；**不读取 paper_account_events** |
| P4-F2 | 6ca4125:src/paper/order_txn.py:374-483 | `_persist_new_fill`：每次成交都覆盖订单行上的 ledger_prev_hash / ledger_hash |
| P4-F2 | 6ca4125:src/paper/account_isolation.py:454-475,649-694 | `paper_account_events` 有 prev_hash / event_hash 链，但哈希不含 created_at_utc，也不含 fill_event_id，没有 seq |
| P4-F2 测试侧 | 6ca4125:tests/test_phase4_synthetic_stress.py:271-283 | strict xfail，演示缺口 |
| P4-F2 测试侧 | 6ca4125:tests/test_phase4_synthetic_stress.py:285-297 | 只存在于测试里的独立整链校验器 |
| P4-F1 | 6ca4125:src/paper/order_txn.py:539-543 | `_finish_existing`：PARTIALLY_FILLED 且有剩余时返回 `_continue` |
| P4-F1 | 6ca4125:src/paper/order_txn.py:554,623,704,737 | `submit_idempotent` 拿到 `_continue` 后，对剩余量调用 `_sim_decision` |
| P4-F1 已满足部分 | 6ca4125:src/paper/order_txn.py:381-397 | 成交量必须为正；剩余量不能超出（FillOversizeError）；同一 fill_event_id 内容不同则冲突 |
| P4-F1 已满足部分 | 6ca4125:src/paper/order_txn.py:505-517 | 同一个 key、内容不同 → IdempotencyConflict |
| P4-F1 现有契约测试 | 6ca4125:tests/test_paper_engine_idempotency.py:256-271（3b715fe 也有） | `test_k3_15_partial_then_resubmit`：**断言重复 submit 会补完剩余量**（WP-P 设计） |
| P4-F1 现有契约测试 | 6ca4125:tests/test_phase4_synthetic_stress.py:322-341 | `test_s2c`：断言重复提交会继续成交 |
| P4-F1 相关 | 6ca4125:src/paper/order_txn.py:930,978 | 已有显式入口 `cancel_remaining`、`apply_fill_event` |

## 3. 第五、第六阶段

| 项 | 位置 | 内容 |
|---|---|---|
| P5 | 2d4c19d:reports/phase5/data/RUN_MANIFEST.json | 记录了正式输入的路径和 sha256，但没有把原始数据归档 |
| P5 | 2d4c19d:reports/phase5/P5_C3_REPRODUCTION.md:6 | 原 phase2 的原始 CSV 没有保留，逐字节复现 NOT_VERIFIED |
| P5 | 2d4c19d:reports/phase5/P5_PHASE_REPORT.md:24-28 | 0/49 达到 DSR ≥ 0.95；不推荐任何变体 |
| P6 | 14b86f6:src/live/real_trade_guard.py:16-18 | 自述局限：`python -S`、不导入本模块的进程、sudo 都能绕过 |
| P6 | 14b86f6:src/live/real_trade_guard.py:154-175 | `install_http_guard` 只给 `requests.Session.request` 打补丁 |
| P6 | 14b86f6:tests/test_phase6_real_trade_guard.py | 55 项测试（日志 reports/phase6/logs/P6_D5_guard_pytest.log:69） |
| OS 权限 | evidence/E02_os_privilege_boundary.txt | box 用户 `(ALL : ALL) NOPASSWD: ALL` |
