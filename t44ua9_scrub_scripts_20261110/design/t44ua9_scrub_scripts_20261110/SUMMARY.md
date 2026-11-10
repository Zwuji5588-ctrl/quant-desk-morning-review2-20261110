# t44ua9 总结：本地敏感数据清理 + 三个脚本去除 seed_real_holdings + H01/G01 诊断

基线：已验收归档 f60e6326；正式 HEAD 7c3e4b7，HOLD；未运行 Builder；未打开正式 DB。
分支：sprint/t44ua9-scrub-scripts-20261110（自 8ff85d2）：4bee1bb 测试先行 → 1b8429f 脚本 → b0b0805 伴随文件/S1 → 60ff339 文档清理 → dfc3ebe 删除 6 个追踪压缩包 → 文档提交。

| 交付（指令第八节） | 文件 |
|---|---|
| 本地清理清单与结果 | 01_LOCAL_CLEANUP_INVENTORY.md |
| Git 历史敏感数据分布 | 02_GIT_HISTORY_DISTRIBUTION.md |
| 独立历史重写方案（未推送） | 03_HISTORY_REWRITE_PLAN.md |
| 三个脚本修改前后 SHA256 | 04_SCRIPTS_SHA_AND_DESIGN.md |
| 测试结果 | 05_TESTS.md |
| H01/G01 根因诊断 | 06_H01_G01_DIAGNOSIS.md |
| 完整回归差异 | 07_REGRESSION_DIFF.md |
| 检测方法 | 08_DETECTOR_METHOD.md |
| t44ua8 对照与 CA-2 补充 | 09_T44UA8_CROSS_CHECK.md、09a_CA2_DESIGN_FREEZE_ADDENDUM.md |
| 正式元数据核对 | 10_FORMAL_METADATA.md |
| 风险与未验证 | 11_RISKS_AND_NOT_VERIFIED.md |
| 归档与扫描 | 12_SECURITY_SCAN_AND_ARCHIVE.md、根目录 ARCHIVE_SHA256SUMS |

验收（第七节）：1–2 脚本不再调用 seed_real_holdings、不默认连接正式库 ✔；3–4 未重新引入真实持仓常量、未生成假持仓 ✔；5 新增 43 项全部通过 ✔；
6 原有测试 0 改动 ✔；7 H01/G01 保持原样（仍失败）✔；8 正式 DB/WAL/SHM 未打开 ✔；9 HOLD/gate/ER/32 账本未改 ✔；10 未运行 Builder ✔；11 费用 $0 ✔；
12 新归档与 ZIP 扫描 —— 见交付报告。
完成**不代表**历史已重写、GitHub 旧 SHA 已清除、CA-2 已实施、第三阶段已验收、HOLD 已解除、Builder 或真实交易已授权。等待 ChatGPT 审核。
