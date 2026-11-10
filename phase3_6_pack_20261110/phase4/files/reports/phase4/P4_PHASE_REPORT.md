# 第四阶段（工作流 B）阶段报告：前瞻模拟验证准备（隔离环境）

- 分支：`sprint/phase4-forward-sim-prep`，基点 `3a079d7`
- 性质：只做准备与合成数据测试。未启动正式前瞻模拟；未写正式库/账本；未运行正式 Builder；费用 $0。

## 1. 工作包提交

| 工作包 | 提交 | 文件 |
|---|---|---|
| P4-B6 | `2a653d4` | reports/phase4/logs/P4_B6_synthetic_stress_pytest.log reports/phase4/logs/P4_full_suite_pytest.log tests/test_phase4_synthetic_stress.py  |
| P4-B1 | `1861841` | reports/phase4/P4_B1_RUNBOOK.md  |
| P4-B2 | `ff0c4c6` | reports/phase4/P4_B2_EVENT_LEDGER_SPEC.md  |
| P4-B3 | `f6a8437` | reports/phase4/P4_B3_DATA_INTEGRITY.md  |
| P4-B4 | `7ae233d` | reports/phase4/P4_B4_EXCEPTION_MATRIX.md  |
| P4-B5 | `924f791` | reports/phase4/P4_B5_REPORT_TEMPLATES.md  |
| P4-B7 | `4b01d8a` | reports/phase4/P4_B7_ENTRY_CRITERIA_BLOCKERS.md  |

## 2. P4-B6 合成压力测试结果

- 命令与原始输出：`reports/phase4/logs/P4_B6_synthetic_stress_pytest.log`（14 passed, 1 xfailed，退出码 0）
- 本分支全量：`reports/phase4/logs/P4_full_suite_pytest.log`（387 passed, 1 xfailed，退出码 0；基点 3a079d7 的 373 项 + 本包 15 项，其中 1 项为 strict xfail）
- 所有测试只用 `tmp_path` 下的合成 SQLite；模块级 fixture 在测试前后对正式 `desk.sqlite` 做只读 SHA256 + mtime 比对，必须不变。

| 用例 | 覆盖 | 结果 |
|---|---|---|
| S1/S2 × 3 个随机种子 | 两市场×两账户随机事件流；每个事件前后其他账户快照不变；成交事件+终态订单原样重放、成交事件乱序重放后状态完全不变；订单数 = 不同 client_order_id 数；五项不变量 | 通过 |
| S2 冲突 | 同 client_order_id 不同内容 → IdempotencyConflict；同 fill_event_id 不同数量 → FillReplayConflict；状态不变 | 通过 |
| S2c | 设计行为记录：重复提交 PARTIALLY_FILLED 订单会继续请求剩余数量（不新建订单、不超量） | 通过（作为行为记录） |
| S2d | 超量成交（超出 1e-7）被拒绝且状态不变 | 通过 |
| S3 篡改成交价 / 删除成交行 / 篡改最新订单账本哈希 | consistency_report 检出 | 通过 |
| S3 账户事件链 | 测试侧独立校验器整链重算 paper_account_events，可定位被篡改的事件，其他账户不受影响 | 通过 |
| S3 gap | **非最新订单账本哈希被篡改，consistency_report 检不出** | strict xfail（已知缺口 P4-F2） |
| S4 | 成交落库后、现金应用前崩溃 → 重启后一致、不重复记账、其他账户不受影响 | 通过 |
| S5 反证 | 关闭成交事件去重后，同样的重放被检出 | 通过 |
| S5b 反证 | 把资金记账错误地指向另一账户，被隔离检查检出 | 通过 |
| S6 | 正式库路径识别 | 通过 |

## 3. 发现

| 编号 | 发现 | 级别 | 建议 |
|---|---|---|---|
| P4-F1 | 现有幂等语义下，同一 client_order_id 重复提交一个 PARTIALLY_FILLED 订单，会再次向模拟器请求剩余数量并产生新的模拟成交（不新建订单、不超量）。“整条事件流原样重放是空操作”只对成交事件与终态订单成立。 | 中（设计约束） | 前瞻调度器不得把重复 submit 当作无害重试；剩余部分只通过成交事件或 cancel_remaining 处理（已写入 RUNBOOK §3、异常矩阵 E02、准入条件 EC-09） |
| P4-F2 | `consistency_report` 只比对最新成交订单的 ledger_hash 与 paper_ledger_tips；非最新订单的 ledger_hash 被篡改检不出；中间哈希会被后续成交覆盖（代码注释已说明）。账户事件表 paper_account_events 可整链重算，但现有一致性报告没有调用整链校验。 | 中（完整性缺口） | 增加整链校验（可参考测试中的独立校验器）；修复前列为准入条件 EC-08。**本包未改 src 代码**（新开发包需用户指示） |
| P4-F3 | 合成流生成时，部分成交剩余量因浮点舍入超出 1e-7 即被 FillOversizeError 拒绝 —— 防护按设计工作；前瞻调度器计算剩余量时必须向下取整 | 低 | 写入异常矩阵 E06 |

## 4. 文档交付

P4-B1 RUNBOOK、P4-B2 字段规范、P4-B3 数据完整性/双源、P4-B4 异常矩阵（E01–E25）、P4-B5 日报/周报模板、P4-B7 准入条件与阻塞项，均在 `reports/phase4/`。

## 5. 判定

| 项 | 判定 |
|---|---|
| 合成压力测试（账户隔离、订单幂等、崩溃恢复） | PASS（本包范围、合成数据、临时库） |
| 事件完整性 | **WEAK**（P4-F2 缺口） |
| 前瞻模拟准备文档 | 完成初稿，待审阅 |
| 正式前瞻模拟运行 | **BLOCKED**（EC-01 ~ EC-10 未满足，见 P4-B7） |

注意：合成测试通过 ≠ 生产验收通过；不得据此启动正式前瞻运行。
