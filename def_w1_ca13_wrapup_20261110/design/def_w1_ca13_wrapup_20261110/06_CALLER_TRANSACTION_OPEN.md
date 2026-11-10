# CallerTransactionOpen

- `paper.idempotency.CallerTransactionOpen(RuntimeError)`：**故意不是** OfficialDatabaseForbidden 的子类——
  “调用方已持有事务”是调用约定错误，不是正式库身份问题，调用方可以据此区分处理（例如回滚后重试）。
- 使用位置：`idempotency._refuse_before_migration`（migrate_paper_idempotency）与 `order_txn._entry_preflight`
  （submit_idempotent / cancel_remaining / apply_fill_event / consistency_report 4 个入口）。
- 检查顺序不变：先 `refuse_official_db(conn)`（身份），再检查 `conn.in_transaction`。因此在正式库替身上持有调用方事务时，
  抛 OfficialDatabaseForbidden（C3）。
- order_txn 不再从 account_isolation 导入 OfficialDatabaseForbidden（仅导入 refuse_official_db；它仍会抛该异常）。
- 测试：C1（类型关系）、C2（migrate + 4 个入口 × BEGIN IMMEDIATE：精确类型，0 写，事务保持）、C3（身份优先），
  以及 t44ua7 测试中 CA3/CA4 的全部参数（implicit / explicit / immediate）改为断言精确类型。
- 变异：W04 / W05（改回 OfficialDatabaseForbidden）、W07（调用方事务检查先于身份检查）被杀死；
  W06（改成子类）因在 idempotency 模块加载时触发循环导入而导致收集错误——这是被“杀死”，但不是语义上的杀死，
  子类关系由 C1 的断言覆盖（若能导入，C1 会失败）。
