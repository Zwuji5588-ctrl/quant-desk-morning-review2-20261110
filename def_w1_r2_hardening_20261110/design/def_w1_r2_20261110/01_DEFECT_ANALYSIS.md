# DEF-W1 第二轮：新缺陷分析（基线 544b8bf）

| ID | 风险 | 缺陷 | 红测 |
|---|---|---|---|
| R2-A | **高** | 正式主路径不存在时 `main=None`，`refuse_official_db` 直接返回 → 硬链接别名（正式 inode 仍被别名持有）不受保护 | A1–A4 |
| R2-B | **高** | 正式路径被替换（rename / 删除后重建）后，只与“当前”正式 inode 比较 → 旧 inode 的别名通过 | B1、B2 |
| R2-C | **中高** | WAL/SHM 在被删除、替换或硬链接到独立主库时不被识别（只比较主文件） | C2、C3、C4、C6、C7 |
| R2-D | **中高** | `/proc/self/fd` 不可用、listdir 权限错误、单个 fd 无法 stat、扫描期间 fd 表变化 → 跳过检查（失败开放，把“无法核验”当作“没有正式 fd”） | D1–D5、D7 |
| R2-E | **中** | `conn.in_transaction` 为真时迁移不取得自己的 `BEGIN IMMEDIATE`，写入并入调用者事务，锁下复核无意义 | E1–E3 |
| R2-N | **中** | 来源不明的额外硬链接（nlink>1）的主库/ATTACH 库被当作独立库迁移 | N1、N5 |
| R2-S | **高（流程）** | `snapshot_official()` 对真实正式路径 `read_bytes()` 做 SHA256；旧版 `test_sanitize_index_does_not_touch_official` 因此在 t44ua1–t44ua3 的回归中读取了正式 desk.sqlite 字节（已在 DEF-W1 PRIOR_BREACH_DISCLOSURE 披露，保留） | SNAP1、SNAP2、SNAP4、SNAP6、sanitize 重设计 |
| R2-G | 低（测试契约） | GBv2 F01/P2b 把“硬链接不被拒绝 / ATTACH 被写入”写成了期望行为，与正确行为冲突 | F01/P2b 修订 |

## 修复过程中新发现
| ID | 风险 | 说明 |
|---|---|---|
| R2-K | 中（可用性） | 修复 v1（ab9d9b9）中 fd 扫描只尝试 3 次稳定列表 → `tests/test_wpk_stress.py::test_k6_100_concurrent_same_key`（16 线程各建 PaperEngine → 迁移）因 fd 表持续变化被失败关闭拒绝。证据 `logs/12_k6_regression_at_ab9d9b9_3attempts.log`（原始失败的全量日志已被覆盖，用同一提交重新生成）。fa67711 改为最多 40 次、指数退避（0.5 ms→20 ms 上限，最坏约 0.7 s），仍失败关闭；k6 单独 15/15 通过、全量通过。残留：持续 fd 抖动 > 约 0.7 s 时迁移被拒绝。 |
| R2-P | 信息（更正） | DEF-W1 报告称 `migrate_account_isolation` 无生产调用方——**错误**。实际调用方：`src/paper/engine.py:65`（PaperEngine.__init__）、`src/common/db.py:213/227`（init_db / seed_paper_accounts）、`src/paper/order_txn.py:556/937/999/1133`、`account_isolation.create_account`（先记录 in_txn 再调用迁移）。因此 R2 的失败关闭规则（in_transaction 拒绝、正式缺失拒绝、nlink>1 拒绝、/proc 不可用拒绝）会作用于生产路径（见 13_LIMITATIONS_NOT_VERIFIED.md）。 |
