# 第三阶段（工作流 A）：模拟交易系统工程验收：总报告

> 工程测试通过 ≠ 生产验收。没有合入正式分支；HOLD 仍然有效；没有运行正式 Builder；没有 RELEASED；没有真实交易，没有用任何密钥；没有推送；费用 $0。被审计分支 `sprint/morning-20261110-review3-hardening` 保持在 3a079d7，没有改动。

## 0. 基线与隔离
- 被审计 tip：`3a079d763d615437fdaaafcdf9956a1feaa3f8ef`，开工时核对一致（`evidence/wp30_baseline_and_worktree.txt`）。
- 验收分支：`sprint/morning-20261110-phase3-acceptance`，从 3a079d7 新建；独立工作树 `/workspace/quant-desk-phase3`；作者 `quant-desk <quant-desk@local>`。
- `reports/phase3/` 下原有的历史文件（forward_ledger/、plan_preregister.json、validation_report.*）一个都没改：本阶段的文件都是新增（`git diff --name-status 3a079d7..HEAD -- reports/phase3` 只有 A）。

## 1. 结论（PASS / WEAK / FAIL / BLOCKED）
| 项 | 被审计 tip 3a079d7 | 验收分支最终代码 2ecb19e | 依据 |
|---|---|---|---|
| 原 42 项测试保留 | **PASS** | PASS（42/42） | PHASE3_WP31_42_TEST_RETENTION_PROOF.md |
| 新增 2 项的说明（44 = 42 + p1t09 + p1t10；48 = 44 + m01–m04） | **PASS** | — | 同上 §1 |
| 第二轮 3 处测试修改（HOLD 夹具 / _save 时钟 / b11） | **PASS**（没有放宽断言） | — | 同上 §4 |
| P0-A 时间回拨入口 | **PASS**（有 DEF-A1） | **PASS** | PHASE3_PATCH_REVIEW_MATRIX.md §2 |
| P0-A 上游残留（sched_data 的 QD_NOW_UTC → meta 抓取时间） | — | **BLOCKED**（DEF-A3，已登记的闸门文件） | PHASE3_DEFECTS_AND_RISKS.md |
| P0-B 状态传播（晨报 banner / registry / job_runs） | **WEAK** | **WEAK** | 晨报内部传播 PASS；下游 brief_lookup 和退出码有缺口（DEF-B1/B2，BLOCKED）；仓库外的调度器 NOT VERIFIED |
| P1-T 自由文本价格 / 日期 / 标的 / 盘中 / 历史价 | **FAIL**（DEF-T1：带日期的错误整数收盘价 → CONSISTENT） | **WEAK**（DEF-T1..T5 已修；仍是启发式） | 矩阵 §2；a01–a12 |
| P1-H HOLD 哈希链 | **WEAK** | **WEAK / BLOCKED**（DEF-H1/H2 需要外部锚点） | p1h01–09；x02/x03 |
| P1-F 订单 / 成交事件 / 成交订单数 / 成交数量 | **FAIL**（DEF-F1..F3：状态与事件矛盾时仍“已证明”；超额、负数量） | **PASS**（单元 / 集成层面）；生产上非零成交 NOT VERIFIED（R3-2，BLOCKED） | f01–f09；p1f01–13 |
| PATCH 2/5–5/5 代码、测试、证据 | 证据真实 **PASS**；代码见上 | — | 矩阵 §1；全量 373 和变异 35/36 独立复现 |
| 全量测试 | 373 passed（退出码 0） | **395 passed, 3 xfailed**（退出码 0） | PHASE3_TEST_LOG_INDEX.md |
| 变异测试 | Q01–Q36：35/36（Q21 等价） | Q01–Q36：35/36；P01–P18：**18/18** | PHASE3_PRE_POST_TEST_COMPARISON.md §5 |
| 真实晨报回放（副本） | INCONSISTENT 6/14/2/17 | INCONSISTENT 6/14/2/17（条目相同） | 同上 §6 |
| 独立恢复测试 | **PASS**（tip / tree MATCH；373 passed） | 第三阶段包另外核对 | PHASE3_INDEPENDENT_RESTORE_REPORT.md |
| 正式系统只读复核 | **PASS**（desk.sqlite 的变化来自 04:08Z 的例行采集 job 38） | — | PHASE3_FORMAL_READONLY_RECHECK.md |
| 安全（只读） | — | gitleaks：没有泄露；bandit：1 个 High，在测试工具的 `shell=True` 里 | evidence/wp36_* |
| **第三阶段总体** | **FAIL**（P1-T、P1-F 有 fail-open 缺陷） | **WEAK**：工程层面可以继续推进，但 DEF-B1/B2/H1/H2/A3 等待批准，P1-T 仍是启发式，生产行为没有验证 | — |

**不放行：** 没有合入，没有解除 HOLD，也不启动正式前瞻模拟。第三阶段没有达到 PASS，第四阶段只能继续做隔离准备。

## 2. 等待用户决定的事项（BLOCKED，需要明确批准）
1. DEF-B1：让 `brief_lookup.py` 把 consistency.status 也纳入判断（不是 CONSISTENT 就返回“尚未验证”、退出码 1）。这会改变 verify_first_run / e2e 链的约定。
2. DEF-B2：save_brief / morning_brief 在 NOT_VERIFIED / INCONSISTENT 时返回非零退出码（需要和例行调度器一起改，防止重试产生重复晨报）。
3. DEF-H1/H2：HOLD 写入方在每次运行目录或单独的锚点文件里记录链尾 hash（改 HOLD 写入路径）。
4. DEF-A3：sched_data 在设置了 `QD_NOW_UTC` 但没有设 `QD_FIXTURE_DIR` 时拒绝写正式数据，或者在 meta 里标出模拟时间（改已登记的闸门文件）。
5. R3-2：Builder 每次运行输出 `orders` / `fill_events`。
6. 是否把验收分支的修复合入正式（需要另行审计并批准，还要重新适配正式的 morning_brief）。

## 3. 改动登记（提交、分支、路径、SHA256）
分支 `sprint/morning-20261110-phase3-acceptance`（基于 3a079d7）。
| 提交 | 内容 |
|---|---|
| 5846dc3ed8489db38be4d5555f0e032aa078407e | WP3-1：42 项保留性证明（AST 脚本、archive 运行脚本、证据） |
| 16f41b31318b19ccd68e9a766af44d692e9dc184 | WP3-2 红灯：缺陷测试（DEF-T1..T4、F1..F5、A1；B1/H1/H2 用 strict xfail） |
| ad868a3e4f19cbecc813fd941d29cb9616fffc2b | WP3-2 修复：DEF-T1..T4、F1..F5、A1；回放脚本加 `--out`；第三阶段变异脚本 |
| 692a287cecf1c1dc1a4d84239036035f990d98ff | WP3-3：补杀测试（P02/P04/P05/P07/P08/P15）+ 证据 |
| 9e2c15bfa20a3397bcac0a14d888f6d5fa59951e | WP3-3 红灯：DEF-T5（a12） |
| 2ecb19ea12d2ad77198819921d728d98089dd9ed | WP3-3 修复：DEF-T5 |
| （本报告所在的提交，及之后只放最终复核日志的提交） | 报告 + 证据；SHA 见包内 `01_git/commit_chain.txt` |

代码 / 测试 / 脚本文件（最终 tip 时的内容；sha256 = 文件内容，blob = git 对象）：
| sha256 | git blob | 文件 | 性质 |
|---|---|---|---|
| d1f0a51423472e3ac032c002b36262d8fe32cb805be6947ba6c872a95127b7d8 | e0adb7f6 | src/paper/brief_facts.py | 生产代码（修复） |
| 723185b39d8330a516dbc62d01dbb01e3ecdf9415de67e0da936183c90c550f1 | 4e18807c | scripts/save_brief.py | 生产代码（DEF-A1） |
| 39ad646e02a1f7a059ca4e9239268974b904a536f4e1ea5d8f576fd9f0556b61 | 233acbbb | src/jobs/morning_brief.py | 生产代码（显示成交数量） |
| a952ac907698cf6b785a5b483254e4e2367c98d4cad65c47c971912410549015 | 83db216e | scripts/morning1110_review3_brief_replay.py | 工具（可选 `--out`，默认行为不变） |
| 16f5d75692a8a8ffcbe72be653e91d09c0b3b0bfe35efcfc33cdaa5ded0970fb | 667627f4 | tests/test_phase3_acceptance_defects.py | 新测试（25 项） |
| f2e74b8456fc4b15195f8115935bb1eaf9dc75ff0e01ab7ec8dbb2bff656aede | 3b68a411 | scripts/phase3_acceptance_mutation.py | 工具 |
| bab50fc1ca52a2f79171de0c96231db3315e491e3455e6637753f85dd5168651 | 7c699900 | scripts/phase3_test_retention_ast.py | 工具 |
| c0a0ca0965faa7da7bc518f2b948461d729965c32902bb1993ba1a4e44a1558c | b9fb28fb | scripts/phase3_archive_pytest.sh | 工具 |
| 36a826b12b2e9ded2571c58e1f1be9b700a1ffc4ac335e271c910d11ec8cf87c | d5f6503a | scripts/phase3_run_logged.sh | 工具 |
| 见包内 01_git/code_hashes.txt | — | scripts/phase3_independent_restore.sh、scripts/phase3_formal_recheck_readonly.sh | 工具（随本报告提交） |

没有改动的范围：订单生命周期模块（p1f13 逐字节核对 order_txn / partial_fills / engine / idempotency 与 c194df0 一致）、UNKNOWN 语义、DSR 0.95、陈旧检查、Nasdaq 日期检查、HOLD 写入、闸门文件（sched_data / run_gate / candle_closure）、正式仓库和所有正式数据。

## 4. 报告索引
- `PHASE3_PATCH_REVIEW_MATRIX.md`：补丁审查矩阵
- `PHASE3_PRE_POST_TEST_COMPARISON.md`：修复前 / 修复后逐项对照
- `PHASE3_WP31_42_TEST_RETENTION_PROOF.md`：原 42 项保留性证明
- `PHASE3_TEST_LOG_INDEX.md`：全量与专项日志索引（命令 / 开始 / 结束 / 时长 / 退出码）
- `PHASE3_DEFECTS_AND_RISKS.md`：没解决的缺陷和风险
- `PHASE3_FORMAL_READONLY_RECHECK.md`：正式系统只读复核
- `PHASE3_INDEPENDENT_RESTORE_REPORT.md`：独立恢复测试
- `evidence/`：全部原始日志和 JSON

## 5. 工作包
| 工作包 | 内容 | 提交 | 测试 | 报告 | 结论 |
|---|---|---|---|---|---|
| WP3-1 | 42 项保留性证明 | 5846dc3 | wp31_* | RETENTION_PROOF | PASS |
| WP3-2 | 缺陷测试（红）+ 修复（绿） | 16f41b3 / ad868a3 | wp32_* | DEFECTS_AND_RISKS、MATRIX | 已修 11 项；4 项 BLOCKED |
| WP3-3 | 全量 / 专项 / 变异 / 回放 + 补杀测试 + DEF-T5 | 692a287 / 9e2c15b / 2ecb19e | wp33_* | PRE_POST、LOG_INDEX | 全部通过；变异 18/18 和 35/36 |
| WP3-4 | 独立恢复 | （脚本随文档提交） | wp34_* | RESTORE_REPORT | PASS |
| WP3-5 | 最终代码的最终复跑 | — | wp35_* | PRE_POST | 395 passed + 3 xfailed |
| WP3-6 | 安全（只读） | — | wp36_* | LOG_INDEX | 没有泄露 |
| WP3-7 | 正式系统只读复核 | — | wp37_* | FORMAL_RECHECK | PASS |

## 6. 交付包
`/workspace/phase3_pack/phase3_acceptance_pack.zip`（sha256 写在同目录 `.sha256` 文件和最终回报里）。包内有 SHA256SUMS、增量 bundle（3a079d7..tip，不含完整历史）、补丁、报告、证据、改动文件。不含数据库、real_holdings、密钥。
