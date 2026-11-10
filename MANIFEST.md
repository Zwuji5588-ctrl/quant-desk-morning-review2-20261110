# 归档：DEF-W1 R2 后续——生产调用路径审计 + 启动身份失败关闭补强（t44ua6），供 ChatGPT 独立审阅

- 本分支 `archive/def-w1-r2-caller-audit-20261110` 是**孤儿提交**（无父提交、与其他分支无共同祖先）；只上传扫描过的文件快照。
- 本地来源：`sprint/def-w1-r2-caller-audit-20261110` tip `4be261d7207427ba8cdc6b53cf7dfd7fba2128ba`，基于 `dc00bb19b5e89a9743da8777244d2b5586d3179f`（R2 分支 tip 50950c4 的父提交；R2 归档 cdab7ef 的快照；50950c4 只增加上传后核验文档）。R2 分支与归档未修改。
- **生产代码改动仅 1 个文件**：`src/paper/account_isolation.py`（36169208… → 7e79b372…）。path_isolation.py 未改。
- 新增测试：test_def_w1_r2_ca_startup.py（11）、test_def_w1_r2_ca_callers.py（30）、test_def_w1_r2_ca_availability.py（12）、test_def_w1_r2_ca_e4_contract.py（3）、ca_startup_harness.py（子进程 harness）。未修改任何既有测试。
- 调用方层面问题 CA-1/CA-2/CA-3（需改 idempotency.py / engine.py / db.py / order_txn.py）**只记录并提出修复，未实施**；相关 test_CA_FINDING_* 断言的是当前实际行为。
- 本地 zip 包在上传后生成（不上传）。

## 内容
- `instruction/`：指令原文与 sha256（1f270ddb…be56b）。
- `def_w1_r2_caller_audit_20261110/`：与本地 tip 对应路径逐字节相同：account_isolation.py、5 个测试文件、`design/def_w1_r2_caller_audit_20261110/`（调用图、事务表、传播分析、复现报告、红/绿日志、变异、独立脚本、16 线程压力、全量回归对比、风险清单、未验证清单、正式元数据核验、SHA256SUMS）。
- `upload_checks/`：扫描脚本与上传前扫描结果。`ARCHIVE_SHA256SUMS`：全部文件 sha256（不含其自身）。

## 不含
任何 .sqlite / WAL / SHM / 数据库、real_holdings、快照数据、凭证、正式登记文件。

## 状态
仅隔离分支。未部署、未合并、未推送 quant-desk 仓库、未改正式 worktree / HOLD / gate / ER / 账本 / 正式库；从未打开正式 desk.sqlite 或其 WAL/SHM；未运行 Builder。完成不代表 DEF-W1 部署、Gate Baseline v2 采用、DEF-H3 部署、第三阶段验收、HOLD 解除或 Builder 运行授权。
