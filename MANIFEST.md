# 归档 MANIFEST — archive/def-w1-ca13-wrapup-20261110（t44ua8，2026-11-10）

- 类型：孤儿分支，单一提交，作者 Grok Bot <grok-bot@users.noreply.github.com>，无父提交、与仓库其他分支无共同历史。
- 源：本地分支 sprint/def-w1-ca13-wrapup-20261110 @ 8ff85d24e6574201f9e6acbb5590dc2e15db7e51（代码 tip db4bf69）。
- 内容：`def_w1_ca13_wrapup_20261110/` 下为设计文档 / 证据 / 日志 / 工具（`design/def_w1_ca13_wrapup_20261110/`）、7 个源文件快照、4 个测试文件；`instruction/`（指令缺失说明）；
  `upload_checks/`（上传前扫描；持仓数值扫描工具因其匹配模式包含数值，只保存在本地，不纳入归档）；`ARCHIVE_SHA256SUMS`（除自身外所有文件）。
- 不包含：任何数据库文件；硬编码持仓数值（已从 db.py 删除；归档中的 2 份文件做了遮盖，见 02_SCRUB_REPORT.md）；
  t44ua7 文档 14_ARCHIVE_AND_FRESH_CLONE_VERIFY.md（含持仓合计约数，未纳入）；旧 ZIP 39b03c22…（**未再上传、未转发**）。

## 关于删除的准确说明（必读）
- 2026-11-10 19:51:54（UTC+8）已用普通 `git push --delete` 删除远端分支 `archive/def-w1-ca1-ca3-remediation-20261110`
  （删除前 SHA 3764bc253fe7f58d0d2a25d994583bddad8e1ae2，其中 db.py 含硬编码持仓）。证据见 `def_w1_ca13_wrapup_20261110/design/def_w1_ca13_wrapup_20261110/deletion/`。
- **删除分支并不保证数据已从 GitHub 移除**：删除后，GitHub API 仍按 SHA 返回该提交（悬空提交仍可通过 SHA URL 访问），
  直到 GitHub 自行垃圾回收；GitHub 的缓存视图、任何 fork（删除时 forks_count 为 0）、任何人已有的 clone / 下载 / 本地副本都**不受**删除影响。
  彻底清除需要向 GitHub Support 申请，本轮未执行。
- 本地仍存在含该常量的副本（旧 ZIP、t44ua7 上传树及其 .git、用户附件、各 worktree / 正式仓库中的 db.py 与若干已跟踪文档、本地 git 历史），
  按指令只报告、未删除，清单见 02_SCRUB_REPORT.md。

## 结果摘要
- PART 1 删除完成；其余 11 个远端归档分支逐字节不变。
- db.py：seed_real_holdings 失败关闭（RealHoldingsSeedRemoved），不写入任何数据，SCHEMA 与 CA-1 修复保留。
- partial_fills：refuse_official_db 先于自身任何语句；未加调用方事务拒绝。
- CallerTransactionOpen：migrate_paper_idempotency + 4 个 order_txn 入口。
- engine.py：评估 check_same_thread=True 后结论为不需要，未修改。
- p1f13：版本化冻结迁移，fail closed。
- 回归：1035 passed / 2 failed（h01、g01，与基线相同）/ 3 xfailed；基线 1009/3/3；无新增失败。
- 正式环境：HEAD 7c3e4b7、HOLD、gate、ER、32 个账本、20 个已修改文件、db stat 前后不变；数据库从未打开。
