# 回滚与恢复（ROLLBACK_AND_RECOVERY）

原则：
- 回滚只恢复**代码**（恢复旧 blob，或在隔离分支 revert）；
- **数据只追加，不删除、不改写**；
- 任何回滚都不解除 HOLD，不改 8 笔 pending 订单和两个账户；
- 正式环境始终不自动恢复，由用户决定。

| 项 | 回滚方法 | 回滚后数据状态 | 恢复（发生故障时） | 回滚验证 |
|---|---|---|---|---|
| DEF-B1 | 恢复 brief_lookup.py blob 5ab8621d | 不涉及数据 | — | phase3i、e2e_sim 通过；x01 恢复为 strict xfail |
| DEF-B2 | 恢复 save_brief.py、morning_brief.py 旧 blob；例程提示词恢复旧版 | registry 中的新字段保留，对旧读者透明 | 孤儿文件按 B3 的恢复流程追加登记 | 同输入保存一次，行为与旧版一致 |
| DEF-B3 | 同上 | 新版本文件和 supersedes 链保留 | 孤儿 → `recovered_orphan` 记录（NOT_VERIFIED）；只追加，不删除、不改名 | 文件数和 registry 条数对账 |
| DEF-H3 | 恢复 run_builder_gated.py blob，并**追加**恢复旧 gate_code_hash 的登记记录 | 登记文件只追加 | 入口哈希与登记不符时自动 WAITING_DATA（已有的失败关闭） | 闸门测试；gate_code_hash 等于最新登记 |
| DEF-H1/H2 锚点 | 停用锚点发布器和校验（代码回滚） | 锚点数据保留作审计 | 发现截断或重生成 → 保持 HOLD；以用户检查点为准重建判断；registry 不改 | 校验工具对当前链给出与检查点一致的结论 |
| DEF-A2 | 恢复 save_brief.py | 新字段保留 | — | 同上 |
| DEF-A3 | 恢复 sched_data.py，追加恢复旧 schedule_version 的登记 | 新 meta 字段保留（旧读者忽略） | 若在正式 meta 中发现 clock_mode=simulated → DATA_ERROR，由用户决定是否用真实时钟重新采集（重新采集生成新文件，旧 meta 进入归档） | CC_v1 测试 |
| R3-2 | 恢复 builder_paper.py（重新锁定） | 事件文件保留作审计；新列可以为空 | 提交后、写文件前崩溃 → 按 run_id 从数据库重建事件文件；对账不一致 → INCONSISTENT 并阻断 | 四方对账 |
| P4-F2 | 恢复 order_txn.py | entries 表保留；不 DROP（需要撤销 schema 时在副本中重建） | 校验失败 → 账户 HALT、整库只读复制留证、三来源重建、差异报告，由用户决定（详见 PHASE4） | full_chain_ok 对迁移后数据成立 |
| P4-F1 | 恢复 submit 分支 | schedule_remaining 可以保留 | schedule 事件已持久化但未成交 → 恢复时恰好执行一次 | k3、wpp、s2c 系列 |
| P5 | 停用 manifest v2 校验 | 归档保留 | 归档损坏 → NOT_REPRODUCIBLE，不回退到读当前数据 | — |
| P6 | 删除代理和防火墙规则（root） | 日志保留 | 规则误拦截公共行情 → 采集报 DATA_ERROR，按现有 WAITING_DATA 处理 | 采集冒烟测试（测试副本） |

## 正式环境的通用恢复步骤（发生任何完整性告警时）
1. 保持 HOLD，不运行 Builder；
2. 对正式库和账本只做只读哈希（sqlite 用 mode=ro&immutable=1），复制到证据目录；
3. 在临时副本中复现和分析；
4. 写出差异报告和修复选项；
5. 由用户选择；执行时只追加修复记录（例如 RECOVERY 条目），不修改历史。
