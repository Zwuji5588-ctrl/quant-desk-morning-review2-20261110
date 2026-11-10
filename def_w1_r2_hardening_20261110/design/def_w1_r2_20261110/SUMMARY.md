# DEF-W1 第二轮加固 —— 总结（t44ua5）
- 分支 `sprint/def-w1-r2-hardening-20261110`（自 544b8bf，工作树 /workspace/quant-desk-w1r2）。生产改动仅 2 个文件：account_isolation.py（9875b561…→36169208…）、path_isolation.py（828b504b…→2095809f…）。
- 新缺陷：R2-A/B（高）、R2-C/D（中高）、R2-E/N（中）、R2-S（高，流程）、R2-G（低）；修复中发现 R2-K（中，可用性）与 R2-P（更正：迁移有生产调用方）。见 01。
- 红：27 failed（544b8bf 代码）+ N6/N7 2 failed。绿：150 passed。全量：878 passed / 2 failed（h01、g01，与基线相同）/ 3 xfailed；逐项：-1（F01 改名）+43 新增全 PASSED，P2b FAILED→PASSED，xfail 一致。
- 变异：第一轮 31/33（P03、X05 存活）→ 新增 N6/N7 → 第二轮 33/33。
- 独立重建：544b8bf 上 A1/A2/B1/B2/N1 绕过、E1 在调用者事务内写入；修复代码全部拒绝且零写入；对照正常迁移。
- snapshot_official 改为只取元数据；sanitize 测试改用合成正式根 + 内容守卫；GBv2 F01/P2b 改为期望拒绝。
- 守卫：所有运行零事件（仅自检的预期拦截）。正式工作区前后一致，从未打开正式库。
- 完成 ≠ 部署 / B 采用 / H3 部署 / 第三阶段验收 / 解除 HOLD。$0。
