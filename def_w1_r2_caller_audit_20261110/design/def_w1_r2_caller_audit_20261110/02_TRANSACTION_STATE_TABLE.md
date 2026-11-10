# 每个调用点的事务状态（字段 1–6、9）
| # | 调用函数与位置 | 2 调用前事务 | 3 事务方式 | 4 外层/嵌套 | 5 连接共享 | 6 调用前写入 | 9 影响 |
|---|---|---|---|---|---|---|---|
| S1 | PaperEngine.__init__ engine.py:65 | 无（新连接） | isolation_level=None（自动提交）；幂等迁移内部 BEGIN IMMEDIATE+COMMIT | 无 | self.conn 之后被 order_txn 各函数使用；check_same_thread=False → 可跨线程共享 | **有**：migrate_paper_idempotency 的 DDL、DROP/CREATE INDEX、触发器重建、paper_migration_audit INSERT，已提交 | 引擎构造（builder_paper、脚本、scenarios） |
| S2 | init_db db.py:214 | 无（executescript 先提交；幂等迁移末尾 commit） | 默认 isolation ""（隐式）；executescript 自动提交 | 无 | 函数内新连接，finally 关闭 | **有**：SCHEMA（PRAGMA journal_mode=WAL、CREATE IF NOT EXISTS）+ 幂等迁移写入，已提交 | 所有以 init_db() 开始的作业与 Builder；默认路径=正式库 |
| S3 | seed_paper_accounts db.py:228 | 由调用方决定（脚本中为新连接，无事务） | 调用方连接（隐式） | 调用方可能有事务 | 调用方连接 | 无（迁移是函数第一句） | init_desk / smoke / validate 脚本 |
| S4 | ensure_paper_account account_isolation.py:971 | 由调用方决定；函数原设计支持调用方事务（in_txn 逻辑） | 调用方连接 | 可能有外层事务 → R2 起被拒绝 | 调用方连接 | 无（refuse_official_db 之后即迁移） | 账户创建（仅测试调用） |
| S5 | submit_idempotent order_txn.py:556 | 通常无；若调用方/其他线程持有事务 → **被 migrate_paper_idempotency 提交** | eng.conn 自动提交；后续自取 BEGIN IMMEDIATE | 可能由调用方嵌套 | eng.conn 共享（跨线程） | **有**：幂等迁移写入并提交（含调用方未提交的写入） | 订单提交 |
| S6 | cancel_remaining order_txn.py:937 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 撤单 |
| S7 | apply_fill_event order_txn.py:999 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 成交回放/恢复 |
| S8 | consistency_report order_txn.py:1133 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 同 S5 | 一致性报告/恢复（其后 recover_unapplied_fills） |

合成测试证据：test_def_w1_r2_ca_callers.py（C01–C05 正常与重复；T01 隐式/显式/IMMEDIATE；F3 order_txn 4 入口 × 3 种事务；F4 共享连接）。
