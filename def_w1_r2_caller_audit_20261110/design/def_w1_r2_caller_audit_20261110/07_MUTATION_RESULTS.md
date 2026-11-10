# 变异测试（26/26 被杀死，第一轮即全部杀死）
工具 `tools/ca_mutations.py`：git archive → /tmp；每个替换断言恰好匹配一次；W1R2 系统守卫下运行 CA 4 个测试文件 + R2 hardening + W1 + wpo（1 deselect）。日志 `logs/20_mutations_round1.*`。
覆盖：启动失败锁存 14、事务检查 3、拒绝传播（engine/db/order_txn 4 入口/ensure）9。
注：变异运行的测试集合不含 test_wpk_stress.py。

| ID | 类别 | 变异 | 结果 | 摘要 | 杀死测试（示例） |
|---|---|---|---|---|---|
| L01 | latch | pin_official_identity swallows the failure again (no record) | KILLED | 7 failed, 153 passed, 1 deselected in 8.84s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L02 | latch | refuse_official_db does not consult the latch | KILLED | 8 failed, 152 passed, 1 deselected in 8.66s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L03 | latch | is_official_desk_db ignores the latch | KILLED | 7 failed, 153 passed, 1 deselected in 8.46s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L04 | latch | latch not persisted outside the module (fresh re-import starts clean) | KILLED | 7 failed, 153 passed, 1 deselected in 8.55s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L05 | latch | successful re-pin clears the latch | KILLED | 7 failed, 153 passed, 1 deselected in 8.64s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L06 | latch | PermissionError classified as identity_uncertain | KILLED | 1 failed, 159 passed, 1 deselected in 8.62s | test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L07 | latch | EIO classified as identity_uncertain | KILLED | 1 failed, 159 passed, 1 deselected in 8.58s | test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L08 | latch | non-regular official accepted | KILLED | 1 failed, 159 passed, 1 deselected in 8.30s | test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L09 | latch | official missing while directory exists is not recorded | KILLED | 1 failed, 159 passed, 1 deselected in 8.51s | test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L10 | latch | genuine not-installed (dir ENOENT) latched | KILLED | 1 failed, 159 passed, 1 deselected in 8.84s | test_CA_S4_not_installed_file_and_directory_absent_keeps_sem |
| L11 | latch | sidecar startup failures not recorded | KILLED | 1 failed, 159 passed, 1 deselected in 8.75s | test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| L12 | latch | latch attributes assignable | KILLED | 1 failed, 159 passed, 1 deselected in 8.48s | test_CA_S5_latch_api_is_add_only |
| L13 | latch | latch gains a public clear() | KILLED | 1 failed, 159 passed, 1 deselected in 8.44s | test_CA_S5_latch_api_is_add_only |
| L14 | latch | latch consulted only after PRAGMA database_list | KILLED | 8 failed, 152 passed, 1 deselected in 8.42s | test_CA_S1_startup_identity_failure_latches_and_every_later_, test_CA_S1_startup_identity_failure_latches_and_every_later_ |
| T01 | transaction | migrate: in_transaction refusal removed | KILLED | 10 failed, 150 passed, 1 deselected in 8.44s | test_CA_AV7_caller_transaction_refused_where_reachable, test_CA_T01_conn_level_callers_in_caller_tx_refused_before_a |
| T02 | transaction | migrate: rolls back the caller's transaction and proceeds | KILLED | 10 failed, 150 passed, 1 deselected in 8.91s | test_CA_AV7_caller_transaction_refused_where_reachable, test_CA_T01_conn_level_callers_in_caller_tx_refused_before_a |
| T03 | transaction | ensure_paper_account swallows the migration refusal | KILLED | 4 failed, 156 passed, 1 deselected in 9.07s | test_CA_AV7_caller_transaction_refused_where_reachable, test_CA_T01_conn_level_callers_in_caller_tx_refused_before_a |
| P01 | propagation | PaperEngine.__init__ swallows the refusal | KILLED | 6 failed, 154 passed, 1 deselected in 8.84s | test_CA_AV1_fd_dir_missing, test_CA_AV2_fd_dir_permission_denied |
| P02 | propagation | PaperEngine.__init__ no longer calls the migration | KILLED | 6 failed, 154 passed, 1 deselected in 8.19s | test_CA_AV1_fd_dir_missing, test_CA_AV2_fd_dir_permission_denied |
| P03 | propagation | init_db swallows the refusal (except ImportError -> Exception) | KILLED | 2 failed, 158 passed, 1 deselected in 8.52s | test_CA_AV8_official_missing_directory_present_refuses_every, test_CA_FINDING_F2_init_db_writes_official_before_isolation_ |
| P04 | propagation | seed_paper_accounts swallows the refusal | KILLED | 4 failed, 156 passed, 1 deselected in 8.42s | test_CA_T01_conn_level_callers_in_caller_tx_refused_before_a, test_CA_T01_conn_level_callers_in_caller_tx_refused_before_a |
| P05 | propagation | submit_idempotent swallows the refusal | KILLED | 7 failed, 153 passed, 1 deselected in 9.06s | test_CA_AV1_fd_dir_missing, test_CA_AV2_fd_dir_permission_denied |
| P06 | propagation | cancel_remaining swallows the refusal | KILLED | 1 failed, 159 passed, 1 deselected in 8.43s | test_CA_AV9_every_order_entry_point_stops_on_refusal[cancel] |
| P07 | propagation | apply_fill_event swallows the refusal | KILLED | 1 failed, 159 passed, 1 deselected in 8.50s | test_CA_AV9_every_order_entry_point_stops_on_refusal[apply_f |
| P08 | propagation | consistency_report swallows the refusal | KILLED | 1 failed, 159 passed, 1 deselected in 8.64s | test_CA_AV9_every_order_entry_point_stops_on_refusal[consist |
| P09 | propagation | submit_idempotent converts the refusal into a generic RuntimeError | KILLED | 7 failed, 153 passed, 1 deselected in 8.83s | test_CA_AV1_fd_dir_missing, test_CA_AV2_fd_dir_permission_denied |
