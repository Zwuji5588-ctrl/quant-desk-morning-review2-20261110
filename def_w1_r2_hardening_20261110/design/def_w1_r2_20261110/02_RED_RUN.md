# 失败测试先行（红）
- 日志：`logs/02_red_prefix_544b8bf_code.log`（最终测试叠加在 544b8bf 生产代码上，W1R2 系统守卫下）：**27 failed / 87 passed**。
- 补充红测：`logs/04_red_N6_N7_544b8bf_code.log`（变异存活后新增的 N6/N7 在 544b8bf 代码上）：**2 failed**。

| 组 | 在 544b8bf 上失败（符合要求） | 在 544b8bf 上通过（原因） |
|---|---|---|
| A 正式路径消失 | A1 A2 A3 A4 | — |
| B 正式路径替换 | B1 B2 | B3（F：替换后的新正式库自身仍受保护——既有行为） |
| C WAL/SHM | C2 C3 C4 C6 C7 | C1、C5、C8（F：正式 sidecar 仍在时的别名——既有行为保持） |
| D fd 扫描 | D1 D2 D3 D4 D5 D7 | D6（无误报：fd 在列出与 stat 之间关闭不算失败） |
| E 已有事务 | E1 E2 E3 | E4（F：无调用者事务时自取写锁） |
| N 纵深/未知硬链接 | N1 N5 N6 N7 | N2 N3 N4（单层有效性，544b8bf 已有该层）、S1（静态：无旁路） |
| 快照元数据 | SNAP1 SNAP2 SNAP4 SNAP6、重设计的 sanitize 测试 | SNAP3（ctime 检测，旧 SHA 也能检测）、SNAP5（守卫自检）、SNAP7（调用方清单） |
| GBv2 契约 | — | F01-new、P2b-new：544b8bf 已含 DEF-W1 硬链接修复，故新期望（拒绝）在 544b8bf 上已成立；它们是契约修正，不是新缺陷的红测。原始 GBv2 版本在 544b8bf 上失败（见基线全量 `logs/10_full_baseline_544b8bf.log`：旧 F01、旧 P2b FAILED）。 |

说明：SNAP4 在修复前结果依赖 mtime 是否跨 tick，属不稳定红测，本次为红；已记录。
