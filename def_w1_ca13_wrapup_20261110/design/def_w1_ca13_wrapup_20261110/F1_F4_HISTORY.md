# F1–F4 历史（tests/test_def_w1_r2_ca_callers.py::test_CA_FINDING_F1..F4）

| 轮次 | 提交 | F1 engine 构造 | F2 init_db | F3 order_txn 4 个入口 + 调用方事务 | F4 共享连接跨线程 |
|---|---|---|---|---|---|
| t44ua6（发现） | a4887d2 | 断言**当前缺陷**：构造被拒绝，但正式替身内容已改变（paper_migration_audit +1）；硬链接别名产生 -wal | 断言缺陷：SCHEMA 与迁移在拒绝前已提交 | 断言缺陷：入口经 migrate_paper_idempotency 的 commit 静默提交了调用方事务，R2 的事务拒绝到达不了 | 断言缺陷：线程 B 的入口提交了线程 A 未完成的事务，`res["b"]=="ok"` |
| t44ua7（修复后翻转） | 7bbdb55 | 断言修复：内容与字节不变，别名旁无 -wal | 断言修复：拒绝先于 executescript | 断言修复：抛 OfficialDatabaseForbidden，无写语句 / COMMIT，调用方事务仍开着且可回滚 | 断言修复：`res["b"]=="OfficialDatabaseForbidden"`，A 的写入未被提交 |
| t44ua8（类型细化） | db4bf69 | 不变 | 不变 | 异常类型改为 `type(out) is CallerTransactionOpen`，并断言**不是** OfficialDatabaseForbidden；其余断言不变 | `res["b"]=="CallerTransactionOpen"`；其余不变 |

说明：
- 测试名仍叫 `…_commit_caller_tx_and_bypass_tx_refusal` 等，保留 t44ua6 的发现名称，以便跨轮次逐项对比；文档字符串已注明含义已经翻转。
- t44ua8 的变化只把“调用方事务”的拒绝从 OfficialDatabaseForbidden 拆分为专用的 CallerTransactionOpen；
  断言更严格（精确类型 + 排除旧类型），没有放宽。
- 在调用方事务内且连接指向正式库（替身）时，先报告身份：OfficialDatabaseForbidden
  （`test_def_w1_ca13_wrapup.py::test_C3`，migrate + 4 个入口）。
- 红/绿：t44ua8 测试在 6b60384 代码上 F3（12 个参数）与 F4 为 FAILED，修复后 PASSED。
