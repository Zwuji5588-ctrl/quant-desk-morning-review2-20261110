# P4-B4 异常处理矩阵（准备稿）

- 工作包：P4-B4　分支：`sprint/phase4-forward-sim-prep`
- 原则：检测不到 = 不安全；无法确定 = fail closed（WAITING_DATA / BLOCKED / kill_switch），不猜测、不补数、不顺延。
- “测试证据”列指向本分支 `tests/test_phase4_synthetic_stress.py`（P4-B6）或 3a079d7 上既有测试；“设计”表示尚无自动化测试。

| # | 场景 | 检测方法 | 处置 | fail-closed | 恢复条件 | 证据 |
|---|---|---|---|---|---|---|
| E01 | 委托未成交（目标会话无数据） | 目标会话 K 线缺失/未核验 | 委托保持 SUBMITTED，市场标 WAITING_DATA；不改价、不顺延到别的会话 | 是 | 目标会话数据双源核验通过 | 设计 |
| E02 | 部分成交 | fill_simulated 累计 < requested | 状态 PARTIALLY_FILLED；剩余只能通过新的 fill 事件或 `cancel_remaining` 结束；**禁止重复 submit 当重试** | 是 | — | P4-B6 S2c（记录现有“重复提交会继续成交”的行为） |
| E03 | 重复成交事件 | 同 `fill_event_id` 再次到达 | 空操作；数量不同 → `FillReplayConflict` 拒绝 | 是 | — | P4-B6 S2a/S2b/S2 冲突用例 |
| E04 | 重复委托（同 client_order_id 同内容） | idempotency_key 已存在 | 返回已有订单，不新建 | 是 | — | P4-B6 S1/S2（订单数 == 不同 coid 数） |
| E05 | 同 client_order_id 不同内容 | content_diff 非空 | `IdempotencyConflict`，写 paper_idempotency_conflicts，状态不变 | 是 | 人工审查 | P4-B6 S2 冲突用例 |
| E06 | 超量成交 | fill qty > remaining | `FillOversizeError` 拒绝，状态不变（超出 1e-7 也拒绝） | 是 | — | P4-B6 S2d |
| E07 | 拒单 | 模拟器 reject | 状态 REJECTED，释放预留 | 是 | — | 既有 WP-P/WP-R 测试 |
| E08 | 撤单 | `cancel_remaining` | 只撤剩余，已成交部分保留；撤后到达的已确认成交仍记账 | 是 | — | 既有 WP-P 测试 |
| E09 | 进程崩溃（成交已落库、现金未应用） | 重启时 `recover_unapplied_fills` | 补应用一次，不重复 | 是 | 一致性五项通过 | P4-B6 S4 |
| E10 | 进程崩溃（其他阶段） | 生命周期停在 CREATED/SUBMITTED/ACK | ACK 无成交 → UNKNOWN，不重发 | 是 | 人工确认 | 既有 WP-M/WP-U 测试 |
| E11 | 断网 / 数据源超时 | 抓取失败或超时 | 该市场当日 WAITING_DATA；另一市场照常 | 是 | 下次抓取成功并核验 | 设计（与 CG_v1 一致） |
| E12 | 数据延迟（Nasdaq 晚发布） | 第二源缺最新会话 | WAITING_DATA；不用单源补位 | 是 | 第二源出现且一致 | 设计；发布延迟证据仅 1 次观测（WEAK） |
| E13 | 双源不一致 > 0.10% | 偏差计算 | WAITING_DATA，保存原始响应 + 哈希 | 是 | 人工判定 | 设计（现行 RUNBOOK 规则） |
| E14 | 未收盘 K 线混入 | CC_v1 | 拒绝该 K 线并记录原因 | 是 | — | 第二轮/第三轮测试 |
| E15 | 账户串户 | 每个事件前后其他账户快照不变 | 立即 kill_switch 全部账户 | 是 | 根因修复 + 审计 | P4-B6 S1 + 反证 S5b |
| E16 | 成交价/成交行被篡改 | `consistency_report` cash/qty 不变量 | 账户 kill_switch，保留现场 | 是 | 人工审查 | P4-B6 S3 |
| E17 | 最新订单账本哈希被篡改 | tip_match | 同上 | 是 | 人工审查 | P4-B6 S3 |
| E18 | **非最新订单账本哈希被篡改** | 现有 `consistency_report` **检不出**（P4-F2） | 需要增加整链校验（账户事件链独立校验器可检出资金类篡改） | **否（缺口）** | 修复后重测 | P4-B6 S3 gap（xfail strict） |
| E19 | 账本截尾（删最后 N 条） | 需外部锚点比对 tip | 日报记录 tip 哈希作为锚点 | 部分 | — | 设计；第三轮已登记的已知局限 |
| E20 | HOLD 状态无法确认 / 哈希链校验失败 | `failstop.chain_verify` | 不运行 | 是 | 链校验恢复 | 第三轮 P1-H |
| E21 | 时钟异常 / 时间回拨 | 生产链不接受外部时间参数（第三轮 P0） | 不运行 | 是 | — | 第三轮 P0-A（由工作流 A 复核） |
| E22 | 交易所假日 / 半日市 | 交易所日历 | 委托目标会话顺延规则 **未定义** → BLOCKED，不得自行顺延 | 是 | 规则经用户批准 | 设计 |
| E23 | 公司行动（拆股/分红）| 复权比例变化 | 持仓按公司行动调整需人工确认；未确认 → NOT_VERIFIED | 是 | 人工确认 | 设计 |
| E24 | 极端行情（单日涨跌超阈值） | 收益率 > 预设阈值 | 继续按规则处理但在日报标红；触发 slippage spike → kill switch | 是 | — | 既有 kill switch |
| E25 | 正式库路径被误用 | `is_official_desk_db` / `refuse_official_db` | 抛 `OfficialDatabaseForbidden` | 是 | — | P4-B6 S6 + 既有 WP-O 测试 |
