# MANIFEST — t44ua11 A 类工作树清理 + Git 历史重写最终方案（报告与无敏感对照表）

- 来源：本地分支 sprint/t44ua11-a-cleanup-rewrite-design-20261110 @ 06cf41c1e9af5ff0575286c0e0ef385a506e8c59。该分支从 3d4b4de 拉出，只新增本目录。
- 指令：INSTRUCTION_t45ua1_20261110.txt，sha256 07996131864d57df2a5f1b53da263f40639c2ff4aae1ba7d61de63152ec1644d。指令原文不在本归档中。
- 内容：
  - 7 份报告和 SHA256SUMS；
  - tables/ 中的 3 张表：B/A 组旧→新提交对照预览、33 个 ref 对照、固定 SHA 引用加 B 列。这些表只含 SHA、路径和行号，不含文件内容。
- 不含：
  - 工作树逐文件清单；
  - 保存的日志；
  - 检测工具；
  - 隔离镜像；
  - bundle、tarball、数据库、持仓快照；
  - 任何持仓数值。
- 本轮只删除了 20 个 A 类工作树（分支保留）。本轮没有重写共享仓库历史，没有 force，没有推送正式仓库，也没有解除 HOLD。
- 逐文件 SHA256 见 ARCHIVE_SHA256SUMS。
