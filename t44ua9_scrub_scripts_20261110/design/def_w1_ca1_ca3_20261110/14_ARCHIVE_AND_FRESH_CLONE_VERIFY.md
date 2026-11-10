# 14 私有 GitHub 归档 + fresh clone 核验
- 仓库：Zwuji5588-ctrl/quant-desk-morning-review2-20261110（isPrivate=true）
- 新分支：`archive/def-w1-ca1-ca3-remediation-20261110` @ `3764bc253fe7f58d0d2a25d994583bddad8e1ae2`，孤儿提交（父提交 0、提交数 1、与其他分支无共同祖先），57 个文件；普通 push（[new branch]），未 force。
- 快照来源：本地 `sprint/def-w1-ca1-ca3-remediation-20261110` @ `6da4b939ac54ab7d3e9356cac440908395876759`（本文件与日志 60 之后又追加了一次提交，只加核验记录）。
- push 前 ls-remote 与工作开始时一致（12 refs）；push 后其他 12 个 ref 未变，只新增本分支。
- fresh clone：ARCHIVE_SHA256SUMS 56/56 OK；包内 SHA256SUMS 40/40 OK；与本地 tip 逐文件比对 51/51 一致；4 个修改文件与 account_isolation.py / path_isolation.py sha 与 02 一致；无数据库类文件；gitleaks、敏感路径、内容正则、SQLite 扫描干净。
- 本地 tip aa5a98c、61b014b、5c8b7eb、544b8bf、50950c4、a4887d2 全部 MATCH。
- **注意（需告知）**：上传的 `src/common/db.py` 是仓库原有源码，其中 `seed_real_holdings()` 含一段硬编码的真实持仓追踪快照（5 个资产的数量与约值，合计金额已遮盖（t44ua9）；无密钥、地址或凭证）。扫描将其列为“real_holdings 文字出现位置”。此前归档分支均未包含 db.py。MANIFEST 中“不含 real_holdings 数据”指数据库 / 快照文件，未覆盖源码中的这段常量——表述不够准确。未做删除或改写（不得 force push）；是否保留由用户决定。
- 详细日志：`logs/60_post_upload_verify.txt`；脚本：`tools/post_verify.sh`。
