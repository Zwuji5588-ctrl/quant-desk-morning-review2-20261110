# 归档分支 archive/remediation-design-20261110（孤儿分支，只含文件）

- 内容：第三至第六阶段缺陷整改**设计包**（中文），以及非生产的复现测试和证据日志。**不含生产代码改动。**
- 来源（仅本地，未推送）：分支 `sprint/remediation-design-20261110`，tip `e04428e2d32291d75948f265b075e90bd8793770`；基于 `3b715fe7f9f3c1939c38b0c9a75fef2151188fd9`（= 归档 archive/phase3-acceptance-20261110 中 bundle 的头）。
- 映射：`remediation_design_20261110/<文件>` 对应本地 `e04428e2d32291d75948f265b075e90bd8793770:design/remediation_20261110/<文件>`，逐字节相同；sha256 见 `remediation_design_20261110/SHA256SUMS` 和本目录的 `ARCHIVE_SHA256SUMS`。
- 本地 sprint 历史**没有**推送：它含有未改写的 real_holdings 历史。本分支是孤儿提交，与仓库其他分支没有共同祖先。
- 指令原文：`instruction/INSTRUCTION_REMEDIATION_DESIGN_20261110.txt`（sha256 da522ac151539963d66e10ddd1d3d591f0eb86a3a572bd0baa39935d76a37903）。
- 不含 sqlite / WAL / SHM / real_holdings / 快照 / 数据库 / 凭证；上传前后都做了 gitleaks 加路径和正则扫描（见 `upload_checks/`）。
- 约束：HOLD 保持；没有合并；没有运行正式任务；正式库、账本、pending、账户都没有改动；$0。
