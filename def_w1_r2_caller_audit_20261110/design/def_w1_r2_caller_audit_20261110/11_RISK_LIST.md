# 生产调用路径风险清单
| ID | 风险 | 说明 | 处理 |
|---|---|---|---|
| CA-0 | **高** | 启动身份核验失败被吞掉（pin_official_identity）→ 恢复后原正式 inode 的别名可被迁移 | **已修复**（account_isolation.py：进程级只增不减锁存） |
| CA-1 | **高** | PaperEngine.__init__、init_db、order_txn 4 入口在 migrate_account_isolation **之前**运行 migrate_paper_idempotency（idempotency.py，无正式库检查）；init_db 还先执行 SCHEMA（PRAGMA journal_mode=WAL）。目标为正式库（或其硬链接别名）时：隔离迁移拒绝，但幂等迁移的写入（paper_migration_audit +1、唯一索引与触发器删除重建）已提交；别名情形写入别名自己的 -wal（正式 inode 的 WAL 分裂，规范路径随后可报 disk I/O error） | **仅提出修复**（需改 idempotency.py / engine.py / db.py / order_txn.py，超出允许范围） |
| CA-2 | **高（可用性/部署阻断）** | 作业与 Builder 以 `init_db()`（默认 DB_PATH）启动；在正式工作区 DB_PATH 即正式库 → init_db 必然抛出 OfficialDatabaseForbidden（自 WP-O 路径拒绝起即如此，R2 增加更多拒绝条件），且抛出前已写入（CA-1）。即本血统按原样部署会使 scout / morning_brief / quant_auditor / weekly_review / builder_paper 等作业在正式库上无法启动 | 仅记录；需要决策 |
| CA-3 | **中高** | migrate_paper_idempotency 末尾无条件 `conn.commit()`：order_txn 4 入口与共享连接上，调用方（或另一线程）未完成的事务被静默提交，R2 的“已有事务拒绝”在这些路径上永远到达不了 | **仅提出修复** |
| CA-4 | 中 | PaperEngine 连接 check_same_thread=False：共享连接跨线程时，一个线程的事务可被另一个线程的调用提交（F4） | 仅记录 |
| CA-5 | 中 | 构造之后的引擎操作（recover、mark_to_market、_set_status、check_kill_switches）不复核身份；构造后才出现的硬链接/替换只在 4 个 order 入口被发现 | 仅记录 |
| CA-6 | 中（可用性） | 16 线程下迁移最大约 0.9 s（含锁等待与 fd 扫描退避），接近 fd 扫描拒绝阈值；未观察到误拒 | 记录 |
| CA-7 | 中（可用性） | 启动锁存后，进程内所有迁移（所有引擎构造、init_db、order 入口）拒绝，直到进程重启 | 设计如此；需确认 |
| CA-8 | 低 | PaperEngine.__init__ 被拒绝时连接未关闭（交给 GC） | 仅记录 |
| CA-9 | 低 | ensure_paper_account 原设计支持调用方事务（in_txn 逻辑），R2 起在调用方事务中被拒绝；src/scripts 中无调用方 | 记录 |

## 修复建议（未实施）
1. `idempotency.migrate_paper_idempotency`：第一句 `refuse_official_db(conn)`；`conn.in_transaction` 时拒绝（与 R2 一致），且只提交自己开启的事务（删除无条件 commit）。
2. `PaperEngine.__init__`、`order_txn` 4 入口：先 `migrate_account_isolation`（或至少 `refuse_official_db`），再 `migrate_paper_idempotency` / `migrate_partial_fills`；`partial_fills.migrate_partial_fills` 同样先检查。
3. `init_db`：在 `executescript(SCHEMA)` 之前 `refuse_official_db(conn)`（正式库只读路径另行提供）；作业对正式库的启动方式需要单独设计（只读连接或明确的正式库访问路径）——**这是部署决策，不在本轮实施**。
4. PaperEngine 构造失败时关闭连接。
