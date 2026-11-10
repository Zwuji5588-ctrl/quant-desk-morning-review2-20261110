# Phase 3-6 并行启动交付包（工作流 B/C/D）2026-11-10

- 任务书：00_plan/INSTRUCTION_PHASE3_6_20261110.txt（SHA256 b8986ae86c175ae070c656559bdb2cc4043bb7fb73f50773e63a3e20fe9b1182）
- 首次交付《第三至第六阶段并行启动总计划》：00_plan/PHASE3_6_MASTER_PLAN.md（SHA256 6aa7c70bf56580c27e973f8f9dd39c8a2d78a4a59e3a949676b64fa0baf5f09f）
- 执行后看板：00_plan/TASK_BOARD_20261110.md；提交/文件 SHA256 索引：00_plan/EVIDENCE_INDEX.md
- 正式系统只读复核（前/后）：01_formal_readonly_recheck/
- 增量 git bundle（均需基点 3a079d7，已 git bundle verify）：02_git/
- 各阶段：phase4/ phase5/ phase6/ —— files/（分支内新增文件原样副本）、patches/（format-patch，每个工作包一个）、commit_chain.txt、diffstat.txt、branch_tip.txt
- 安全扫描：03_security_scan/

## 两层校验
1. 包内 SHA256SUMS：逐个文件的 SHA256（不含 SHA256SUMS 本身），解压后执行 `sha256sum -c SHA256SUMS`。
2. ZIP 本身的 SHA256：在包外单独计算并报告（ZIP 无法包含自身哈希）。两者是不同层次的校验。

## 未做的事
不运行正式 Builder、不合并、不推送、不写正式库/账本/订单、不生成 RELEASED、不连接真实账户、不读取任何密钥、费用 $0。第三阶段审计（工作流 A）由另一执行者负责，本包不含其结论。
