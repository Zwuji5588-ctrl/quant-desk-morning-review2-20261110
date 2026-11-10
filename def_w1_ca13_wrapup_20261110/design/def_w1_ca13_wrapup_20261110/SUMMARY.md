# DEF-W1 CA-1/CA-3 收尾（t44ua8，2026-11-10）

分支 `sprint/def-w1-ca13-wrapup-20261110`（基于 6b60384 / 代码 7bbdb55），本地提交 586117a → 02ef156 → c999684 → bcbc585 → db4bf69（+ 本文档提交）。
未合并、未推送到 quant-desk；未运行正式 Builder；未打开正式数据库。

| 文件 | 内容 |
|---|---|
| 01_DELETION_EVIDENCE.md + deletion/ | PART 1：删除 archive/def-w1-ca1-ca3-remediation-20261110 的前后证据 |
| 02_SCRUB_REPORT.md | db.py 清理、扫描、遮盖、剩余本地副本 |
| 01a_SRC_DIFF_6b60384..db4bf69.patch | 生产代码 diff（已遮盖 5 行） |
| 03_FILE_SHA_BEFORE_AFTER.md | 修改文件 sha256 |
| P1F13_MIGRATION.md | p1f13 版本化迁移 |
| F1_F4_HISTORY.md | F1–F4 跨轮次历史 |
| 05_PARTIAL_FILLS_RESULTS.md | partial_fills 拒绝 |
| 06_CALLER_TRANSACTION_OPEN.md | 新异常 |
| 07_ENGINE_CHECK_SAME_THREAD.md | engine 评估（未修改） |
| 08_CA2_DESIGN_FREEZE.md | CA-2 设计冻结（方案 B，未实施） |
| 09_TESTS_RED_GREEN_MUTATIONS.md | 红/绿、变异 13/13 |
| 10_REGRESSION_DIFF.md | 1035 passed / 2 failed（h01、g01）/ 3 xfailed；无新增失败；p1f13 已解决 |
| 11_RISKS_AND_NOT_VERIFIED.md | 未解决风险 |
| 12_FORMAL_METADATA.md | 正式环境元数据前后对比 |
| 13_SECURITY_SCAN.md | 扫描 |
