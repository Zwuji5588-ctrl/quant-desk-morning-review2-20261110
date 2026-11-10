# T44UA11 两个 reflog-only 提交审计（只在隔离副本中检查；不输出任何资产数值）

## 隔离方法
在 /workspace/t45ua1/iso_reflog.git 新建一个裸仓库，步骤如下：
1. 用 `rev-list --objects` 列出两个提交的全部对象；
2. 用 `pack-objects` 打包到 /tmp；
3. 用 `index-pack` 导入；
4. 临时 pack 用完即删。

这个仓库没有 alternates，不与共享仓库共享对象目录，只建两个本地 ref（r_0e4b693、r_42994b4），fsck 正常。全程没有向共享仓库写入任何内容，也没有让这两个提交变成共享仓库的可达对象。

扫描工具：t44ua9 history_scan.py（--refs-only）。规则字母为 J/S/W/T，只输出路径和规则编号，不输出数值。

## 结果
| 提交 | 父提交 | 作者时间（UTC+8） | 提交信息 | 祖先数 | 本提交新增文件 | tip 敏感路径 |
|---|---|---|---|---|---|---|
| 0e4b693e89b554cd246368ca65e30104ed0f091d | c194df0 | 2026-11-10 11:28:45 | test(morning1110-review3): test-first P0/P1 hardening … (red) | 101 | reports/morning_20261110/evidence/review3/review3_test_first_red_run.txt；tests/test_morning1110_review3.py | 7 个（见下） |
| 42994b47c2399725ad141b21f32340c8d369a4b2 | 9a4cb1d | 2026-11-10 07:58:42 | test(morning1110): test-first data-gate cases (red: modules missing) | 92 | reports/morning_20261110/evidence/test_first_red_run.txt；tests/_legacy_closed_bars_9a4cb1d.py；tests/fixtures_morning1110/post_run_operator_record_c72ed7.json；tests/test_morning1110_data_gates.py | 7 个（见下） |

**结论：两个提交都含敏感内容（确认）。** 两个 tip 树中的敏感路径相同，都是从祖先继承来的，而且这 7 个路径正是共享历史中已知的敏感路径：
- README.md（W）
- RULES.md（S、W）
- docs/ARCHITECTURE.md（W）
- real_holdings/snapshot.json（J、S、W）
- reports/PHASE1_STATUS.json（J、S）
- src/common/db.py（S、T）
- reports/phase3_handoff/wpE2E_evidence/synth_crypto_collect/src/common/db.py（S、T）

扫描汇总：102 个可达提交全部敏感；1400 个 blob 中 19 个敏感；db_like_paths=0。两个提交本身新增的文件不在命中列表中。

## 与已映射提交的关系
每个 reflog-only 提交在 202 映射中都有一个 4 秒后重新提交（amend）的版本：

| reflog-only | 映射中的对应提交 | 树 SHA | 提交信息 | 区别 |
|---|---|---|---|---|
| 0e4b693 | 3f9b466（同一父提交 c194df0） | 8e3862ae6539b60495a55e5ea10488e9c187b464，两者完全相同 | 相同 | 只有作者/提交时间（相差 4 秒） |
| 42994b4 | 31325b8（同一父提交 9a4cb1d） | 3ff690cb343750d0e5d2a27f6e86b2f4293a3f3d，两者完全相同 | 相同 | 只有作者/提交时间（相差 4 秒） |

所以两个提交**没有任何独有的文件内容**，它们的内容已经全部在会被重写的映射提交中。

## 被引用情况
在 315f229 的跟踪文件中只有 4 处引用，都在 t44ua9 自己的扫描日志 design/t44ua9_scrub_scripts_20261110/logs/history_scan_shared_repo_{pre,post}_dfc3ebe.json 中，只是作为扫描对象被列出。测试、代码、登记和账本中没有引用：正式 ER 和 26 个账本中引用次数为 0。

## 分类
- **不能进入新历史**：它们不可达，已被 3f9b466 / 31325b8 取代，而且含敏感内容。
- **证据**：只在审计归档中保存元数据（SHA、父提交、树 SHA、时间、提交信息首行、敏感路径与规则编号）。不保存对象本身。
- 正式重写时，共享仓库需要执行 `reflog expire --expire-unreachable=now --all` 与 `gc --prune=now`，使它们真正消失。
- 隔离副本 /workspace/t45ua1/iso_reflog.git 含敏感对象，只在本地保留，没有上传。等审阅决定后与其他敏感本地副本一起处理。
