# 旧正向 RELEASED 场景退役清单（只列清单；**旧脚本未修改、未运行、未删除**）

依据：H3（aa5a98c）之后 `hold_state()` 恒为 HOLD；在 DEF-H1/H2（外部锚点 / 离线检查点）实现前不存在任何本地放行路径。
以下 10 个场景都以“在临时副本里追加一条形式合法的 RELEASED 记录即可放行”为前提，因此在 H3 下失效。它们会复制正式数据/DB，本轮禁止运行。
对应的负向测试位于 `tests/test_h3_phase3jk_negative_recontract.py`（上一工作包，68 项；“8 个合成 HOLD 链场景 × 7 个来源”的矩阵，来源 id 见下表）。本包**不新增**任何正向 RELEASED 测试。

| # | 原脚本位置 | 旧测试预期 | H3 下为何失效 | 新负向测试对应 | 尚未复现的数据侧细节 | H1/H2 完成后是否需要重新设计正向场景 |
|---|---|---|---|---|---|---|
| 1 | `scripts/phase3k_tests.py:94-95` K12_gated_positive_control（`setup()` 默认 release=True） | 门控路径在 11-04 开盘成交 8 笔，之后权限重新上锁 | 依赖副本中的 RELEASED；现恒 HOLD → 10 条 WAITING_DATA、0 成交 | 来源 `K12_gated_entry_still_works_when_released` × 8 场景 | 8 笔挂单在 11-04 开盘的真实撮合价格、权限重新上锁（LP.lock）在真实 Builder 中的时序 | 是：改为“经外部锚点验证的放行 → 成交”，放行凭据须来自 H1/H2 机制 |
| 2 | `scripts/e2e_sim.py:147-153` S01_multi_day_catchup_nov4_nov5 | 10 PROCESSED；挂单 11-04 开盘先成交，后续 11-05 开盘，按日期顺序 | 同上 | 来源 `e2e_S01_multi_day_catchup` | 多日补跑的 bar 顺序、跨日成交时序、交叉核对一致 | 是 |
| 3 | `scripts/e2e_sim.py:156` S02_repeat_run | 10 NO_NEW_COMPLETE_BAR、0 新成交（依赖 S01 先成交） | 前置 S01 不再成交；“无重复成交”需在可放行状态下验证 | 无直接对应（门禁层矩阵已覆盖“0 成交”；重复运行幂等性未覆盖） | 重复运行幂等（不双重成交） | 是（随 S01 一起） |
| 4 | `scripts/e2e_sim.py:165` S04b_early_close_final | 11-27 半日 10 PROCESSED | 同上 | 来源 `e2e_S04b_early_close_final` | 半日交易日历、提前收盘 bar 的完整性判定 | 是 |
| 5 | `scripts/e2e_sim.py:173-176` S07_price_mismatch_nvda_open_0.5pct | 8 个 NVDA 账本 WAITING_DATA；SPY_trend 一致时**可处理** | “可处理”部分依赖放行 | 未单列来源（门禁层矩阵中所有版本均被阻断已覆盖阻断部分） | NVDA 开盘价 0.5% 偏差检测、SPY 独立处理 | 是（阻断部分仍有效） |
| 6 | `scripts/e2e_sim.py:182` S09a_refetch_control_complete_nov4 | 重新取数后的完整 11-04 bar 被接受 → 10 PROCESSED、8 成交 | 同上 | 来源 `e2e_S09a_refetch_control` | yfinance 夹具重新取数路径、原始缓存保持 11-03 | 是 |
| 7 | `scripts/e2e_sim.py:224-228` S15_HOLD_released_in_copy_only | 副本中解除 HOLD → 10 PROCESSED、8 成交、之后重新上锁 | 场景本身就是“本地放行”，H3 后定义上不可能 | 来源 `e2e_S15_HOLD_released_in_copy_only` | 无（场景语义已被 H3 否定） | 是：只能以 H1/H2 的正式放行凭据重新定义 |
| 8 | `scripts/phase3k_rerun_3j.py`（第 15 行追加 TEST-ONLY RELEASED）→ `scripts/phase3j_gate_tests.py:100` T01_normal_catchup_fill_nov4_open | 11-04 开盘补成交 | 依赖追加的 RELEASED | 来源 `rerun3j_T01_normal_catchup_fill` | 真实 Builder 补成交路径 | 是 |
| 9 | 同上 → `phase3j_gate_tests.py:101` T02_repeat_run_no_double_fill | 重复运行无重复成交 | 前置 T01 不再成交 | 无直接对应（同 #3） | 幂等 | 是 |
| 10 | 同上 → `phase3j_gate_tests.py:122` T08_fill_day_open_mismatch_NVDA（`_allow_ok`，SPY 可处理） | NVDA 阻断、SPY_trend PROCESSED 2 | “SPY 可处理”依赖放行 | 来源 `rerun3j_T08_spy_may_process` | 成交日开盘价不一致检测、SPY 处理 | 是（阻断部分仍有效） |

## 处理建议（均需用户批准，本包不执行）
1. 在旧脚本中把这 10 个场景标记为“H3 后失效的历史证据”（加注释或拆分到 legacy 目录），**不删除**，保留其历史输出文件。
2. H1/H2 实现后，以“外部锚点验证通过的放行凭据”重新设计正向场景，只在合成副本中运行；放行凭据的生成与核验必须走正式机制，不能再是本地追加 RELEASED。
3. 数据侧细节（上表第 6 列）需要能在**不复制正式 DB** 的前提下用合成行情 + 合成 DB 重建 Builder 端到端环境，目前 NOT_VERIFIED。
