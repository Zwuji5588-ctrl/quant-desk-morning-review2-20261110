# DEF-W1 测试矩阵与结果（由日志自动生成）

列：修复前（7ea016c 源码 = 5c8b7eb 生产代码 + 最终测试文件覆盖，日志 logs/02_red_prefix.log）/ 修复后定向运行（logs/03_green_fix.log）/ 修复后全量回归（DEF_W1_FULL_REGRESSION.log）。

F 组（拒绝前仅执行 `PRAGMA database_list`、无写 SQL、total_changes 不变、文件 SHA256、逻辑转储、mtime/size/(st_dev,st_ino) 不变、无部分迁移/无新表）由 `assert_refused_without_write` 对**每个拒绝用例**执行，不单列。


## A 正常路径

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_A1_direct_path_refused | PASSED | PASSED | PASSED |
| test_A2_ro_uri_refused | PASSED | PASSED | PASSED |
| test_A3_rw_uri_refused | PASSED | PASSED | PASSED |
| test_A4_is_official_desk_db_on_canonical_path | PASSED | PASSED | PASSED |

## B 路径别名

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_B1_dotdot_path_refused | PASSED | PASSED | PASSED |
| test_B2_dot_slash_path_refused | PASSED | PASSED | PASSED |
| test_B3_double_slash_path_refused | PASSED | PASSED | PASSED |
| test_B4_relative_path_refused | PASSED | PASSED | PASSED |
| test_B5_uri_with_extra_parameters_refused | PASSED | PASSED | PASSED |
| test_B6_file_symlink_refused | PASSED | PASSED | PASSED |
| test_B7_directory_symlink_refused | PASSED | PASSED | PASSED |
| test_B8_multi_level_symlink_refused | PASSED | PASSED | PASSED |

## C 文件身份（硬链接核心）

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_C1_CORE_hardlink_alias_refused | FAILED | PASSED | PASSED |
| test_C1b_inspect_reports_hardlink_as_official | FAILED | PASSED | PASSED |
| test_C2_multiple_hardlinks_all_refused | FAILED | PASSED | PASSED |
| test_C3_hardlink_from_other_directory_via_relative_path | FAILED | PASSED | PASSED |
| test_C4_same_inode_different_name_refused | FAILED | PASSED | PASSED |
| test_C5_different_inode_same_filename_is_not_official | PASSED | PASSED | PASSED |
| test_C6a_TOCTOU_path_swapped_after_open_still_refused | FAILED | PASSED | PASSED |
| test_C6b_TOCTOU_path_replaced_by_official_after_first_check | FAILED | PASSED | PASSED |
| test_C7_hardlink_refused_even_if_canonical_path_is_shadowed | FAILED | PASSED | PASSED |
| test_C1c_hardlink_refused_without_fd_scan_layer | FAILED | PASSED | PASSED |

## D SQLite 特殊情形

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_D1_attach_official_under_memory_main_refused | FAILED | PASSED | PASSED |
| test_D1b_attach_hardlink_under_independent_main_refused | FAILED | PASSED | PASSED |
| test_D2_file_uri_hardlink_refused | FAILED | PASSED | PASSED |
| test_D3_mode_ro_hardlink_refused | FAILED | PASSED | PASSED |
| test_D4_mode_rw_hardlink_refused | FAILED | PASSED | PASSED |
| test_D5_wal_mode_official_with_sidecars_refused | PASSED | PASSED | PASSED |
| test_D5b_wal_mode_hardlink_refused | FAILED | PASSED | PASSED |
| test_D6_wal_sidecar_hardlinked_to_official_wal_refused | FAILED | PASSED | PASSED |
| test_D7_temp_and_memory_rows_are_ignored | PASSED | PASSED | PASSED |
| test_D1c_attach_refused_without_fd_scan_layer | FAILED | PASSED | PASSED |

## E 正向迁移（独立合成库）

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_E1_independent_tmp_db_still_migrates | PASSED | PASSED | PASSED |
| test_E2_independent_db_in_wal_mode_still_migrates | PASSED | PASSED | PASSED |
| test_E3_symlink_to_independent_db_still_migrates | PASSED | PASSED | PASSED |
| test_E4_official_absent_independent_db_migrates | PASSED | PASSED | PASSED |
| test_E5_documented_fail_closed_when_process_holds_official_open | FAILED | PASSED | PASSED |

## G 身份不确定→失败关闭

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_G1_official_stat_failure_fails_closed | FAILED | PASSED | PASSED |
| test_G2_connection_file_stat_failure_fails_closed | FAILED | PASSED | PASSED |
| test_G3_unlinked_connection_file_fails_closed | FAILED | PASSED | PASSED |
| test_G4_database_list_failure_fails_closed | FAILED | PASSED | PASSED |
| test_G5_is_official_desk_db_fails_closed_on_stat_error | FAILED | PASSED | PASSED |
| test_G6_same_inode_number_on_different_device_is_not_official | PASSED | PASSED | PASSED |
| test_G7_same_device_different_inode_is_not_official | PASSED | PASSED | PASSED |
| test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain | FAILED | PASSED | PASSED |

## H 无旁路/拒绝先于写

| 测试 | 修复前 | 修复后 | 全量回归 |
|---|---|---|---|
| test_H1_no_bypass_switch_in_protection_code | PASSED | PASSED | PASSED |
| test_H2_refusal_is_first_statement_and_not_wrapped_in_try | PASSED | PASSED | PASSED |
| test_H3_recheck_under_write_lock_before_first_write | FAILED | PASSED | PASSED |

## 分组汇总

| 组 | 用例 | 修复前 FAILED | 修复后 PASSED | 全量 PASSED |
|---|---|---|---|---|
| A | 4 | 0 | 4 | 4 |
| B | 8 | 0 | 8 | 8 |
| C | 10 | 9 | 10 | 10 |
| D | 10 | 8 | 10 | 10 |
| E | 5 | 1 | 5 | 5 |
| G | 8 | 6 | 8 | 8 |
| H | 3 | 1 | 3 | 3 |
| 合计 | 48 | 25 | 48 | 48 |

修复前即通过的用例是回归护栏（A/B 普通路径与路径别名——旧代码 resolve() 已覆盖；D5 正式替身本身的 WAL；E1–E4 正向迁移；G6/G7 身份判别；H1/H2 静态检查），修复后必须继续通过。

矩阵映射说明：C6a/C6b = 文件替换与检查后路径变化竞态；C5 = 不同 inode 同名文件；C2 = 多个硬链接；C3 = 其他目录 + 相对路径硬链接；C4 = 同 inode 不同名；D1/D1b/D1c = ATTACH；D2–D4 = file: URI / mode=ro / mode=rw；D5/D5b = WAL 模式合成库 + 主库/WAL/SHM 同时存在时拒绝；D6 = -wal 旁路文件是官方 -wal 的硬链接；E5 = 设计取舍（本进程持有官方 fd 时一律拒绝）。目录别名用 B7（目录符号链接）覆盖；bind mount 无 root 无法构造 → NOT VERIFIED（见 08_LIMITATIONS.md）。
