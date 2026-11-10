# DEF-H3 测试矩阵

测试文件：`tests/test_def_h3_hold_chain_fail_closed.py`（新增；20 个测试函数，参数化后 83 个测试项，46 条 `assert` 语句，1 个 `pytest.raises`；没有 skip/xfail 标记）。

数据与隔离：全部用 `tmp_path` 中由 `failstop.chain_append` 生成的合成 HOLD 链；入口 `main()` 的测试用 `sys.modules` 级别的假模块（账本守卫、权限、Builder、shadow_runner、continuity_gate、path_isolation），`ROOT` 指向 tmp。测试不读写正式 HOLD 文件、正式数据库、正式登记文件，也不访问网络或真实交易接口。`test_tests_never_point_at_formal_files` 对此做断言。

每个场景有两类断言：
- `test_entry_hold_state_is_hold[场景]`：入口判定 `hold_state() == "HOLD"`；
- `test_verdict_full_chain[场景]`：整链校验的诊断结论必须精确等于期望值（包括 INVALID 的具体原因），同时再断言一次 `hold_state() == "HOLD"`。

红灯（未修复入口）与绿灯（修复后）的结果见 `DEF_H3_RED_RUN.log` 和 `DEF_H3_GREEN_RUN.log`。

| 指令编号 | 场景 | 测试项 | 期望诊断结论 | 修复前入口判定 | 修复后 |
|---|---|---|---|---|---|
| 1 | 合法单条 HOLD | `[01_single_hold]` | VALID_HOLD | HOLD | HOLD ✅ |
| 2 | 合法多条 HOLD 链 | `[02_multi_hold]` | VALID_HOLD | HOLD | HOLD ✅ |
| 3 | 合法 HOLD 后追加未链接 RELEASED | `[03_unlinked_released]` | INVALID:fields | **RELEASED（缺陷）** | HOLD ✅ |
| 4 | 改 HOLD 状态不重算 hash | `[04_state_flipped_no_rehash]` | INVALID:hash | **RELEASED** | HOLD ✅ |
| 5 | 改中间记录 hash | `[05_middle_hash_modified]` | INVALID:hash | **RELEASED** | HOLD ✅ |
| 6 | 改 prev_hash | `[06_prev_hash_modified]` | INVALID:prev_hash | **RELEASED** | HOLD ✅ |
| 7 | 删除中间记录 | `[07_middle_deleted]` | INVALID:seq | **RELEASED** | HOLD ✅ |
| 8 | 重排记录 | `[08_reordered]` | INVALID:seq | **RELEASED** | HOLD ✅ |
| 9 | 复制记录 | `[09_duplicated]` | INVALID:seq | **RELEASED** | HOLD ✅ |
| 10 | 空文件 | `[10_empty]` | INVALID:empty | HOLD | HOLD ✅ |
| 11 | 文件缺失 | `[11_missing]` | INVALID:error | HOLD | HOLD ✅ |
| 12 | 尾行 JSON 不完整 | `[12_tail_incomplete]` | INVALID:incomplete_tail | HOLD | HOLD ✅ |
| 13 | 中间行 JSON 损坏 | `[13_middle_corrupt]` | INVALID:error | HOLD | HOLD ✅ |
| 14 | 未知状态 | `[14_unknown_state]` | INVALID:type_or_state | HOLD | HOLD ✅ |
| 15 | 完整重算哈希链并追加 RELEASED，没有离线检查点 | `[15_recomputed_released]`, `[15b_regenerated_released_only]` | VALID_RELEASED_UNCONFIRMED | **RELEASED** | **HOLD** ✅ |
| 16 | 模拟离线检查点缺失 | `[16_checkpoint_missing]` | VALID_RELEASED_UNCONFIRMED | **RELEASED** | HOLD ✅ |
| 17 | 模拟检查点哈希不匹配 | `[17_checkpoint_mismatch]` | VALID_RELEASED_UNCONFIRMED | **RELEASED** | HOLD ✅ |
| 18 | 模拟检查点文件损坏 | `[18_checkpoint_corrupt]` | VALID_RELEASED_UNCONFIRMED | **RELEASED** | HOLD ✅ |
| 18+ | 额外：检查点文件与链尾“完全匹配” | `[18b_checkpoint_matching]` | VALID_RELEASED_UNCONFIRMED | **RELEASED** | HOLD ✅（本包不识别任何检查点） |
| 19 | LG.issue 不能旁路 | `test_19_ledger_guard_issue_cannot_bypass_hold[7 个场景]`, `test_19b_issue_window_rechecks_hold_state` | — | 3/4/15/15b/18b：full 写窗口被打开、`LP.unlock` 被调用（缺陷） | 只出现 `halts` 窗口；`full` 窗口 0 次；`unlock` 0 次 ✅。19b：即使第一次判定被伪造为 RELEASED，`LG.issue(full)` 的 verify 会重新调用 `hold_state()` 并拒绝 |
| 20 | 阻断时 Builder 调用次数为 0 | `test_20_builder_ledger_runner_never_called_when_blocked[4 个场景]`, `test_20c`, `test_20d` | — | 3/15/17：执行器被调用 1 次，并写出订单/成交文件 | 执行器 0 次；无订单/成交文件；4 条记录全部 WAITING_DATA，原因含 operator HOLD ✅ |

## 额外的严格性与故障注入用例

| 场景 | 测试项 | 期望 |
|---|---|---|
| 中间空行（failstop 会跳过） | `[x_blank_line_in_middle]`、`test_verdict_rejects_chain_failstop_accepts_but_has_blank_line` | INVALID:blank_or_padded_line（正式 `chain_verify` 对同一文件返回 ok=True，入口更严格） |
| 末行没有换行符 | `[x_no_trailing_newline]` | INVALID:incomplete_tail |
| 行首有空格 | `[x_padded_line]` | INVALID:blank_or_padded_line |
| 两条记录用裸 `\r` 连在一行 | `[x_cr_inside_line]`、`test_cr_split_chain_is_valid_for_failstop_but_invalid_at_entry` | INVALID:line_split（`chain_verify` 按 splitlines 认为是 2 条合法记录） |
| 多余字段（如 `approved: true`） | `[x_extra_unknown_field]` | INVALID:fields |
| type 不是 hold | `[x_wrong_type]` | INVALID:type_or_state |
| seq 不连续但 hash 全部重算 | `[x_seq_gap]` | INVALID:seq |
| 路径是目录 | `[x_directory]` | INVALID:error |
| `failstop.chain_verify` 抛异常 | `test_fault_failstop_raises_is_hold` | INVALID:error，HOLD |
| `chain_verify` 返回垃圾 / ok=False / 记录数不符 / tip 不符（TOCTOU） | `test_fault_failstop_*` 共 4 项 | INVALID:failstop_chain_verify，HOLD |
| 非 UTF-8 字节 | `test_fault_unreadable_bytes_is_hold` | INVALID:error，HOLD |
| 入口内部依赖损坏（`paper.failstop` 被替换为空模块） | `test_20c_hold_state_exception_inside_entry_is_hold` | HOLD，执行器 0 次 |
| 类似绕过开关的 argv / QD_* 环境变量 | `test_20d_bypass_like_argv_and_env_do_not_release` | HOLD，执行器 0 次 |
| 源码中不存在绕过开关 | `test_no_bypass_switches_in_entry_source` | 不含 --force / ignore-hold / skip-chain / argparse / sys.argv / QD_HOLD / QD_SKIP |
| 接口兼容 | `test_hold_state_signature_unchanged` | `hold_state()` 仍无参数，返回 str |
| 测试替身自检 | `test_20b_harness_sanity_runner_called_only_if_hold_state_released` | 只有在测试内把 hold_state 强制换成 RELEASED 时，同一套 mock 才会调用执行器（证明 19/20 的“0 次”不是 mock 失效） |

## 变异测试（项目没有现成框架，使用确定性文本变异器 `tools/h3_mutation_test.py`）

- 第 1 轮（4fc8781 之前的测试，commit f4b7f32）：24 个变异中杀死 14 个、存活 10 个（`logs/20_mutation_test_f4b7f32.log`）。存活原因是测试只断言 `INVALID:` 前缀，各层冗余校验互相掩盖。
- 加强测试后（精确原因断言 + failstop 故障注入 + `\r` 分行 + 写窗口复核测试）的第 2 轮（commit 4fc8781）：**24/24 全部杀死，存活 0，退出码 0**（`logs/21_mutation_test_round2.log`）。只加强了断言，没有放宽任何断言。
