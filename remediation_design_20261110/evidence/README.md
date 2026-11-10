# evidence 索引
带 `### 命令 / 开始 / 结束 / 时长 / 退出码` 头部的日志，由 `scripts/phase3_run_logged.sh` 或 `scripts/phase3_archive_pytest.sh`（3b715fe 中已有的工具）生成，内容未过滤。
E02、E03 是直接重定向的静态采集（E03 顶部带 UTC 时间）。
`T01_attempt1_INVALID_*` 是作废运行，按原样保留，并在文件末尾追加了作废说明，不作为结论依据。
各日志的含义和北京时间见 `../DESIGN_REVIEW_REPORT.md` 第 3 节。
