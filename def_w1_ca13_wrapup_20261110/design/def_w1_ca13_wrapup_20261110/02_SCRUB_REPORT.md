# db.py 清理报告（scrub）

## 修改
- `src/common/db.py`：`seed_real_holdings()` 中的硬编码持仓常量（5 行元组）**已删除**；
  函数现为 **失败关闭（raise）**：抛出新的 `RealHoldingsSeedRemoved(RuntimeError)`，不在 `conn` 上执行任何语句、不写入；
  不提供任何替代或占位数据。
- 选择 raise 而不是 no-op 的原因：`scripts/init_desk.py` 在调用后会把 `real_holdings` 表导出到
  `real_holdings/snapshot.json`；若改为静默 no-op，在新库上运行会把该快照覆盖为空列表，形成“看似成功”的无声数据变更。
  raise 让调用方显式失败。
- 保留：`real_holdings` 表结构（SCHEMA 不变；注释中的 `binance_spot | binance_stocks | other` 是场所名而非持仓）；
  t44ua7 的 CA-1 修复（`init_db` 在 `executescript(SCHEMA)` 前拒绝正式库）未改动。
- 受影响调用方（未修改，现在会在该处抛出 `RealHoldingsSeedRemoved`）：`scripts/init_desk.py`、
  `scripts/paper_smoke.py`、`scripts/validate_paper_engine.py`。测试中没有调用它的地方。
- 测试：`tests/test_def_w1_ca13_wrapup.py::test_W1/W2/W3`（W2 用 AST 检查函数体无数值常量、无元组/列表、
  无 execute/executemany/commit 调用、无 INSERT；测试中不包含任何持仓数值）。

## 扫描（本轮新分支 tip db4bf69，扫描模式为 4 个 8 位小数数量 + BNB 元组 + CNY 合计；结果只列路径，不打印数值）
- `src/common/db.py`：**0 处**（清理完成）。
- 新分支中仍含这些数值、**本轮未修改**（不在“仅清理 db.py”的授权范围内）且**不进入新归档 / 新 ZIP** 的已跟踪文件：
  - `RULES.md`（持仓清单与合计）
  - `README.md`、`docs/ARCHITECTURE.md`（仅 CNY 合计约数）
  - `real_holdings/snapshot.json`（自 Phase1 提交 55d2885 起被跟踪）
  - `reports/PHASE1_STATUS.json`
  - `reports/phase3_handoff/wpE2E_evidence/synth_crypto_collect/src/common/db.py`（旧 db.py 副本）
  - `design/def_w1_ca1_ca3_20261110/14_ARCHIVE_AND_FRESH_CLONE_VERIFY.md`（t44ua7 文档，仅 CNY 合计约数）
  - 另：`data/snapshots/*`、`reports/phase3_stress/raw_*`、`reports/phase3k/yf_raw/*` 中的匹配为行情价格中的
    巧合数字（只有 CNY 合计约数这一短模式命中），不是持仓数据。
- 新归档目录 `design/def_w1_ca13_wrapup_20261110/`：0 处。其中两份文件做了遮盖（见下）。
- 远端其余 11 个归档分支：tip 与全部历史提交 0 处（见 01_DELETION_EVIDENCE.md）。
- 新归档的可达历史：孤儿分支、单一提交（无父提交），因此不含任何敏感提交（上传后在新 clone 中复核，见 13_SECURITY_SCAN.md）。

## 遮盖（redaction；遮盖与扫描工具只保存在本地 `/workspace/t44ua8/tools/`，因为它们的匹配模式本身就包含持仓数值，故不纳入仓库 / 归档）
- `01a_SRC_DIFF_6b60384..db4bf69.patch`：5 行被删除的常量行替换为 `<REDACTED: …>`（因此该 patch 不能直接 `git apply`；
  真实 diff 以 git 中的提交为准）。
- `logs/05_red_tests_586117a_on_6b60384_code.log`：1 行（红测阶段 pytest 打印的旧函数源码）。

## 仍含该常量的本地副本（按指令只报告、未删除）
- `/workspace/t44ua7/def_w1_ca1_ca3_remediation_pack_20261110.zip`（sha256 39b03c22…；本轮未再上传、未转发）
- `/workspace/t44ua7/upload/tree`（包括其 `.git`，内含提交 3764bc25）
- 用户附件目录中的 `39b03c229047….zip`
- 所有本地 worktree 及正式仓库 `/workspace/quant-desk` 的 `src/common/db.py`（自 Phase1 起）以及上面列出的已跟踪文件
- 所有本地分支的 git 历史（包括本轮新分支 sprint/def-w1-ca13-wrapup-20261110 的祖先提交）
- 本轮本地产物：`/workspace/t44ua8/work/fix_src_draft.patch`（删除行）、`/workspace/t44ua8/tools/` 中的扫描/遮盖工具（匹配模式）、本地分支中的提交 491fe35（曾包含遮盖工具，已在下一个提交中移除；未推送）、本轮会话日志。
- GitHub 端：已删除分支的提交仍可按 SHA 访问（见 01）；任何缓存、克隆或下载副本都不受本次删除影响。
