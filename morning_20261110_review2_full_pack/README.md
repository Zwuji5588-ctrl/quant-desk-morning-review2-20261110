# morning-20261110 第二轮修正 — 完整交付包（供 ChatGPT 独立审计）

- **最终 Git tip（第二轮最终版本）：`c194df06db9febd04367423198268ed0d2e8270a`**，分支 `sprint/morning-20261110-data-gates`（工作树 `/workspace/quant-desk-morning1110`，HEAD 已逐字核对 = 目标 tip，工作树干净）。
- `ba690a5` 是**第一轮** tip，仅作为本轮补丁的基线（PATCH 1/4 的父提交），**不是**第二轮最终版本。
- 第二轮提交链（旧→新）：ced8829（测试先行，红）→ 43fcf5f（修复）→ 830e99a（补变异存活测试）→ c194df0（三份报告 + 证据）。

## 目录
| 目录 | 内容 |
|---|---|
| 01_git/ | HEAD 核对、完整提交链（全哈希）、`git status --porcelain`、diffstat/numstat、两个 git bundle（ba690a5..c194df0 增量包；完整分支包）及 `git bundle verify` / `list-heads` 输出（均显示 c194df0） |
| 02_patches/ | `git format-patch ba690a5..c194df0` 的 4 个补丁：[PATCH 1/4] ced8829、[PATCH 2/4] 43fcf5f、[PATCH 3/4] 830e99a、[PATCH 4/4] c194df0（未混入第一轮补丁） |
| 03_reports/ | 三份第二轮报告（取自 tip c194df0，与工作树逐字节一致） |
| 04_test_logs_original/ | 第二轮原始测试日志与证据 |
| 05_test_logs_rerun/ | 本次重跑（带命令、起止时间、时长、退出码）+ 26 个变异逐项汇总及存活原因 |
| 06_red_green/ | 红灯重现（ced8829）、绿灯重现（43fcf5f）、绿灯重跑（c194df0） |
| 07_formal_recheck/ | 正式基线只读复核 + 基线清单 |
| 08_instructions/ | 第二轮指令、本次打包指令（INSTRUCTION_3）及其 sha256 |
| 09_test_sources/ | tip 上的测试与变异/回放脚本源码 |
| LOG_PROVENANCE.md | 每个日志是原始还是重跑/重现 |
| SHA256SUMS | 包内每个文件（除 SHA256SUMS 自身）的 sha256 |

## 两层校验（不同层次，不可互换）
1. **内层：`SHA256SUMS`（逐文件）** —— 位于包内，列出包内每个文件的 sha256。解压后在包根目录执行 `sha256sum -c SHA256SUMS`，验证每个文件内容未变。它不能证明 ZIP 文件本身未被替换（攻击者可同时改文件和 SHA256SUMS）。
2. **外层：ZIP SHA256（整个归档）** —— 对 `morning_20261110_review2_full_pack.zip` 整个文件计算的 sha256，**不在 ZIP 内部**（文件不能包含自身哈希），单独保存在 ZIP 旁的 `morning_20261110_review2_full_pack.zip.sha256` 并在交付消息中报告。它验证收到的归档整体与交付时一致；验证通过后再用内层 SHA256SUMS 逐文件核对。

## 约束
未运行正式 Builder；未合并、未推送；未修改正式工作区 /workspace/quant-desk、desk.sqlite、HOLD、32 个账本、8 笔 pending、两个模拟账户；本次未向分支提交任何内容；费用 $0。
