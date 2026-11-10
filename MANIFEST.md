# MANIFEST — t44ua9 本地敏感数据清理 + 三个脚本去除 seed_real_holdings + H01/G01 诊断

- 来源：本地分支 sprint/t44ua9-scrub-scripts-20261110 @ 315f22935ce7435f5bd99fbeb2ee064925efbbf0（自 8ff85d2；未部署、未合并、未推送到 quant-desk）。
- 已验收前一归档：archive/def-w1-ca13-wrapup-20261110 @ f60e6326935a9be7157d9f7387d3ed8b1a30217a（未改动）。
- 正式环境：HEAD 7c3e4b7，HOLD；未运行 Builder；未打开正式 desk.sqlite / WAL / SHM；HOLD/gate/ER/32 个账本未改。
- 指令：t44ua9_scrub_scripts_20261110/instruction/INSTRUCTION_t44ua9_20261110.txt（sha256 86567f8956ab425b8454e5ab6179c0142b63d566e4e3a928540fa5e105a67ed4）。
- 目录：t44ua9_scrub_scripts_20261110/scripts（3 个脚本）、t44ua9_scrub_scripts_20261110/tests（新测试）、清理后的跟踪文档（README.md、RULES.md、docs/、real_holdings/README.md、reports/…）、
  t44ua9_scrub_scripts_20261110/design/t44ua9_scrub_scripts_20261110（交付文档、日志、SHA256SUMS）、t44ua9_scrub_scripts_20261110/instruction。
- 不含：数据库、压缩包、本地检测工具、任何持仓数值。
- 历史重写只在本地独立镜像中试运行，**未推送、未替换正式仓库**；等待 ChatGPT 审核。
- 完成不代表：历史已重写、GitHub Support 已清除旧 SHA、CA-2 已实施、第三阶段已验收、HOLD 已解除、Builder 或真实交易已授权。
- 逐文件 SHA256：ARCHIVE_SHA256SUMS。
