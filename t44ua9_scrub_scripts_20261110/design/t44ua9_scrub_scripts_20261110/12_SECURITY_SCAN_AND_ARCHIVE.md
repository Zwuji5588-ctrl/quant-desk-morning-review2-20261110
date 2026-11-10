# 12 新归档与 ZIP 的敏感信息扫描

归档目标：Zwuji5588-ctrl/quant-desk-morning-review2-20261110（私有）的**新**孤立分支 `archive/t44ua9-scrub-scripts-20261110`（不 force，不改其他分支）。
内容：3 个脚本、新测试、清理后的跟踪文档（README、RULES、ARCHITECTURE、real_holdings/README.md、PHASE1_STATUS.json、wpE2E 副本 db.py、
def_w1_ca1_ca3 文档 14 与 SHA256SUMS、两个 REMOVED_IN_t44ua9.md）、本设计目录、指令副本及其 sha256；根目录 MANIFEST.md 与 ARCHIVE_SHA256SUMS。
本地检测工具（含 filter-repo 脚本）不放入归档。

上传前候选树扫描（`logs/security_scan_pre_upload_candidate.txt`）：
- gitleaks 8.30.1 dir：no leaks found。
- 内容正则（令牌/私钥/密钥赋值/助记词）：无命中；SQLite 文件头：无；压缩包：0 个。
- 敏感路径：只有 real_holdings/README.md（空状态说明，无数值）。
- holdings_detector：56 个文件，0 命中，0 个价格巧合。
- real_holdings 字样只出现在说明文字、表名、测试断言（表为 0 行）与扫描日志路径中。
最终树与 ZIP 的扫描、推送后全新克隆逐文件 SHA256 核对结果在交付报告中给出（本文件写入时尚未推送）。
