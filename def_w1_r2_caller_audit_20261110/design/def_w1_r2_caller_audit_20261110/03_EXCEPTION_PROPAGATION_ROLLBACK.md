# 异常传播与回滚分析（字段 7、8、10）
| # | 7 OfficialDatabaseForbidden 传播 | 8 拒绝后部分写入 | 10 拒绝后是否错误继续 | 证据 |
|---|---|---|---|---|
| S1 PaperEngine.__init__ | 不捕获，直接抛出；连接未关闭（泄漏到 GC） | **是**：幂等迁移写入已提交（正式替身逻辑 dump 改变、audit +1；硬链接别名时写入别名自己的 -wal，WAL 分裂） | 否：无引擎对象 | CA_FINDING_F1、AV1/2/5/8 construct_refused、独立复现 31_* |
| S2 init_db | 只捕获 ImportError → 传播；finally 关闭连接；最后的 commit 未执行 | **是**：SCHEMA 与幂等迁移已提交 | 否：作业在 init_db 处中止 | CA_FINDING_F2、AV8 |
| S3 seed_paper_accounts | 只捕获 ImportError → 传播 | 否（迁移是第一句；调用方事务保持打开由调用方处理） | 否：不插入账户 | CA_T01(seed)、CA_T04 |
| S4 ensure_paper_account | 不捕获 → 传播 | 否：不留下部分账户；调用方事务保持打开且其写入完好 | 否 | CA_T01(ensure)、CA_T03、AV7 |
| S5–S8 order_txn | 不捕获 → 经 PaperEngine 方法传播给调用方 | 幂等迁移写入（及其提交的调用方事务）；**无**订单/成交/现金/持仓写入 | 否 | AV9×4、CA_FINDING_F3 |

回滚：migrate_account_isolation 只回滚自己开启的事务（started）；R2 起在调用方事务中直接拒绝、不触碰调用方事务（T01 断言 in_transaction 仍为 True、调用方写入仍在、调用方回滚后 dump/计数与之前一致）。
