# 独立复建报告（硬链接场景）

脚本：`tools/w1_independent_hardlink_rebuild.py`（仅标准库）。**不复用修复中的任何辅助函数**（不调用 _file_identity / _official_identities / is_official_desk_db / refuse_official_db）。
它自建 /tmp 目录、从零建一个合成“正式”库（marker 表 + paper_accounts 一行，与测试文件的建库代码无共享）、在无关目录建硬链接，
**自行**用 os.stat 验证 (st_dev, st_ino) 相同、resolve 路径不同；只把被测模块的 `OFFICIAL_DESK_DB` 常量指向该合成库，
然后通过硬链接路径调用被测系统 `migrate_account_isolation`；前后证据（inode、nlink、size、mtime_ns、文件 SHA256、逻辑转储 SHA256、表、列）全部由脚本自己计算。
脚本对所有路径断言不在 /workspace/quant-desk/db 下；运行时 W1 审计守卫开启（事件日志为空）。

被测代码分别取自 `git archive 5c8b7eb src`（修复前）与 `git archive 0301e3f src`（修复后），在 /tmp 临时目录中导入。

| 被测 | 同 inode（独立验证） | 路径不同 | 结果 | total_changes | 正式替身不变 | 判定 |
|---|---|---|---|---|---|---|
| 修复前 5c8b7eb | 是 | 是 | 迁移成功（绕过） | 1 | **否**（SHA 82e082a5… → f6e4a381…，新增 paper_account_events / paper_ledger_tips） | BYPASS_REPRODUCED |
| 修复后 0301e3f | 是 | 是 | OfficialDatabaseForbidden（database 'main' = …/alias_of_official.sqlite） | 0 | 是 | REFUSED_NO_WRITE |

原始 JSON：logs/30_independent_rebuild_prefix_5c8b7eb.json、logs/30_independent_rebuild_fix_0301e3f.json；控制台：logs/30_independent_rebuild.log。
