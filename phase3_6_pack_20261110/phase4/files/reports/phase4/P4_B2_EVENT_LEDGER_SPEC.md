# P4-B2 事件与账本字段规范（前瞻模拟用，准备稿）

- 工作包：P4-B2　分支：`sprint/phase4-forward-sim-prep`
- 依据：3a079d7 上临时库实测表结构（`init_db` + `PaperEngine` 迁移后，在临时目录生成，未触碰正式库）。下表“现有列”逐字来自 `PRAGMA table_info`；“需新增”是设计提案，**本工作包不改代码、不改正式库结构**。

## 1. 通用规则

1. 所有事件只追加（append-only），不更新、不删除；更正用新的 `correction` 事件引用原事件。
2. 每条事件必须带：`event_id`（确定性）、`market`、`account_id`、`created_at_utc`、`prev_hash`、`event_hash`、`is_simulated=true`、`run_instance`、`code_hash`、`data_hash`。
3. 哈希：`event_hash = sha256(prev_hash + canonical_json(payload))`，与现有 `paper.idempotency.ledger_hash` 同算法；创世 = 64 个 0。
4. 时间字段全部 UTC ISO-8601；报告展示时再转北京时间。
5. 每个市场、每个账户各自一条链；跨账户事件禁止。

## 2. 事件类型与必填字段

| 事件 | 必填字段 | 幂等键 | 说明 |
|---|---|---|---|
| `signal` | strategy_version, symbol, signal_ts, data_ts（所用最后一根已收盘 K 线时间）, side/flat, params_hash, data_gate_status | `sig:<market>:<strategy_version>:<symbol>:<signal_date>` | 不产生资金变化 |
| `order_created` | client_order_id, symbol, side, requested_qty, order_type, limit_price, target_session, reserved_cash | client_order_id（见 RUNBOOK §3） | 冻结买入时预留现金 |
| `order_rejected` | client_order_id, reason, rejected_at | client_order_id + `:reject` | 释放预留 |
| `order_cancelled` | client_order_id, reason, cancelled_qty | client_order_id + `:cancel` | 只撤剩余数量 |
| `fill_simulated` | fill_event_id, client_order_id, fill_seq, qty, price, fill_price_source（如 `D+1 open, yfinance+nasdaq 双源一致`）, bar_ts, fee, spread_cost, slippage_cost, cash_delta | fill_event_id（稳定，重放为空操作） | 部分成交 = 多条 fill_simulated |
| `position_snapshot` | symbol, qty, avg_price, mark_price, mark_source | `<account>:<date>:<symbol>` | 日终 |
| `account_snapshot` | cash, reserved_cash, equity, peak_equity, status | `<account>:<date>` | 日终 |
| `gate_result` | gate (CG_v1/DQ_v1/CC_v1/DGS_v1/dual_source), status, reasons | `<market>:<date>:<gate>` | 非 OK → 当日不出信号 |
| `incident` | type（见 P4-B4）, detected_at, action, resolved_at | 自增 + 哈希 | |
| `correction` | ref_event_id, reason, approved_by | ref_event_id + `:corr` | 只在人工审查后 |

## 3. 现有表结构与差距（实测）

| 表 | 现有列（实测） | 对前瞻模拟的差距（提案） |
|---|---|---|
| paper_orders | id, market, symbol, side, order_type, qty, limit_price, fill_price, filled_qty, status, fee, spread_cost, slippage_cost, strategy_id, reason, created_at_utc, filled_at_utc, meta_json, idempotency_key, lifecycle, content_hash, content_json, ledger_prev_hash, ledger_hash, sim_ack, requested_qty, account_id, strategy_version, signal_ts, run_instance, logical_seq, reserved_cash | 缺 `is_simulated`、`data_ts`、`target_session`；撤单/拒单只体现为 lifecycle 变化，没有独立事件行；`ledger_hash` 会被后续成交覆盖（中间哈希不保留，见 P4-F2） |
| paper_fills | id, order_id, fill_seq, qty, price, fee, spread_cost, slippage_cost, cash_applied, created_at_utc, fill_hash（`fill_event_id` 由 `migrate_partial_fills` 迁移时补上） | 缺 `fill_price_source`、`bar_ts`、`is_simulated` |
| paper_account_events | id, created_at_utc, market, account_id, order_id, event_type, cash_delta, reserved_delta, cash_after, reserved_after, prev_hash, event_hash | 可整链重算（P4-B6 S3 用独立校验器验证可检出篡改）；但现有 `consistency_report` **没有**调用整链校验 |
| paper_ledger_tips | market, account_id, tip_hash, updated_at_utc | 只存 tip；截尾（删最后几条）需要外部锚点才能发现 |
| paper_outbox | event_id, order_id, payload_json, payload_hash, created_at_utc, jsonl_sync_status, jsonl_offset, attempts, last_error | JSONL 是旁路副本，不是原子事务（代码注释已说明） |
| paper_idempotency_conflicts | id, created_at_utc, market, account_id, idempotency_key, existing_order_id, existing_content_json, attempted_content_json, diff_json, error_type | 可直接用作 `incident` 来源 |
| paper_accounts | id, market, account_id, currency, initial_capital, cash, reserved_cash, equity, peak_equity, status, updated_at_utc, notes | — |
| paper_positions | id, market, account_id, symbol, qty, avg_price, opened_at_utc, strategy_id | 缺 mark 价及来源（日终快照提案） |

## 4. 四种计数口径必须分开（与第三轮 P1-F 一致）

| 口径 | 定义 | 来源 |
|---|---|---|
| 委托数 | order_created 事件数 | paper_orders 行数 |
| 成交事件数 | fill_simulated 事件数（部分成交计多次） | paper_fills 行数 |
| 成交订单数 | 至少有 1 条 fill 的订单数 | DISTINCT paper_fills.order_id |
| 成交数量 | Σ fill.qty（按标的） | paper_fills.qty |

报告中任何一个口径缺失或彼此不一致 → 标 NOT_VERIFIED。

## 5. 模拟标记

- 每条成交事件 `is_simulated=true`，每份报告页眉写“模拟成交，非真实市场成交”。
- `fill_price_source` 必须写明价格出处（哪根 K 线、哪两个数据源、偏差）；没有双源一致的价格不得写成交。

## 6. 完整性校验（每日日终）

1. `consistency_report` 五项不变量：cash_match、positions_match、qty_consistent、tip_match、reserved_match，且 duplicate_keys 为空。
2. 账户事件链整链重算（P4-B6 测试中的独立校验器 `_verify_account_event_chain` 可作为参考实现）。
3. 外部锚点：每日把各账户 tip 哈希写进日报并纳入交付包 SHA256SUMS（零成本做法；不能防止有 sudo 权限的人同时改写本地和锚点，见 BLK-09）。
