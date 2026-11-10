# 工作包摘要：Gate Baseline v2 集成准备与合成 DB 补测

- 分支 `sprint/gate-baseline-v2-prep-20261110`（自 61b014b），提交：1ddbef7 测试先行（骨架原型，红）→ 88276e7 参考原型（绿）→ 045bbf6 Z02 修正 → 07dadae 杀死存活变异 → 交付物提交。
- 基线核对：本地 aa5a98c ↔ 归档 1e25f78（39/39 文件一致）；本地 61b014b ↔ 归档 88d2618（33/33 一致）；仓库 private（logs/formal_checks/verify_baseline.txt）。
- 计数：新增测试 176 项（原型 129、H01/G01 v2c 30、wpr/wpo 17），新增测试文件 3 + 辅助 1；改写原有测试 0；删除 0；skip/xfail 标记 5→5；本地 RELEASED 放行路径 0；正式 DB 访问：否；正式 Builder 运行：否。
- 全量回归（同样 deselect 2 项）：2 failed（h01、g01，预期）、789 passed、3 xfailed（DEF-B1/H1/H2）、2 deselected；与 61b014b 基线逐项对比：缺失 0、结果变化 0。
- 发现：硬链接别名可绕过正式库路径拒绝（合成环境复现），未修复，待决定。
- 正式工作区：HEAD 7c3e4b7 不变；20 个修改文件、HOLD/gate/ER 登记、32 账本 sha256 不变；db/ 列表不变；porcelain 不变（96 行）。

> 本工作包完成不代表 B 已正式采用，不代表 H3 已部署，不代表第三阶段验收通过。
