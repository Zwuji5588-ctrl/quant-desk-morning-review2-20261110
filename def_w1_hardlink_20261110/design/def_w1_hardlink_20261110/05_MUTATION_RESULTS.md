# DEF-W1 定向变异测试结果

被测修订：`0301e3f5e53c4a92249f6eab8ecdd9ccbae800a1`（生产代码与 1d560f5 相同）。工具：`tools/w1_mutations.py`（每个变异在 /tmp 的 git archive 副本中对 `src/paper/account_isolation.py` 做**恰好一次匹配**的文本替换；运行 DEF-W1 测试 + wpo/wpr 原有套件（同样 deselect 2 项正式库测试），W1 审计守卫开启）。仓库本身未被修改。

**结果：20/20 全部杀死。**

| ID | 第 6.4 节类别 | 变异 | 结果 | 杀死该变异的测试（节选） |
|---|---|---|---|---|
| M01 | 删除 inode 比较 | delete inode comparison in refuse_official_db (path-only there) | KILLED | test_C1c_hardlink_refused_without_fd_scan_layer, test_C6b_TOCTOU_path_replaced_by_official_after_first_check |
| M02 | 删除 inode 比较 | delete inode comparison in is_official_desk_db | KILLED | test_C1_CORE_hardlink_alias_refused, test_C1b_inspect_reports_hardlink_as_official, test_C2_multiple_hardlinks_all_refused |
| M03 | 仅路径比较 | path-only protection everywhere (pre-fix semantics: resolve() comparison only) | KILLED | test_C1_CORE_hardlink_alias_refused, test_C1b_inspect_reports_hardlink_as_official, test_C1c_hardlink_refused_without_fd_scan_layer |
| M04 | 忽略 st_dev | ignore st_dev (compare st_ino only) | KILLED | test_G6_same_inode_number_on_different_device_is_not_official |
| M05 | 忽略 st_ino | ignore st_ino (compare st_dev only) | KILLED | test_C5_different_inode_same_filename_is_not_official, test_C6b_TOCTOU_path_replaced_by_official_after_first_check, test_D7_temp_and_memory_rows_are_ignored |
| M06 | 忽略符号链接 | ignore symlinks (lstat + absolute() instead of stat + resolve()) | KILLED | test_B6_file_symlink_refused, test_B8_multi_level_symlink_refused, test_C6a_TOCTOU_path_swapped_after_open_still_refused |
| M07 | 拒绝移到首次写之后 | move refusal after the first write (both checks) | KILLED | test_A1_direct_path_refused, test_A2_ro_uri_refused, test_A3_rw_uri_refused |
| M08 | 异常后继续迁移 | catch-and-continue on the initial refusal | KILLED | test_A1_direct_path_refused, test_A2_ro_uri_refused, test_A3_rw_uri_refused |
| M09 | 异常后继续迁移 | catch-and-continue on BOTH refusals (initial + under-lock re-check) | KILLED | test_A1_direct_path_refused, test_A2_ro_uri_refused, test_A3_rw_uri_refused |
| M10 | 跳过 WAL/SHM 检查 | skip WAL/SHM sidecar identity check | KILLED | test_D6_wal_sidecar_hardlinked_to_official_wal_refused |
| M11 | 跳过 ATTACH/URI 打开的附加库检查 | skip ATTACHed databases (check only the main row, URI/ATTACH blind spot) | KILLED | test_D1c_attach_refused_without_fd_scan_layer |
| M12 | 删除 TOCTOU fd 扫描 | remove /proc/self/fd identity scan (TOCTOU mitigation) | KILLED | test_C6a_TOCTOU_path_swapped_after_open_still_refused, test_E5_documented_fail_closed_when_process_holds_official_open |
| M13 | 删除锁内复核 | remove under-lock re-check before first write | KILLED | test_C6b_TOCTOU_path_replaced_by_official_after_first_check, test_H3_recheck_under_write_lock_before_first_write |
| M14 | 复核移到首次写之后 | re-check placed after the first write | KILLED | test_C6b_TOCTOU_path_replaced_by_official_after_first_check, test_H3_recheck_under_write_lock_before_first_write |
| M15 | stat 失败放行 | fail OPEN when the official file cannot be stat'ed | KILLED | test_G1_official_stat_failure_fails_closed, test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain |
| M16 | stat 失败放行 | fail OPEN when a connection database file cannot be stat'ed | KILLED | test_G2_connection_file_stat_failure_fails_closed, test_G3_unlinked_connection_file_fails_closed |
| M17 | database_list 失败放行 | fail OPEN when PRAGMA database_list fails | KILLED | test_G4_database_list_failure_fails_closed |
| M18 | stat 失败放行 | is_official_desk_db fails OPEN on candidate stat error | KILLED | test_G5_is_official_desk_db_fails_closed_on_stat_error |
| M19 | 身份不确定放行 | is_official_desk_db fails OPEN when official identity is uncertain | KILLED | test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain |
| M20 | 弱化拒绝（异常类型降级） | refusal downgraded to a different, catchable error type | KILLED | test_A1_direct_path_refused, test_A2_ro_uri_refused, test_A3_rw_uri_refused |

## 诚实披露：第一轮结果

第一轮（修订 bdc487d，测试文件尚无 D1c/C1c/G8）为 **18/20**，两个存活：

* **M11（只检查 main 行，跳过 ATTACH 附加库）存活**：原因是 ATTACH 的官方文件同时被 /proc/self/fd 扫描层捕获，D1/D1b 因此仍然拒绝——单层失效被另一层掩盖。
* **M19（官方身份不确定时 is_official_desk_db 返回 False）存活**：没有测试覆盖“官方 stat 失败 + 调用 is_official_desk_db”。

补强（不删除、不弱化任何已有测试）：新增 `test_D1c_attach_refused_without_fd_scan_layer`、`test_C1c_hardlink_refused_without_fd_scan_layer`（关闭 fd 扫描层后，database_list 行检查本身必须拒绝）、`test_G8_is_official_desk_db_fails_closed_when_official_identity_uncertain`。这 3 个新测试在修复前代码上同样为红（见 logs/02_red_prefix.log），修复后为绿。第二轮（0301e3f）20/20 杀死。

## 类别覆盖（第 6.4 节）

* 删除 inode 比较：M01、M02
* 改成仅路径比较：M03（同时去掉 inode/旁路/fd 层，即修复前语义）
* 忽略 st_dev：M04（G6：st_ino 相同但 st_dev 不同时不得误判）
* 忽略符号链接：M06
* 拒绝移到首次写之后：M07、M14
* 异常后继续迁移：M08、M09
* 跳过 WAL/URI 检查：M10（WAL/SHM 旁路）、M11（附加库，含 file: URI 方式 ATTACH）。说明：修复后**没有专门的 URI 代码路径**——身份取自已打开连接的 `PRAGMA database_list`，与连接字符串形式（普通路径 / file: URI / mode=ro / mode=rw / 额外参数）无关；URI 形式由 A2/A3/B5/D2–D4 覆盖，被 M01–M03、M07–M09、M20 杀死。
* 额外：M05、M12、M13、M15–M20（失败关闭、TOCTOU 复核、异常类型）。
