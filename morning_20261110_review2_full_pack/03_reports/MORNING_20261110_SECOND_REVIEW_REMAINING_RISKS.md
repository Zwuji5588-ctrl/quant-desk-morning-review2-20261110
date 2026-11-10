# 2026-11-10 第二轮审阅：剩余风险、未验证事项与正式状态复核

**状态：HOLD 有效，没有 RELEASED 记录。本轮修改全部只在隔离分支上，没有合入，没有推送。**

## 1. 剩余风险
| # | 风险 | 分类 | 说明 / 建议 |
|---|---|---|---|
| S1 | 例行代理撰写的晨报现在没有 `BRIEF_FACTS_V1` 事实块，经 `save_brief.py` 保存时每次都会带 NOT_VERIFIED 横幅 | VALID（有意为之：显式报错，不静默） | 需要修改 Builder 例行提示词，让代理输出事实块（可直接用 `brief_facts.render_facts_block` 的格式）。这是例程配置变更：**BLOCKED（需用户批准）** |
| S2 | 代理正文的扫描只能抓出“抓取时未收盘 K 线的数值”被当作收盘价；其他自由文本错误（措辞、推断）抓不到 | WEAK | Nasdaq 日期的正文扫描是启发式的，只发警告。真实回放里有 1 条误报（11-04 历史证据段） |
| S3 | `scripts/phase3i_brief_tests.py`（不在 pytest 中）原来假定“保存内容与输入逐字相同”；没有事实块时现在会加横幅，该脚本的部分检查会失败 | VALID（行为变更） | 需要按新契约更新该脚本。本轮没有修改，也没有运行（它会整库复制 REAL 并依赖 REAL/.venv） |
| S4 | 夜审的 OK 正向对照（n04）在合成数据上没有产生“通过”或“淘汰” | WEAK | “通过/淘汰 → 待验证”的映射由 n01 纯函数测试和变异 R05、R10 覆盖；集成层面只覆盖了“待验证” |
| S5 | 夜审按**市场**取最严重状态：一个符号过期，整个市场的结果都只作历史参考 | VALID（偏保守） | 这样处理是因为 DSR 试验池覆盖全市场。是否改为按符号处理，由用户决定 |
| S6 | DATA_ERROR 停止前已经创建了 `data/snapshots/<tag>/` 目录（可能为空或只有部分快照） | WEAK | 不会生成报告或结论；残留的目录可以作为审计痕迹 |
| S7 | `fills` 的口径为 ledger_records 中带 fill 的 processed_bars 加上 builder_status.orders_placed | WEAK | 真实成交记录的格式以后可能变化；目前真实运行全部为 0，无法验证非零情况 |
| S8 | 回放用原始存档的写入时间作为旧格式抓取时间（有 15 分钟不确定窗口） | WEAK | 这个近似只影响回放，不影响生产判断，且方向偏保守 |
| S9 | 研究脚本 `run_core_strategies.py`、`phase2_credibility.py` 仍直接使用 `load_ohlcv` | VALID（未修，沿用第一轮的 R3） | 不在本轮范围内 |
| S10 | 正式 7c3e4b7 仍运行旧代码：例程（已于 00:06Z 恢复）下一次的夜审和晨报仍可能出现第一轮发现的问题 | VALID | 合入需用户批准。正式的 `morning_brief.py` 与本分支的基线不同（本分支基于 9a4cb1d，含 WP-T 的 builder_result），合入前要重新做 diff 和适配 |
| S11 | `R02` 等价变异体无法杀死 | VALID（等价） | 无需处理 |
| S12 | 第一轮遗留：Nasdaq 发布滞后只有 1 次观测、静态快照来源不明、经济日历没有来源、SPY 成交量是否为最终值、desk.sqlite 逐字段差异、例程中断原因 | NOT VERIFIED | 见第一轮的 `MORNING_20261110_REMAINING_RISKS.md`（没有覆盖） |

## 2. NOT VERIFIED
- 新代码在真实例程环境（真实网络、正式库）中的运行表现：没有运行过，按约束也不能运行。
- 例行代理改用事实块后的实际效果。
- 修正数据后夜审的 DSR 和分数（没有重跑；数据修复不会让任何策略通过，DSR 0.95 不变）。
- 第一轮遗留的各项（见 S12）。

## 3. BLOCKED（等待用户决定）
- 修改 Builder 例行提示词，输出 `BRIEF_FACTS_V1`。
- 把分支合入正式（需要重新适配正式的 `morning_brief.py`）。
- 第一轮的 Builder 复检或日程调整、经济日历数据源、研究脚本修复范围。

## 4. 最终正式状态复核（只读；原始输出见 `evidence/review2/final_formal_state_verification_review2.txt`）
复核时间：2026-11-10T00:43:28Z（PST 11-09 16:43）。

| 项 | 基线（2026-11-09T23:51:16Z） | 现值 | 结论 |
|---|---|---|---|
| 正式 HEAD | 7c3e4b7f86b3… | 7c3e4b7f86b3… | 一致 |
| hold_registry | 4a2a2ddb…，1 行 HOLD | 4a2a2ddb…，1 行，state=HOLD | 一致；没有 RELEASED 记录 |
| 32 个账本 | formal_ledgers_sha256.txt | `sha256sum -c` 全部通过 | 一致 |
| 补充账本 | supplement | 全部通过 | 一致 |
| 8 笔 pending | 8 | 8 | 一致 |
| 两个账户 | 10000 / 10000，空仓 | 10000 / 10000；paper_orders 0；paper_positions 0 | 一致 |
| desk.sqlite | 867ab049…（基线） | 4349b2c7…，与第一轮复核时相同 | 第一轮之后没有新变化；与基线的差异来自例程 job 37（collectors 00:06Z），不是本任务 |
| 正式 Builder | — | job_runs 最新 id=37（collectors）；基线之后没有任何 Builder 运行 | 没有启动 |
| ER_v1 账本防护拦截记录 | — | `guard_blocks.jsonl` 最后修改于 11-05，本任务期间没有拦截记录 | 没有触碰受保护路径 |
| 正式工作区 | 中途快照 | 只多了例程生成的 `findings_20261110T000642+0000.jsonl`（第一轮已记录） | 本任务没有改动 |

至此停止，等待 ChatGPT 独立审阅。
