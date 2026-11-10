# 09 t44ua8 工作与原指令（/workspace/t44ua8/INSTRUCTION_t44ua8_20261110.txt，sha256 28100a03…）逐项对照

总体：t44ua8 的交付（归档 f60e6326、ZIP 91960d56…、分支 8ff85d2/db4bf69）与原文基本一致。发现以下差距：

| 指令条目 | 差距 | 处理 |
|---|---|---|
| 七 CA-2 设计冻结（方案 B：research.sqlite 研究/审计/实验登记/作业记录；paper_sim.sqlite 模拟账户/订单/成交/持仓/账本/资金曲线；正式 desk.sqlite 继续冻结） | t44ua8 的 08_CA2_DESIGN_FREEZE.md 写了“方案 B”、不导出、两个 10k 空仓账户，但**漏写了三库分工** | 本轮补充 09a_CA2_DESIGN_FREEZE_ADDENDUM.md（只是设计文字，未实施） |
| 五 CA-4 “一个线程一个连接，不允许跨线程共享” | t44ua8 做了 check_same_thread=True 评估并决定不改（07 文档）；因此该规则仍是约定，**运行时未强制**（engine 仍为 check_same_thread=False）；仅 CA_M02（8 线程各自连接）覆盖每线程独立连接 | 记录为残留风险；指令只在“需要修改时”要求最小测试，本轮无授权修改 engine |
| 四 F1–F4 “保留旧版缺陷复现日志” | 旧日志实际保留在仓库 design/def_w1_r2_caller_audit_20261110/（logs/05_red…、06_green_tip.log、CA_FULL_REGRESSION.log）与远端归档分支 archive/def-w1-r2-caller-audit-20261110（4db1a93），但 t44ua8 的 F1_F4_HISTORY.md **没有写出这些位置**，新归档也未收录 | 在此补充位置引用；未改动旧归档 |
| 一 “其他 12 个归档分支” | 实际为 11 个 archive 分支 + HEAD（HEAD 指向 morning-review2），t44ua8 报告沿用了“12” | 更正说明：本轮推送前远端为 HEAD + 12 个 archive 分支（含 t44ua8 新增的 def-w1-ca13-wrapup） |
