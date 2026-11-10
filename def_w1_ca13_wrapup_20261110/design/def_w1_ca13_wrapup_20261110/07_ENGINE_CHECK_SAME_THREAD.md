# engine.py：线程归属 / check_same_thread 评估

结论：**不需要修改，engine.py 未改**（仍为 t44ua7 版本 5b5ed7fd…）。

做法：在临时 `git archive bcbc585` 副本中把 `PaperEngine.__init__` 的 `check_same_thread=False` 改为 `True`
（只改临时副本，不提交），在 guard 下跑全量回归（日志 `logs/07_engine_check_same_thread_true_variant.log`）：
- 8 failed / 1029 passed / 3 xfailed。相对正式变体新增的失败：CA4×3（migrate/submit/consistency）与 F4 ——
  这些测试故意在另一个线程上使用同一连接，在 True 下变成 `sqlite3.ProgrammingError`；
  p1f13×2 失败是因为 engine.py 的 sha 改变（预期内）；h01 / g01 为基线失败。
- src/ 中没有任何生产代码跨线程共享 PaperEngine 连接（只有 scripts/*mutation.py 使用线程池，它们各自建连接）。
- CA-3 的交集（另一线程在同一连接上开事务）已由 CallerTransactionOpen 拒绝覆盖：线程 B 被拒绝，A 的事务不被提交。

残留风险（未解决，记录）：检查 `in_transaction` 与后续 `BEGIN IMMEDIATE` 之间，在同一共享连接上仍有线程间竞态窗口；
False 的语义允许跨线程使用但没有加锁。如果将来要求严格的线程归属，可改为 True（需要同时改写 CA4/F4 这类故意共享连接的测试），
或为连接加互斥锁。本轮按“只在需要时”原则未实施。
