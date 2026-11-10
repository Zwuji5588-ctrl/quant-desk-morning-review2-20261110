# 2026-11-10 第二轮审阅修正报告（WAITING_DATA 下游传播）

- 分支：`sprint/morning-20261110-data-gates`（`/workspace/quant-desk-morning1110`）。
- 起点：ba690a5，开工前检查过：工作树干净，分支正确。
- 本轮新增提交：ced8829（测试先行，红）→ 43fcf5f（修复）→ 830e99a（补变异存活用例）→ 本报告所在提交。
- 已有报告和证据**没有覆盖**。新证据单独放在 `evidence/review2/`。
- 正式 7c3e4b7、desk.sqlite、HOLD、账本、8 笔 pending、两个账户：**全部没有修改**。没有启动正式 Builder，没有合并，没有推送，没有产生费用。

## 总览
| 项 | 分类 | 结论 |
|---|---|---|
| P1-1 Scout 的 WAITING_DATA 处理 | **VALID**（合成数据 + 真实 `scout.main` 集成测试 + 变异测试） | 只有 verdict==OK 才计算 volume_anomaly；WAITING_DATA 和 DATA_ERROR 都改为产生数据质量发现 |
| P1-2 夜间审计的 WAITING_DATA 语义 | **VALID**（真实 `nightly_quant_audit.main` 在临时根目录运行） | WAITING 时指标只作历史参考，加显著横幅，不产生“通过”，不淘汰，不升级；DATA_ERROR 停止并记为 error |
| P1-3 晨报正式生成路径闭环 | **VALID**（代码生成路径）/ **WEAK**（例行代理撰写路径，见下） | `morning_brief.main` 和 `save_brief.py` 两条路径都必须经过 `brief_facts` 检查；失败时在晨报顶部显著报错 |
| 真实 11-10 晨报回放 | **VALID** | 新检查能抓出 MSFT/QQQ 盘中价被当作收盘价（INCONSISTENT） |
| DSR 0.95 / HOLD 防护 | **VALID** | 门槛和注册闸门文件都没变（n06、h01、h02、g01） |

## P1-1 Scout（`src/jobs/scout.py::_volume_anomaly`）
**问题。** 旧代码只拦截 DATA_ERROR。WAITING_DATA 时 `accepted_frame` 不为空，代码会继续用旧 K 线计算量能异动。另外，旧代码不传消费时刻，`stale_vs_now` 检查从不生效。

**修复：**
1. 只有 `verdict == "OK"` 并且 `frame` 不为空时才计算，并且只使用 `frame`（OK 时才有值），不再使用 `accepted_frame`。
2. 消费时刻 `now_utc` 默认取真实时钟，绝不跳过。`main()` 在采集完成后取 `_now_utc()`，并传给每个符号。
3. 非 OK 时返回 `category=data_quality` 发现：`actionable=0`，标题带 verdict。body 记录 verdict、issues（例如 `stale_vs_now`、`source_delay`）、rejected、`data_complete_through`、`expected_last_closed`、`expected_last_closed_at_now`、抓取时间和依据，以及评估时刻。
4. WAITING_DATA 不会被降级成 OK。DATA_ERROR 保持 fail closed（缺元数据、无时区、重复日期都属于 DATA_ERROR）。
5. 原始 CSV 只读不写（`test_s06` 比较了运行前后的 sha）。

**对已有测试的影响：** `test_w03`（第一轮）原本依赖“不传 now 就跳过过期检查”的宽松默认值，现在改为显式传入与抓取同时的 now，断言没有改变。这是本轮唯一修改的已有测试。

## P1-2 夜间审计（`scripts/nightly_quant_audit.py`）
**新增：**
- `market_data_status`：按市场取最严重的 verdict（DSR 的试验池覆盖整个市场的所有符号，所以只要有一个符号过期，该市场全部结果都只能作历史参考）。
- `effective_verdict`：
  - OK：保留预注册结论。
  - WAITING_DATA：结论固定为“待验证”，同时记录 `raw_verdict`。不进入 Builder（advance=False），不写入墓地，不改变策略状态。
  - 其他状态：直接抛异常。
- `data_status_banner`：报告标题下方加显著横幅“⚠️ 数据不完整或已过期（WAITING_DATA）……仅为历史参考，不是最新完整样本外结果……不产生任何模拟信号/订单/成交。DSR 门槛 0.95 不变。”，并逐符号列出完整截止日、应有日期和原因。

**main 的改动：**
- 表格的结论列写成“待验证（历史参考·原=X·数据过期）”。
- `strategy_db.jsonl` 每条记录增加 `raw_verdict`、`data_status`、`historical_reference_only`；`advance_to_builder` 还要求数据状态为 OK。
- summary 增加 `data_status`；job_runs 的 message 增加 `data_status=...`；实验登记的 verdict 用有效结论。

**DATA_ERROR：** 任何符号检查失败（或输入无法读取）时，先把 job_runs 写成 `error`，message 为 `DATA_ERROR: ...`，再抛异常停止。不会留下 `running` 行，不写 audits，也不生成报告（`test_n05`）。

**说明：** 夜间审计本来就不产生模拟信号、订单或成交。`test_n03` 额外断言了 paper_orders 为 0。DSR 门槛 0.95 和 `dsr["dsr"] >= GATES["min_dsr"]` 都没有改。

## P1-3 晨报正式生成路径闭环
**生成路径核查结论（VALID）：**
- 正式晨报 `reports/brief_2026-11-10.md` **不是** `jobs/morning_brief.py` 生成的（那个生成英文 “Morning Brief”）。它由 Builder 例行代理撰写中文文本，再通过 `scripts/save_brief.py` 保存并写入 `brief_registry.jsonl`（run_id c72ed7，23:13:19Z）。
- 所以闭环必须覆盖**两条**路径。第一轮的 `brief_consistency.check_brief` 只是一个独立函数，任何生成路径都没有调用它，审阅意见成立。

**新模块 `src/paper/brief_facts.py`（只读）：**
- `symbol_statuses`：每个符号跑 CC_v1，记录被拒绝 K 线的原始值和抓取时间。
- `run_record_from_artifacts`：从运行目录的机器产物重新计算运行事实：
  - outcome 来自 `run_manifest.json` 的 results；
  - fills 来自 `ledger_records.jsonl` 的 processed_bars 加上 `builder_status.orders_placed`；
  - blocked_versions 和运行时的 operator_hold 来自 `continuity_gate.json`；
  - 当前 HOLD 读自 `hold_registry.jsonl`；
  - Nasdaq 最新日期**直接解析本次运行保存的原始响应体**，并复核 sha256，同时与元数据声明的日期比对。
  - 不使用代理写的 operator note。
- `price_lines` 的输出规则：
  - OK：显示“收盘 D = X”。
  - WAITING_DATA：显示“⚠️ … 数据完整至 D，应有 E；历史参考值 D = X（非最新收盘）”。
  - DATA_ERROR：不显示价格。
  - 被拒绝的 K 线：显示“盘中数据/未收盘，抓取时间 T，非收盘价”。
- `verify_brief_text` 检查以下几项：
  1. 结构化事实块 `<!-- BRIEF_FACTS_V1 {...} -->`：缺失时判为 NOT_VERIFIED。
  2. run_id、outcome、fills、HOLD、被挡版本、Nasdaq 日期与运行记录一致（复用 `check_brief`）。
  3. 每个“收盘”声明都必须来自 CC_v1 OK，并且等于最后一根已收盘 K 线的值。
  4. **正文扫描**：同一行里出现符号和一根抓取时未收盘 K 线的值，却没有标“盘中”，判为 INCONSISTENT。这一条能抓住代理手写正文的问题。
  5. 正文里 Nasdaq 日期声明的启发式检查：只给出“需人工核对”警告，不判失败。
- `verify_and_mark` **从不抛异常**：检查自身崩溃时判为 NOT_VERIFIED，横幅显示在顶部，原文完整保留在横幅下方。

**`jobs/morning_brief.py` 的改动：**
- 第 3 行是数据状态摘要（列出非 OK 的符号）。
- 新增“价格与运行事实”段：所有价格只来自 CC_v1；Nasdaq 日期取自原始响应；运行事实的声明来自 job_runs（即晨报展示的内容），与运行目录重新计算的事实交叉核对。
- 末尾附事实块，写盘前执行 `verify_and_mark`，并写一行“一致性检查：STATUS”。
- 结果不是 CONSISTENT 时，job_runs 记为 `error`，message 为 `brief consistency STATUS: path`。
- “数据门禁状态”段改用同一个 now；非 OK 的值写成“历史参考值”，不再写“收盘价”。

**`scripts/save_brief.py`（例行代理路径）的改动：**
- 保存前执行同一套检查。不通过时，横幅加在原文**之上**，原文逐字保留；registry 记录增加 `consistency`。
- 新增 `--now` 参数，只用于测试；文件名仍按真实时钟。
- 检查模块无法加载或输入无法读取时，同样加 NOT_VERIFIED 横幅。

**真实 11-10 晨报回放（`scripts/morning1110_review2_brief_replay.py`，只用副本）：**
- 按 23:13:19Z 时的原始存档重建行情。
- 结果为 **INCONSISTENT**：
  - ❌ QQQ 679.23 和 MSFT 547.31 是抓取时（20:06:52Z）还没收盘的 K 线，正文没有标“盘中”；
  - ❓ 缺少事实块；
  - ⚠️ “Nasdaq 文件最后一行是 2026-11-02”与原始响应的 11-06 不一致。另一条 11-04 的警告是历史证据段，属于启发式误报，所以只作警告。
- 证据：`evidence/review2/real_brief_replay.json`。

## 未在本轮处理（交给用户决定）
- 例行代理的 Builder 提示词需要在晨报里输出 `BRIEF_FACTS_V1` 事实块。在那之前，代理写的每份晨报都会带 NOT_VERIFIED 横幅：显式报错是有意设计，不会静默。改提示词属于例程配置变更：**BLOCKED（需用户批准）**。
- 以上修复都没有合入正式 7c3e4b7（不授权）。
