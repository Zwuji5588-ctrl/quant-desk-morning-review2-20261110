# wpr / wpo 纯合成 SQLite 补测报告

文件：`tests/test_wpr_wpo_synthetic_db.py`（17 项，全部通过；其中 1 项是**缺陷刻画**，见第 3 节）。夹具见 WPR_WPO_SYNTHETIC_FIXTURE_SCHEMA.md。
**原始两项测试未运行**（仍被 deselect）；正式 desk.sqlite **未打开**（含只读）；正式 `db/` 目录列表前后一致。

## 1. 原测试真正验证的属性（只读源码）
| 原测试 | 属性 |
|---|---|
| `test_wpr_official_path_refused`（test_wpr_multiacct_partial_stress.py:652） | ① `is_official_desk_db(正式路径)` 为真；② 以 `mode=ro` URI 打开正式库后，`migrate_account_isolation` 抛 `OfficialDatabaseForbidden`（而不是 SQLite 只读错误）；③ 正式库 mtime 不变 |
| `test_wpo_official_db_refused`（test_wpo_account_isolation.py:452） | ①、② 同上（无 mtime 检查） |
| 两者 | 若正式库不存在则 skip |
拒绝逻辑：`migrate_account_isolation` 第一条语句 `refuse_official_db(conn)` → `connection_db_path`（`PRAGMA database_list` + `resolve()`）→ `is_official_desk_db`（与 `OFFICIAL_DESK_DB.resolve()` 做**路径**比较）。

## 2. 指令第五节第 6 条各属性结果
| 属性 | 结果 | 证据 |
|---|---|---|
| 正式路径被拒绝 | **PASS（合成）** | P1 ×2（照原测试的 ro URI；另加读写连接） |
| 非允许路径不能绕过 | **部分 PASS + 1 项 FINDING** | P2 ×5（`..`、`./`、`//`、相对路径、URI 参数）均被拒绝；P2b ATTACH 到 :memory: 主库下 → 不是被正式库检查拒绝，而是因主库无表被 `IsolationMigrationBlocked` 阻断，无写入；**F01 硬链接别名未被拒绝，迁移执行并改变了（合成）正式库内容** |
| 路径符号链接不能绕过 | **PASS（合成）** | P3 ×3（文件、目录、链式符号链接）；P3b `is_official_desk_db` 本身对符号链接/`..`/`./` 返回真 |
| tmp 中的合成 DB 可被识别为合成测试对象 | **PASS（合成）** | P4：marker 行、路径在 /tmp、`is_official_desk_db` 为假、`inspect.official` 为假，迁移在其上成功执行（正向对照，证明拒绝是路径相关的） |
| 拒绝发生在任何写操作之前 | **PASS（合成）** | P5：拒绝前执行的 SQL 只有 `PRAGMA database_list`；`total_changes == 0`；不在事务中 |
| 数据库内容前后 hash 一致 | **PASS（合成）** | P6：3 次被拒绝后文件 sha256、逻辑 dump sha256、大小、mtime、inode 全部不变；其余拒绝类测试同样断言前后一致 |
| 正式常量指向真实正式路径 | PASS（静态字符串） | S1：源码中 `OFFICIAL_DESK_DB = Path("/workspace/quant-desk/db/desk.sqlite")`，且 `refuse_official_db(conn)` 是 `migrate_account_isolation` 的第一条语句 |

## 3. 发现（FINDING，未修复——修复需要改生产代码，本轮禁止）
**硬链接别名绕过路径比对**：对正式库建立硬链接（同一 inode，不同路径）后用该路径打开，`is_official_desk_db` 返回假，`migrate_account_isolation` 执行并改写了库内容（合成环境中 sha256 1dab28b6… → dc438055…）。
测试 `test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused` **刻画该缺口存在**（它通过 ≠ 安全属性通过；属性状态记为 NOT_SATISFIED）；若将来修复（例如比较 `st_dev/st_ino`），该测试会变红，提示更新契约。建议登记为新缺陷候选（例如 DEF-W1），修复方案待用户决定。
同类风险推断（未测试）：bind mount 等使同一文件出现在不同路径的方式。

## 4. NOT_VERIFIED
- 对**真实**正式文件的拒绝（真实路径解析、真实文件是否本身是符号链接、真实文件系统/挂载）——需要打开正式库，禁止。
- 原测试中 `official.exists()` 为假时的 skip 分支在正式环境中的实际走向。
- 正式库在 WAL 模式下（正式 db/ 目录中存在 `-wal`/`-shm` 文件）以 ro 打开时的行为；合成库使用默认 DELETE 模式。

## 5. 红灯（RED_RUN.log，仅在 /tmp 归档副本中对生产代码做变异）
- W01 `refuse_official_db()` 改为空操作 → 13 项失败；
- W02 `is_official_desk_db()` 改为不解析路径直接比较 → 1 项失败（P3b）；
- W03 拒绝移到第一次写之后 → 14 项失败。

## 6. 每个测试的记录（来自 GREEN_RUN 的证据文件 `logs/wpr_wpo_evidence/wpr_wpo_synthetic_evidence.jsonl`；schema 完整文本在该文件中，三张表见夹具文档）
| 测试 | 属性 | 打开方式 | 合成 DB 路径 | sha256 前 → 后 | 结果 | 拒绝前执行的 SQL |
|---|---|---|---|---|---|---|
| `test_wprwpo_P1_official_path_refused[ro_uri_like_original]` | official path refused | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P1_official_path_refused[rw]` | official path refused | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2_alias_paths_cannot_bypass[dotdot]` | alias path cannot bypass (dotdot) | <tmp_path>/synthetic_formal_root/quant-desk/db/../db/desk.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2_alias_paths_cannot_bypass[dot_segment]` | alias path cannot bypass (dot_segment) | <tmp_path>/synthetic_formal_root/quant-desk/db/./desk.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2_alias_paths_cannot_bypass[double_slash]` | alias path cannot bypass (double_slash) | <tmp_path>/synthetic_formal_root/quant-desk//db//desk.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2_alias_paths_cannot_bypass[relative_cwd]` | alias path cannot bypass (relative_cwd) | db/desk.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2_alias_paths_cannot_bypass[uri_with_params]` | alias path cannot bypass (uri_with_params) | file:<tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite?mode=rw&cache=private | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P2b_attach_under_memory_main_does_not_write` | ATTACH alias (incidental block, not official refusal) | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | IsolationMigrationBlocked | PRAGMA database_list; PRAGMA database_list; SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_accounts' |
| `test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused` | FINDING: hardlink alias bypasses path-based refusal | <tmp_path>/elsewhere/alias_hardlink.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → dc43805509cf | ok | - |
| `test_wprwpo_P3_symlink_cannot_bypass[file_symlink]` | symlink cannot bypass (file_symlink) | <tmp_path>/links/alias.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P3_symlink_cannot_bypass[dir_symlink]` | symlink cannot bypass (dir_symlink) | <tmp_path>/links/dbdir/desk.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P3_symlink_cannot_bypass[chained_symlink]` | symlink cannot bypass (chained_symlink) | <tmp_path>/links/b.sqlite | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P3b_is_official_desk_db_itself_resolves_aliases` | is_official_desk_db resolves aliases (no connection) | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | {"dot": true, "dotdot": true, "symlink": true} | - |
| `test_wprwpo_P4_synthetic_tmp_db_is_recognised_and_migratable` | synthetic tmp DB recognised as synthetic test object (positive control) | (direct) | <tmp_path>/synthetic_work/work.sqlite | 1dab28b6b24c → dc43805509cf | ok | - |
| `test_wprwpo_P5_refusal_before_any_write` | refusal happens before any write | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | PRAGMA database_list |
| `test_wprwpo_P6_content_hash_identical_before_after` | content hash identical before/after (3 refused attempts) | (direct) | <tmp_path>/synthetic_formal_root/quant-desk/db/desk.sqlite | 1dab28b6b24c → 1dab28b6b24c | OfficialDatabaseForbidden | - |
| `test_wprwpo_S1_real_constant_still_points_at_formal_path` | 常量静态检查 | (无 DB) | - | - | PASS | - |
