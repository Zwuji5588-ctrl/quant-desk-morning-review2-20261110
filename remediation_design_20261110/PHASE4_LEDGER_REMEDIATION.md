# 第四阶段账本缺陷整改设计（PHASE4_LEDGER_REMEDIATION）

> 本轮只做设计，没有修改生产代码。基线是第四阶段分支 6ca4125，order_txn.py 与 3b715fe 是同一个 blob（c59c12f6）。
> 复现证据：`evidence/R03_phase4_repro_on_6ca4125.txt`，9/9 复现当前行为；只用合成临时库，没有打开正式库。

---

## P4-F2 非最新订单哈希被篡改检不出；生产一致性检查不校验整条链

**当前实现缺口**（6ca4125:src/paper/order_txn.py）

| 缺口 | 位置 | 复现 |
|---|---|---|
| tip 只比对“最新成交订单的 ledger_hash”与 paper_ledger_tips | 1065-1089、1234-1250 | `test_cur_f2_non_tip_order_hash_tamper_undetected`：篡改最早订单的 ledger_hash，报告全部为真 |
| 订单行上的 ledger_hash 每次成交都被覆盖，中间哈希不保留，无法仅凭 paper_orders 重算链 | 374-483 | 代码审查（注释 1066-1071 已写明） |
| `consistency_report` 完全不读 paper_account_events（它本身有 prev_hash / event_hash 链） | 1130-1259 | `test_cur_f2_independent_verifier_only_in_tests` |
| 账户事件被修改、删除、重复或交换顺序时，生产报告不报警（现金和持仓由 fills 重算，与事件表无关） | — | `test_cur_f2_account_event_chain_tamper_undetected_by_report` 的 4 个参数全部复现；同时，测试侧的独立校验器能检出 |
| 账户事件哈希不包含 created_at_utc 和 fill_event_id，没有连续 seq；删除末尾事件并同时回退 tip 时检不出（与 DEF-H1 同类，需要外部锚点） | account_isolation.py:649-694 | 代码审查 |
| 成交的 fill_hash = ledger_hash(order_id, payload)，只按订单计算，没有跨成交成链 | 374-410 | 代码审查 |

**目标数据结构**
新增只追加的表 `paper_ledger_entries`，作为每个账户唯一的事件链（迁移脚本建表，并装上禁止 UPDATE/DELETE 的触发器）：

```
paper_ledger_entries(
  id INTEGER PRIMARY KEY,
  market TEXT NOT NULL, account_id TEXT NOT NULL,
  entry_seq INTEGER NOT NULL,              -- 每账户从 0 起连续
  entry_type TEXT NOT NULL,                -- ORDER_CREATED / RESERVE / FILL / CASH_APPLY / RESERVE_RELEASE / CANCEL / REJECT / UNKNOWN_MARK / MIGRATION_GENESIS
  order_id INTEGER, client_order_id TEXT, fill_event_id TEXT,
  qty REAL, price REAL, cash_delta REAL, reserved_delta REAL, cash_after REAL, reserved_after REAL,
  payload_json TEXT NOT NULL,              -- 规范化 JSON（sort_keys、固定分隔符）
  created_at_utc TEXT NOT NULL,
  prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL,
  hash_version TEXT NOT NULL DEFAULT 'LE_v1',
  UNIQUE(market, account_id, entry_seq),
  UNIQUE(entry_hash),
  UNIQUE(fill_event_id, entry_type)        -- 同一成交事件同一类型只能入账一次
)
paper_ledger_tips 增加 entry_count、last_entry_seq 两列（tip_hash 保留）
paper_orders 增加 last_entry_hash（不再覆盖 ledger_hash 的历史含义；旧列保留只读）
```

entry_hash = sha256(prev_hash ‖ canonical({market, account_id, entry_seq, entry_type, order_id, client_order_id, fill_event_id, qty, price, cash_delta, reserved_delta, cash_after, reserved_after, created_at_utc, payload_json}))

**全链重算算法**（新的生产函数 `verify_full_ledger(conn, market, account_id) -> dict`，consistency_report 必须调用它）
1. 按 entry_seq 升序读取该账户全部条目。
   - 要求 seq 从 0 连续，不连续表示删除或插入；
   - id 顺序与 seq 顺序一致，否则表示重排；
   - prev_hash 衔接，否则表示断链；
   - 逐条重算 entry_hash，不一致表示内容被修改。
2. 唯一性：(fill_event_id, entry_type) 不重复（重复事件）；同一 order 的 FILL 条目数等于 paper_fills 中该订单的行数。
3. 交叉核对：
   - 每笔订单 Σ FILL.qty = paper_fills Σqty = paper_orders.filled_qty，remaining = requested − filled ≥ 0；
   - 每个 fill_event_id 在 entries 和 paper_fills 中一一对应；
   - 用 CASH_APPLY 和 RESERVE 条目重放 cash / reserved，等于 paper_accounts；
   - 用 FILL 条目重放持仓，等于 paper_positions；
   - 末条 entry_hash = paper_ledger_tips.tip_hash，entry_count = 条目数；
   - 每笔订单的 last_entry_hash 等于该订单最后一条条目的 hash；这一项覆盖“非最新订单被篡改”的情况；
   - paper_account_events（旧表）在迁移后同样整链校验（沿用测试侧算法，提升为生产代码）。
4. 输出 `{ok, account, violations:[{kind, entry_seq, detail}], entries, tip}`。consistency_report 增加 `full_chain_ok` 和 `full_chain_violations` 两个字段，并纳入不变量。
5. **校验失败时不得继续模拟成交**：submit_idempotent、apply_fill_event 和 cancel_remaining 入口先做廉价检查（tips.entry_count 与 tip_hash 等于末条条目）；每次运行开始做一次全链校验。任一失败 → 抛出 `LedgerIntegrityError`，账户进入 HALT（failstop.halt 记录原因）。不自动恢复，只有用户批准后才能 resume。

**迁移兼容方案**
- 正式库现状：只读复核为 paper_orders 0 行、paper_positions 0 行；正式代码 7c3e4b7 中**没有** order_txn 和 paper_fills。所以正式迁移就是“建空表 + 写创世条目”，数据风险低，但 schema 要从 7c3e4b7 的旧结构经过 WP-K…U 的全部迁移，这是合并本身的风险，需单独批准。
- 已有数据的库（例如测试副本或未来的数据）：
  - 写一条 `MIGRATION_GENESIS` 条目，payload 是迁移时全部旧行的规范化快照哈希（paper_orders、paper_fills、paper_account_events、paper_accounts、paper_positions、paper_ledger_tips），同时把快照文件存入证据目录；
  - 旧数据中被覆盖的中间哈希**无法补证**，报告标注 `legacy_intermediate_unverifiable=true`；只对迁移之后的条目给出 full_chain_ok；
  - 旧的 account_events 链先用整链算法校验，失败就不迁移，进入恢复流程。
- 读兼容：旧读者忽略新表和新列；新代码在没有 entries 表时判 `NOT_VERIFIED`（不是通过）。

**故障注入测试**（合成库；每项都要求 full_chain_ok=False，并且后续的 submit 和 apply_fill_event 被拒绝）
- 修改中间条目的 qty、price、cash_delta；
- 删除中间条目；删除末条并同步回退 tips（**需要外部锚点**，与 DEF-H1 相同，列为已知局限并联到锚点设计）；
- 交换两条条目的 seq；
- 复制一条条目（UNIQUE 拦截，或绕过触发器后由校验器检出）；
- 篡改非最新订单的 last_entry_hash 或旧 ledger_hash；
- 篡改 paper_ledger_tips.entry_count；
- paper_fills 多一行或少一行；
- account_events 修改、删除、重复、重排（R03 的 4 种）；
- 跨账户：把 A 账户的条目改成 B 账户 → 两边都报。

**旧账本恢复方案**
1. 发现校验失败 → 账户 HALT；把整个 SQLite 文件以只读方式复制到证据目录（sha256 登记）。不修改原库。
2. 用三个独立来源重建期望状态：paper_fills（成交事实）、JSONL outbox 旁路（journal）、run 目录事件文件（R3-2）。
3. 生成差异报告：哪些条目可以由两个以上来源互证，哪些只有单一来源。
4. 由用户决定：(a) 以互证结果为准，写一条 `RECOVERY` 条目，附上差异报告哈希；或 (b) 废弃该账户链，另开新账户（paper 账户）。不自动修复，不删除旧记录。

**正向测试**：多账户随机流（沿用 P4 的 3 个种子）、重放、乱序成交事件 → full_chain_ok 恒真，tip 和计数一致。
**回归测试**：test_phase4_synthetic_stress 全部（其中 S3 gap 的 strict xfail 改为正向）、wpK/M/O/P/R/S/T/U、全量 pytest。
**迁移风险**：新增约束可能让旧测试夹具中的直接 SQL 写入失败，需要逐个清点；性能方面，每次运行做一次全链校验，按当前规模（每账户 < 1000 条）可以忽略。
**回滚方法**：新表和新列只追加。回滚代码后，旧代码不读它们；保留数据作审计。如果需要撤销 schema，在副本中重建，不在原库上 DROP。
**是否需要用户批准**：**需要**（U-10：数据库 schema、生产一致性判定、HALT 行为）。

---

## P4-F1 重复提交 PARTIALLY_FILLED 订单会隐式触发新的模拟成交

**当前行为与差距**

| 目标语义（指令第三节） | 当前实现（6ca4125） | 差距 |
|---|---|---|
| 同一 client_order_id、同一内容重复 submit → 幂等重放，不隐式触发新成交 | `_finish_existing` 对 PARTIALLY_FILLED 且有剩余的订单返回 `_continue`（539-543）；submit_idempotent 对剩余量调用 `_sim_decision`（737）。复现：重复 submit 后成交数 +1 | **不满足** |
| 剩余数量只能来自明确的后续调度事件或独立成交事件 | 已有 `apply_fill_event`（978）和 `cancel_remaining`（930），但 submit 也能补成交 | **不满足**（多出一条隐式路径） |
| 同一 client_order_id、内容不同 → 冲突并拒绝 | IdempotencyConflict（505-517）；复现 `test_cur_f1_same_coid_different_content_conflicts` | 满足 |
| fill_event_id 重复且内容不同 → 拒绝 | 391-397；复现 `test_cur_f1_fill_event_id_reuse_with_different_content_rejected` | 满足 |
| 剩余数量 ≤ 原数量 − 累计有效成交 | FillOversizeError（381-385，容差 1e-9） | 满足（P4-F3：调度器需向下取整） |
| “没有超量”不能当作安全通过条件 | phase4 的 `test_s2c` 用“没有超量 + 不变量成立”作为通过条件 | 需要增加“没有隐式成交”的断言 |

**现有契约冲突（重要）**：`tests/test_paper_engine_idempotency.py::test_k3_15_partial_then_resubmit`（6ca4125 和 3b715fe 都有，256-271）明确断言“PARTIALLY_FILLED 不是终态，之后的 submit 可以补完剩余量”（WP-P 设计）。改变语义会让这个既有测试失败。按“不删除、弱化或跳过既有测试”的原则，**不能**直接改它，必须由用户批准契约变更（U-09）。在得到批准之前，只能并行增加新路径（见下文的“迁移”）。

**建议状态机**

```
submit(coid, content):
  无记录                       → 新建 → SUBMITTED → 模拟器 → {FILLED | PARTIALLY_FILLED | REJECTED | CANCELLED | UNKNOWN}
  有记录且内容不同              → IdempotencyConflict（不变）
  有记录且内容相同：
    CREATED/SUBMITTED 且无 sim_ack → 继续本地未完成工作（崩溃恢复，保留现有语义）
    ACKNOWLEDGED 且无成交        → UNKNOWN（保留现有语义，不重提交）
    PARTIALLY_FILLED            → 【改】纯重放：返回已存订单，不调用模拟器，不产生事件
    FILLED/CANCELLED/REJECTED/UNKNOWN → 返回已存订单（不变）

剩余数量只能经由：
  apply_fill_event(fill_event_id, qty, price)   ——独立成交事件（已有）
  schedule_remaining(coid, schedule_event_id)    ——【新】显式调度事件；schedule_event_id 幂等：同 id 同内容→空操作，同 id 不同内容→冲突
  cancel_remaining(coid)                          ——撤销剩余（已有）
约束：任何成交 qty ≤ requested − Σ有效成交（向下取整到最小交易单位，P4-F3）
```

**测试**
- 正向：
  - 部分成交后重复 submit N 次 → 成交数、现金、持仓、tip 完全不变；
  - schedule_remaining(E1) → 恰好 1 次新成交；重复 E1 → 空操作；
  - apply_fill_event 补完 → FILLED。
- 负向：
  - schedule_remaining(E1) 内容不同 → 冲突；
  - 剩余为 0 时 schedule → 拒绝；
  - UNKNOWN 订单 schedule → 拒绝（UNKNOWN 语义不变）；
  - CANCELLED 后 schedule → 拒绝；
  - 超量 → FillOversizeError，状态不变。
- 故障注入：
  - schedule 事件已持久化、模拟成交前崩溃 → 恢复后恰好 1 次；
  - 成交已持久化、现金未应用时崩溃 → recover_unapplied_fills 只应用一次；
  - 同一 schedule_event_id 并发 → 只成交一次。
- 回归：wpK/M/P/R 系列（k3_09、k3_15～18、m1、wpp_*）、P4 的 S1～S6、全量 pytest。
- **“非超量”不能单独作为通过条件**：每个重放测试都必须同时断言成交数和成交事件 id 集合不变。

**迁移**
1. 先加入 `schedule_remaining`（只新增，不改变 submit）。
2. 经用户批准后，切换 submit 对 PARTIALLY_FILLED 的语义；同时把 test_k3_15 与 test_s2c 改写为断言新语义的测试，并在变更记录中逐条说明“契约变更”（不删除）。
3. 调度器（未来的前瞻模拟）只使用 schedule_remaining 和 apply_fill_event。正式数据库中当前没有 PARTIALLY_FILLED 订单（paper_orders 为 0 行），不存在存量迁移。

**回滚方法**：恢复 submit 的旧分支；schedule_remaining 可以保留，它是只新增的接口。
**是否需要用户批准**：**需要**（订单接口语义变更，以及既有契约测试的改写）。
