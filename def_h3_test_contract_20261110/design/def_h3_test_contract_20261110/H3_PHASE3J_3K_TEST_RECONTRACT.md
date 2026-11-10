# phase3j / phase3k / e2e 旧测试的重契约（只读分析 + 合成负向测试）

**未运行**任何旧脚本：`scripts/phase3j_gate_tests.py`、`scripts/phase3k_tests.py`、`scripts/e2e_sim.py`、`scripts/phase3k_rerun_3j.py`、`scripts/phase3f_run_tests.py` 均会复制或读取正式 desk.sqlite / 正式数据，本轮禁止运行。分析方式：只读源码（aa5a98c，sha256 见 `original_test_sha/legacy_script_tests_sha256_at_aa5a98c.txt`，本分支字节一致）。

## 1. 旧语义有效性表（静态分析，未运行）

| 类别 | 旧场景 | H3 之后 | 说明 |
|---|---|---|---|
| **失效**（依赖本地 RELEASED 放行，期望 PROCESSED/成交） | phase3k K12；e2e S01、S02（依赖 S01）、S04b、S07（SPY 可处理）、S09a、S15；phase3k_rerun_3j T01、T02、T08 | 现在一律 HOLD → WAITING_DATA，0 成交 | 已改写为负向测试（见第 2 节），不保留任何正向 RELEASED 测试 |
| **仍有效**（期望阻断的结果） | phase3k K02–K11；e2e S04a、S06a、S06b、S08、S09b、S09c、S10、S12、S13、S14；phase3j T03–T07、T10、T11 | 结果仍然是阻断 | 但在 HOLD 恒成立后，阻断可能由 HOLD 而非原检查项造成，**原检查项的区分力下降**（被 HOLD 掩盖） |
| 大概率仍有效 | phase3j T09（HALTED 持久化） | 未运行 | 不依赖 RELEASED |
| NOT_VERIFIED | e2e S03、S05（NO_SESSION） | 取决于 Builder 是否在门禁前短路 | 需真实 Builder + 数据，无法纯合成复现 |
| NOT_VERIFIED | e2e S00（实时网络） | — | 需联网取数 |
| 未运行（正式访问） | phase3j T12、phase3k K13（真实工作区探针） | — | 触及正式工作区，禁止 |

## 2. 失效场景 → 合成负向测试
文件：`tests/test_h3_phase3jk_negative_recontract.py`（68 项）。全新 `tmp_path`，假模块驱动 `run_builder_gated.main()`；门禁/ER 哈希按“已登记一致”处理，连续性闸门全部通过（= 旧场景里的“数据有效”）。

来源（7 个）：K12、e2e S15/S01/S04b/S09a、rerun3j T01/T08。
合成 HOLD 链场景（8 个，覆盖指令要求的 5 类）：

| 指令类 | 场景 id | 构造 | chain_verify |
|---|---|---|---|
| 1 合法格式 RELEASED | 1_legal_format_released | 照旧脚本写法 chain_append HOLD + RELEASED(by=TEST FIXTURE) | ok |
| 2 重新计算完整哈希 | 2a_recomputed_full_chain_released / 2b_regenerated_whole_file_released | 从创世重算 / 整份重生成 | ok |
| 3 未链接 RELEASED | 3_unlinked_released | 直接追加无 prev/hash 的行 | 失败 |
| 4 旧 RELEASED | 4a backdated / 4b replayed（另一条链的记录重放）/ 4c 截尾使旧 RELEASED 复现 | | 4a ok、4b 失败、4c ok |
| 5 检查点匹配但入口未实现 | 5_checkpoint_matching_entry_not_implemented | 链尾哈希写入 offline_checkpoint.json 等 3 个模拟检查点文件 | ok |

56 项矩阵（8 场景 × 7 来源）每项都断言：
1. `hold_state() == "HOLD"`；2. 没有打开 full 写窗口（LG.issue 只出现 halts）；3. `LP.unlock` 0 次；4. Builder 账本执行器 0 次；5. 无订单/成交事件，无 orders.jsonl / fills.jsonl；另：10 条 WAITING_DATA，原因含 operator HOLD；continuity_gate.json 中 operator_hold=HOLD、passed_versions=[]。

辅助项：夹具自检 ×8（确认链确实具备所声称的性质、链尾确为 RELEASED，防止“夹具坏了才 HOLD”）；仍有效语义 K11/S14（只有 HOLD 的链 → 阻断）；替身自检（直接调用假执行器能检测到 8 笔事件，不经过任何 RELEASED 路径）；新增契约文件中不存在正向 RELEASED 断言；入口 `hold_state` 源码无 `return "RELEASED"`。

## 3. 红灯（H3_TEST_RED_RUN.log）
- R1 修复前入口：56/56 场景矩阵失败（全部被放行），另入口源码检查失败；共 59 失败。
- R2 变异“承认整链有效的 RELEASED”：42 项失败（6 个整链有效场景 × 7）；3_unlinked 与 4b_replayed 仍为 HOLD（链本身无效）。共 45 失败。
- 绿灯：139/139 通过（H3_TEST_GREEN_RUN.log）。

## 4. 局限与 NOT_VERIFIED
- 7 个来源共用同一合成门禁层 harness：**只复现了“本地 RELEASED 是否放行”这一门禁层语义**。各来源自身的数据侧细节（多日补成交、半日收盘、重新取数对照、SPY 版本处理）没有复现 → NOT_VERIFIED。
- 用真实 Builder + 合成行情 + 合成 DB 的端到端复现 → NOT_VERIFIED（旧 harness 复制正式数据与 DB）。
- e2e S03/S05、S00；phase3j T12、phase3k K13 → 见上表。
- 旧脚本本身未修改、未运行；它们作为旧契约的历史记录保留。其中正向场景在 H3 下若被运行会失败，这是预期结果。
