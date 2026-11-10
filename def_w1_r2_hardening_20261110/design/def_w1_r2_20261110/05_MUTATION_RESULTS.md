# 变异测试
工具 `tools/w1r2_mutations.py`：git archive → /tmp；每个变异的替换必须恰好匹配一次（断言）；在 W1R2 系统守卫下运行 R2、W1、snapshot、path_isolation、wpr_wpo_synthetic、wpo、wpr 测试文件（2 个既有 deselect）；KILLED = 至少一项测试失败。

- **第一轮（414762a）：31/33 被杀死**，存活：P03（missing-official rule fails OPEN when the directory cannot be stat'ed）, X05（sidecar stat failure -> skip）。日志 `logs/20_mutations_round1_414762a.*`。
- 处理：新增 N6（正式缺失且目录不可核验 → 拒绝）、N7（sidecar 身份不可读 → 拒绝），均在 544b8bf 代码上为红（`logs/04_red_N6_N7_544b8bf_code.log`），提交 266ebe3。
- **第二轮（266ebe3）：33/33 被杀死**。日志 `logs/21_mutations_round2_266ebe3.*`。

覆盖：路径 4、inode 6、WAL 4、ATTACH 1、fd 7、异常失败关闭 5、已有事务 3、快照 3。F07（把 EBADF 也当失败——过严）用于证明“已关闭 fd 不算失败”被测试约束（可用性方向）。
注：`test_wpk_stress.py` 未纳入变异运行集合（并发可用性在全量回归中覆盖）。

| ID | 类别 | 变异 | 结果 | 摘要 | 杀死测试（示例） |
|---|---|---|---|---|---|
| P01 | path | remove missing-official-with-directory-present rule in refuse_official_db | KILLED | 2 failed, 148 passed, 2 deselected in 6.36s | test_R2_A1_canonical_deleted_alias_still_open_refused, test_R2_N6_official_missing_and_directory_unverifiable_fails_closed |
| P02 | path | is_official_desk_db: remove missing-official rule | KILLED | 2 failed, 148 passed, 2 deselected in 6.27s | test_R2_A4_is_official_desk_db_fails_closed_when_canonical_missing_but_dir_present, test_R2_N6_official_missing_and_directory_unverifiable_fails_closed |
| P03 | path | missing-official rule fails OPEN when the directory cannot be stat'ed | KILLED | 1 failed, 149 passed, 2 deselected in 6.13s | test_R2_N6_official_missing_and_directory_unverifiable_fails_closed |
| P04 | path | symlink-blind identity (lstat + absolute()) | KILLED | 7 failed, 143 passed, 2 deselected in 6.50s | test_B6_file_symlink_refused, test_B8_multi_level_symlink_refused, test_G1_official_stat_failure_fails_closed |
| I01 | inode | remove protected-identity comparison of database files | KILLED | 3 failed, 147 passed, 2 deselected in 6.46s | test_R2_A2_canonical_and_directory_gone_pinned_identity_refused, test_R2_B2_canonical_replaced_and_old_name_deleted_pinned_refused, test_R2_N2_identity_layer_alone_refuses_official_hardlink |
| I02 | inode | drop pinned identities (current official identity only) | KILLED | 7 failed, 143 passed, 2 deselected in 6.81s | test_R2_A2_canonical_and_directory_gone_pinned_identity_refused, test_R2_A3_alias_path_swapped_after_canonical_gone_refused_by_fd_scan, test_R2_B2_canonical_replaced_and_old_name_deleted_pinned_refused |
| I03 | inode | never pin observed identities | KILLED | 7 failed, 143 passed, 2 deselected in 6.20s | test_R2_A2_canonical_and_directory_gone_pinned_identity_refused, test_R2_A3_alias_path_swapped_after_canonical_gone_refused_by_fd_scan, test_R2_B2_canonical_replaced_and_old_name_deleted_pinned_refused |
| I04 | inode | remove unknown-hardlink (st_nlink > 1) rule | KILLED | 4 failed, 146 passed, 2 deselected in 6.94s | test_R2_B1_canonical_renamed_and_replaced_alias_refused, test_R2_C4_independent_main_with_hardlinked_wal_of_unknown_origin_refused, test_R2_N1_independent_db_with_extra_hardlink_refused |
| I05 | inode | ignore st_dev in identities (st_ino only) | KILLED | 9 failed, 141 passed, 2 deselected in 6.66s | test_C6a_TOCTOU_path_swapped_after_open_still_refused, test_E5_documented_fail_closed_when_process_holds_official_open, test_G6_same_inode_number_on_different_device_is_not_official |
| I06 | inode | is_official_desk_db: identity comparison removed | KILLED | 4 failed, 146 passed, 2 deselected in 6.66s | test_C1_CORE_hardlink_alias_refused, test_C1b_inspect_reports_hardlink_as_official, test_C2_multiple_hardlinks_all_refused |
| W01 | WAL | skip WAL/SHM sidecar checks | KILLED | 10 failed, 140 passed, 2 deselected in 6.29s | test_D6_wal_sidecar_hardlinked_to_official_wal_refused, test_R2_C1_F_wal_alias_while_official_wal_exists, test_R2_C2_official_wal_deleted_alias_remains_refused |
| W02 | WAL | sidecars compared with CURRENT official sidecars only (pins ignored) | KILLED | 4 failed, 146 passed, 2 deselected in 6.51s | test_R2_C2_official_wal_deleted_alias_remains_refused, test_R2_C3_official_wal_replaced_alias_remains_refused, test_R2_C6_official_shm_deleted_alias_remains_refused |
| W03 | WAL | remove unknown-hardlink rule for sidecars | KILLED | 1 failed, 149 passed, 2 deselected in 6.66s | test_R2_C4_independent_main_with_hardlinked_wal_of_unknown_origin_refused |
| W04 | WAL | only -wal protected (SHM ignored) | KILLED | 3 failed, 147 passed, 2 deselected in 6.48s | test_R2_C5_F_shm_alias_while_official_shm_exists, test_R2_C6_official_shm_deleted_alias_remains_refused, test_R2_C7_official_shm_replaced_alias_remains_refused |
| T01 | ATTACH | only the main database row is checked | KILLED | 2 failed, 148 passed, 2 deselected in 6.36s | test_R2_N4_attach_refused_with_nlink_and_fd_layers_disabled, test_R2_N5_attached_hardlink_of_unknown_origin_refused |
| F01 | fd | remove fd identity scan | KILLED | 9 failed, 141 passed, 2 deselected in 5.41s | test_C6a_TOCTOU_path_swapped_after_open_still_refused, test_E5_documented_fail_closed_when_process_holds_official_open, test_R2_A3_alias_path_swapped_after_canonical_gone_refused_by_fd_scan |
| F02 | fd | /proc unavailable treated as 'no fds' (return empty set) | KILLED | 3 failed, 147 passed, 2 deselected in 6.63s | test_R2_D1_proc_fd_dir_unavailable_fails_closed, test_R2_D2_proc_listdir_permission_error_fails_closed, test_R2_D7_E5_policy_holds_even_when_fd_scan_unavailable |
| F03 | fd | unreadable fd identity skipped | KILLED | 1 failed, 149 passed, 2 deselected in 6.67s | test_R2_D3_single_fd_identity_unreadable_fails_closed |
| F04 | fd | no stable-listing requirement (accept first pass) | KILLED | 1 failed, 149 passed, 2 deselected in 5.49s | test_R2_D4_fd_table_changing_during_scan_fails_closed |
| F05 | fd | unexpected fd entry ignored | KILLED | 1 failed, 149 passed, 2 deselected in 6.06s | test_R2_D5_unexpected_fd_entry_fails_closed |
| F06 | fd | fd scan targets exclude pinned identities | KILLED | 1 failed, 149 passed, 2 deselected in 6.55s | test_R2_A3_alias_path_swapped_after_canonical_gone_refused_by_fd_scan |
| F07 | fd | closed-fd (EBADF) treated as failure (over-strict; availability) | KILLED | 47 failed, 103 passed, 2 deselected in 2.81s | test_C5_different_inode_same_filename_is_not_official, test_C6b_TOCTOU_path_replaced_by_official_after_first_check, test_D7_temp_and_memory_rows_are_ignored |
| X01 | exception | official stat failure -> fail OPEN | KILLED | 2 failed, 148 passed, 2 deselected in 6.72s | test_G1_official_stat_failure_fails_closed, test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain |
| X02 | exception | database file stat failure -> skip | KILLED | 2 failed, 148 passed, 2 deselected in 6.50s | test_G2_connection_file_stat_failure_fails_closed, test_G3_unlinked_connection_file_fails_closed |
| X03 | exception | PRAGMA database_list failure -> empty list | KILLED | 1 failed, 149 passed, 2 deselected in 6.41s | test_G4_database_list_failure_fails_closed |
| X04 | exception | catch-and-continue around the initial refusal | KILLED | 76 failed, 74 passed, 2 deselected in 8.04s | test_A1_direct_path_refused, test_A2_ro_uri_refused, test_A3_rw_uri_refused |
| X05 | exception | sidecar stat failure -> skip | KILLED | 1 failed, 149 passed, 2 deselected in 6.39s | test_R2_N7_sidecar_identity_unreadable_fails_closed |
| E01 | transaction | allow migration inside a caller transaction (check removed) | KILLED | 3 failed, 147 passed, 2 deselected in 7.02s | test_R2_E1_caller_implicit_transaction_refused, test_R2_E2_caller_explicit_begin_refused, test_R2_E3_caller_begin_immediate_refused |
| E02 | transaction | commit the caller's transaction then continue (plausible bad fix) | KILLED | 3 failed, 147 passed, 2 deselected in 6.12s | test_R2_E1_caller_implicit_transaction_refused, test_R2_E2_caller_explicit_begin_refused, test_R2_E3_caller_begin_immediate_refused |
| E03 | transaction | remove under-lock re-check before first write | KILLED | 2 failed, 148 passed, 2 deselected in 6.40s | test_C6b_TOCTOU_path_replaced_by_official_after_first_check, test_H3_recheck_under_write_lock_before_first_write |
| S01 | snapshot | snapshot_official reads content again (sha256 of bytes) | KILLED | 4 failed, 146 passed, 2 deselected in 6.53s | test_R2_SNAP1_snapshot_uses_no_content_access_on_any_file, test_R2_SNAP2_snapshot_returns_metadata_only_fields, test_R2_SNAP6_source_contains_no_content_access |
| S02 | snapshot | snapshot drops ctime_ns (same-size rewrite with restored mtime undetected) | KILLED | 2 failed, 148 passed, 2 deselected in 6.65s | test_R2_SNAP2_snapshot_returns_metadata_only_fields, test_R2_SNAP3_content_change_with_restored_mtime_still_detected |
| S03 | snapshot | snapshot drops dev/ino (replacement with same size/mtime undetected) | KILLED | 1 failed, 149 passed, 2 deselected in 6.23s | test_R2_SNAP2_snapshot_returns_metadata_only_fields |
