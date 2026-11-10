# DEF-H3 后续测试契约整理 —— 迁移说明（独立工作包）

- 指令：`INSTRUCTION_DEF_H3_TEST_CONTRACT_20261110.txt`（sha256 b69f19c314e9d0887acf8edcdd752432f98583a9f00ee2d1182a35e9dd10715f），已全文阅读。
- 分支：`sprint/def-h3-test-contract-20261110`，worktree `/workspace/quant-desk-h3-contract`，基于 aa5a98c331fa413487ef0ff0f4fef736ded00564（DEF-H3 隔离修复提交，未改动）。
- 提交：2f84b5a（契约测试 + 原测试 sha 快照）→ e58ed86（参数化 id 去空格）→ 交付物提交（见 MANIFEST）。
- 时间：2026-11-10 约 16:00–16:20 北京时间（UTC+8）。

> **本工作包完成不代表 H3 正式部署，不代表 HOLD 解除，不代表第三阶段验收通过。**

## 1. 范围与约束执行情况
| 约束 | 结果 |
|---|---|
| 只改测试，不改生产代码（含 run_builder_gated.py） | scripts/、src/ 与 aa5a98c 无差异；run_builder_gated.py sha256 = d342c4ad…7e5 |
| 原测试文件逐字节不变 | 29 个 tests/ 文件 + 5 个旧脚本测试，sha256 全部一致（`original_test_sha/`） |
| 不删除测试 | 0 |
| skip/xfail 数量不变 | 5 → 5 |
| A/B 不选择、不合并 | 两份清单均标 `CANDIDATE - NOT ADOPTED` |
| 不新增正向 RELEASED 测试 | 0（有测试断言此点） |
| 不运行 phase3j/3k/e2e 旧脚本 | 未运行 |
| 不运行 wpr/wpo 正式 DB 测试 | deselect，未运行 |
| 不打开正式 desk.sqlite（含只读） | 未打开；只做 `ls` 目录列表比较 |
| 不运行正式 Builder / 例行任务 | 未运行 |
| 不改正式 HOLD/登记/账本/DB/挂单/账户 | 见第 4 节 |
| 不向 quant-desk 仓库推送、不合并 | 未推送、未合并 |
| 费用 | $0 |

## 2. 新增内容
- `tests/test_h3_contract_A_approved_exception.py`（37 项）——方案 A 候选；
- `tests/test_h3_contract_B_gate_baseline_v2.py`（34 项）——方案 B 候选；
- `tests/test_h3_phase3jk_negative_recontract.py`（68 项）——旧正向 RELEASED 场景的负向重契约；
- `tests/h3_contract_support.py`（辅助，不被收集）、`tests/fixtures_h3_contract/*.candidate.json`（2 份候选清单）。
详见 H3_H01_G01_COMPATIBILITY.md、H3_PHASE3J_3K_TEST_RECONTRACT.md、H3_SYNTHETIC_FIXTURE_INVENTORY.md。

## 3. 红 / 绿 / 全量
| 运行 | 结果 | 日志 |
|---|---|---|
| R1 修复前入口（e04428e 覆盖） | 59 failed / 80 passed（56 场景矩阵 + 入口源码检查 + A/B 符合性） | H3_TEST_RED_RUN.log |
| R2 变异：承认整链有效的 RELEASED | 45 failed / 94 passed（6 个整链有效场景 × 7 + 3 项） | 同上 |
| R3 变异：非白名单门禁文件未授权改一行 | 2 failed / 137 passed（A/B 符合性） | 同上 |
| 绿灯（新契约测试，本分支） | 139 passed | H3_TEST_GREEN_RUN.log |
| 全量回归（同样 deselect 2 项） | 2 failed（h01、g01，既有）, 613 passed, 3 xfailed, 2 deselected | H3_FULL_REGRESSION.log |
| 基线全量 aa5a98c（对照） | 2 failed, 474 passed, 3 xfailed, 2 deselected | logs/10_full_baseline_aa5a98c.log |

逐项对比：删除 0、结果变化 0、新增 139（全部 PASSED，全部在 3 个契约文件内），xfail 集合相同。见 H3_TEST_BASELINE_COMPARISON.md。

## 4. 正式工作区前后检查（不打开 DB）
前快照 16:00:43、后检查 16:09:09（北京时间）。
- HEAD 7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853（master），未变；
- 20 个已修改正式文件 sha256：全部一致；
- HOLD / gate / ER 登记 sha256：全部一致；HOLD 链尾状态 = HOLD；
- 32 个账本 sha256（`/workspace/phase3_work/formal_ledgers_sha256.txt`）：全部一致；
- `db/` 目录列表（desk.sqlite / -shm / -wal 的大小与 mtime）：完全一致；desk.sqlite 未被打开；
- `git status --porcelain`：多出 1 个未跟踪文件 `findings/findings_20261110T080236+0000.jsonl`（16:02:36 北京时间创建，500 字节，加密货币现货价格快照）。**不是本工作包产生的**：它与 00:06、04:09 UTC 的同类文件一致，属于每 4 小时一次的行情侦察例行任务输出；与 HOLD/登记/账本/DB 无关。本包未触碰它。
- 挂单与账户：本包没有任何会写挂单/账户的操作；因禁止打开 DB，未直接读取其内容（以 DB 文件大小/mtime 不变作为间接证据）。

## 5. 需要用户决定
- D-1：方案 A / B（或都不选）；D-2：H01/G01 原测试处置；D-3：是否写正式登记（本包未写）；
- D-4：是否需要用合成 DB 补测 wpr/wpo 两个正式 DB 拒绝测试（可选项，本包未做）；
- D-5：是否把旧脚本中的失效正向场景从旧脚本中正式退役（本包未改旧脚本）。

## 6. NOT_VERIFIED
- 7 个来源的数据侧细节（多日补成交、半日收盘、重新取数对照、SPY 版本处理）——只复现了门禁层；
- 真实 Builder + 合成行情 + 合成 DB 的端到端复现；
- e2e S03、S05（NO_SESSION 是否在门禁前短路）、S00（联网）；
- phase3j T12、phase3k K13（真实工作区探针，未运行）；
- wpr/wpo 两个正式 DB 测试（未运行）。
