# GBv2 F01 / P2b 测试契约修订（仅新分支；diff：`gbv2_F01_P2b_revision.diff`）
- F01：`test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused` → `test_wprwpo_F01_hardlink_alias_is_refused`：期望 `OfficialDatabaseForbidden`。
- P2b：`test_wprwpo_P2b_attach_under_memory_main_does_not_write`：期望 `OfficialDatabaseForbidden`。
- 两者都验证：拒绝前仅执行 `PRAGMA DATABASE_LIST`、无写 SQL、`total_changes` 不增加、被保护库 SHA256 与逻辑 dump 不变。
- 未使用 skip / xfail；未改动 pin、候选清单或登记表。
- 历史：原版本保留在 `sprint/gate-baseline-v2-prep-20261110`（5c8b7eb）与归档 `archive/gate-baseline-v2-prep-20261110`（bc629f8），未改写。
- 结果：基线 544b8bf 全量中旧 F01/旧 P2b FAILED；最终全量中 F01-new、P2b PASSED（逐项比较中表现为 1 删除 + 1 新增，以及 P2b FAILED→PASSED）。
