# 兼容性与迁移（COMPATIBILITY_AND_MIGRATION）

## 1. 接口与契约变化总表（每一项都需要批准，见 USER_DECISIONS_REQUIRED）

| 接口 | 现契约 | 新契约（设计） | 已知调用者 | 兼容措施 | U |
|---|---|---|---|---|---|
| `scripts/brief_lookup.py` 退出码 | sha 一致 → 0 | 只有 CONSISTENT → 0 | e2e_sim.py:97、phase3i_brief_tests.py:27-32、x01、仓库外例程（未知） | 方案 A 保持 0/1 二值；保留中文 status 字段；JSON 增加 verdict | U-01 |
| brief_lookup 对旧记录 | 通过 | NOT_VERIFIED（legacy_record_without_consistency） | 正式 registry 2 条旧记录 | 仍返回 abs_path 以便人工阅读 | U-02 |
| `scripts/save_brief.py` 退出码 | 恒为 0 | 0/10/11/1/2 | 仓库外例程（未知）、e2e_sim、phase3i | **先取证（U-03），后改** | U-03 |
| save_brief 输入 | 任意文本 | run_id 格式、存在性、data-date ISO | 例程代理、e2e_sim | 只校验新写入；历史读取不变 | U-07 |
| morning_brief 写文件 | write_text 覆盖 | 统一原子保存，O_EXCL/link，写 registry | 作业（11-03 后未运行） | 已存在的旧文件作为孤儿追加登记，不改文件 | U-04 |
| job_runs.status | ok/error | 仍为 ok/error；细节写 details_json.outcome | routine_gap_audit、builder_result、morning_brief 查询 | 不新增取值 | U-03 |
| run_builder_gated.hold_state | 只取末条 | 链校验，失败即 HOLD | Builder 唯一入口、LG.issue | 追加 gate_lock / ER 登记 | U-05 |
| HOLD 锚点 | 无 | 只读锚点发布器加校验 | brief_facts、入口 | 正式 HOLD 写入方式不变 | U-06 |
| sched_data 时钟与 meta | QD_NOW_UTC 全局生效；一个时间字段 | 绑定测试根；三字段 | 13 处生产引用、6 个测试脚本（见 PHASE3 A3） | 旧 meta 缺 clock_mode 时视为 real | U-08 |
| Builder 输出 | 无 orders / fill_events | 增加两个键和 run 目录事件文件 | brief_facts（已支持）、verify_first_run | 新键对旧读者透明 | U-16 |
| PaperEngine.submit（PARTIALLY_FILLED） | 补成交 | 纯重放 | test_k3_15、test_s2c、未来调度器 | 先新增 schedule_remaining，再切换 | U-09 |
| consistency_report | 无全链 | full_chain_ok 纳入不变量；失败即 HALT | 第四阶段测试、未来调度器 | 没有 entries 表时判 NOT_VERIFIED | U-10 |

## 2. 数据迁移
- **brief_registry**：只追加，不改写旧记录。新增字段：`idem_key`、`outcome`、`source`、`supersedes`、`formal`、`historical`。旧读者忽略未知字段（JSON 字典）。
- **hold_registry**：不改。锚点存在其他位置，由独立发布器生成。
- **SQLite**（P4-F2、R3-2）：
  - 新增 `paper_ledger_entries` 表；
  - 在 `paper_ledger_tips` 上增加 entry_count、last_entry_seq；
  - 在 `paper_orders` 上增加 last_entry_hash、run_id；在 `paper_fills` 上增加 run_id；
  - 迁移在**测试副本**中演练后，才考虑用于其他库；
  - 正式库当前 paper_orders 为 0 行，并且正式代码 7c3e4b7 还没有 WP-K…U 的任何 schema。所以正式迁移的前提是“合并 WP-K…U”，这本身需要单独审批（U-17），不在本设计范围内执行。
- **数据 meta**（A3）：新写入使用三字段；旧文件不改。
- **第五阶段**：归档目录是新增的；第二阶段的历史结果加 `byte_reproducible=false` 标记（写在新的报告中，不改旧文件）。

## 3. 闸门和登记文件（不得直接修改）
| 文件 | 登记位置 | 修改流程 |
|---|---|---|
| scripts/run_builder_gated.py、scripts/continuity_gate.py | 正式 reports/phase3j/gate_registry.jsonl（gate_code_hash） | 隔离分支改动 → 审阅 → 用户批准 → 追加新的 gate_lock 记录 |
| ER_FILES（qd_ledger_guard.py、ledger_perms.py、run_builder_gated.py、continuity_gate.py 加 .pth） | 正式 reports/phase3k/entry_restriction_registry.jsonl | 同上，追加新的 entry_restriction_lock |
| src/paper/sched_data.py 等 | 正式 reports/phase3f/schedule_registry.jsonl（file_sha256） | 新 schedule_version 记录 |
| src/jobs/builder_paper.py | 锁定的 Builder（run_builder_gated 的 docstring） | 解锁需要批准（U-16） |

## 4. 兼容性风险清单
1. B1 和 B2 必须同时上线，否则旧记录变成“尚未验证”后，例程可能把它当作失败并重试，从而产生 `_v2`。
2. H3 修改入口后，gate_code_hash 立即与登记值不符，入口会判全部 WAITING_DATA（失败关闭），因此必须在同一次变更里追加新登记。
3. P4-F1 语义切换会让 test_k3_15、test_s2c 失败，必须在批准后与新测试同时提交，并在变更说明中逐条列出“契约改写，不是弱化”。
4. A3 的夹具更新涉及 6 个测试脚本，要逐个列出变更。
5. 仓库外例程提示词是最大的未知量（DEF-B2 证据缺口）。
