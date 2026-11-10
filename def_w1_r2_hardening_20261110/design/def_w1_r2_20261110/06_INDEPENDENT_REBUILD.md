# 独立重建
工具 `tools/w1r2_independent_rebuild.py`：仅标准库；从被测代码只使用 `migrate_account_isolation`（被测系统）和常量 `OFFICIAL_DESK_DB`（指向 /tmp 新建的合成正式替身）；**不调用** pin_official_identity / refuse_official_db / is_official_desk_db / _file_identity 等修复 helper。“进程在替换前观察过正式库”只通过被测系统本身产生（对无关对照库执行一次迁移）。每个场景在全新解释器中运行；证据（dev/ino/nlink、SHA256、逻辑 dump、total_changes、SQL 跟踪）均在脚本内独立计算。W1R2 系统守卫下运行，无守卫事件。

说明：模块导入时修复版会对真实正式路径做一次 `os.stat`（仅元数据，生产行为本身）；守卫允许 stat，未打开。

## 544b8bf 代码（`logs/30_rebuild_544b8bf.*`）
| 场景 | 结论 | total_changes | 目标库不变 |
|---|---|---|---|
| H0_control_independent_db | MIGRATED | 1 | False |
| H1_original_hardlink_alias | REFUSED_NO_WRITE | 0 | True |
| A1_canonical_deleted_alias_open | MIGRATED | 1 | False |
| A2_observed_then_canonical_and_dir_gone | MIGRATED | 1 | False |
| B1_canonical_renamed_new_db_created | MIGRATED | 1 | False |
| B2_observed_old_name_deleted_replaced | MIGRATED | 1 | False |
| N1_independent_db_with_stray_hardlink | MIGRATED | 1 | False |
| E1_caller_open_transaction | MIGRATED_INSIDE_CALLER_TX(then rolled back by caller) | 1 | True |

## 修复代码 266ebe3（`logs/30_rebuild_266ebe3.*`）
| 场景 | 结论 | total_changes | 目标库不变 |
|---|---|---|---|
| H0_control_independent_db | MIGRATED | 1 | False |
| H1_original_hardlink_alias | REFUSED_NO_WRITE | 0 | True |
| A1_canonical_deleted_alias_open | REFUSED_NO_WRITE | 0 | True |
| A2_observed_then_canonical_and_dir_gone | REFUSED_NO_WRITE | 0 | True |
| B1_canonical_renamed_new_db_created | REFUSED_NO_WRITE | 0 | True |
| B2_observed_old_name_deleted_replaced | REFUSED_NO_WRITE | 0 | True |
| N1_independent_db_with_stray_hardlink | REFUSED_NO_WRITE | 0 | True |
| E1_caller_open_transaction | REFUSED_NO_WRITE | 0 | True |

结论：544b8bf 对 A1/A2/B1/B2/N1 均被绕过（迁移写入了正式替身的 inode），E1 在调用者事务内写入（随后被调用者回滚）；修复代码全部拒绝且拒绝前只执行 `PRAGMA database_list`、无写入、内容不变；H0 对照在两版本都正常迁移。
