# 第五阶段（工作流 C）阶段报告：策略筛选与组合风险复核（离线、只读）

- 分支：`sprint/phase5-strategy-review`，基点 `3a079d7`；文件 SHA256 见交付包 SHA256SUMS 与 `/workspace/phase3_6/EVIDENCE_INDEX.md`
- 性质：离线研究；未修改既有策略登记（`config/strategy_registry.yaml`）、实验登记（`reports/experiment_registry.jsonl`）和第二阶段结果；未运行新假设；费用 $0；未联网。

## 1. 交付物

| 交付物 | 文件 |
|---|---|
| 策略证据总表 | `reports/phase5/P5_C2_EVIDENCE_TABLE.md`（机器可读：`data/C2_evidence_table.json/.csv`） |
| 数据质量问题清单 | `reports/phase5/P5_C1_DATA_QUALITY_ISSUES.md`（`data/C1_data_quality.json`） |
| 独立复现对照 | `reports/phase5/P5_C3_REPRODUCTION.md`（`data/C3_reproduction.json`） |
| 单策略与组合风险报告 | `reports/phase5/P5_C4_RISK_REPORT.md`（`data/C4_risk.json`、`C4_corr_*.csv`） |
| 成本敏感性分析 | `reports/phase5/P5_C5_COST_SENSITIVITY.md`（`data/C5_cost_sensitivity.json`） |
| 证据等级与未解决问题 | `reports/phase5/P5_C6_EVIDENCE_GRADES.md` |
| 后续研究假设登记表 | `reports/phase5/P5_C7_PREREGISTERED_HYPOTHESES.md` |
| 计算脚本 / 渲染脚本 | `scripts/phase5_strategy_review.py`、`scripts/phase5_render_reports.py` |
| 运行日志（命令、起止时间、耗时、退出码） | `reports/phase5/logs/*.log` |

报告里的所有数字由渲染脚本从 JSON 产物读取，没有手写数字；JSON 由计算脚本在固定快照上生成。

## 2. 结论（见各报告的数字）

1. **DSR ≥ 0.95 的变体：0 / 49**（原报告与本次复现一致）。门槛不变。
2. **没有任何变体可以推荐给第六阶段**：DSR 不达标，且没有任何前瞻证据。
3. 多数变体 OOS 总收益**落后于同标的买入持有**（具体个数见 C2 页眉），已逐个标出。
4. 证据等级：可继续观察 / 研究中 / 证据不足 / 未通过 的个数见 C6 §2；“可继续观察”≠ 通过。
5. 复现：在快照 20261104 上近似复现 49 个变体，交易次数全部一致，其余指标差 ≤ 0.01；逐字节复现因原始 CSV 未保留而 NOT_VERIFIED。
6. 组合：只分析“全部变体等权”这一种组合，不做事后挑选；其回撤低于买入持有但美股收益明显落后，不构成超额证据。
7. 成本：一部分变体在成本翻倍时就亏损或打平（C5 §3 列出）。

## 3. 判定

| 项 | 判定 |
|---|---|
| 证据总表完整性（49/49，全部字段来自既有结果） | PASS（本包范围） |
| 数值复现 | WEAK（近似复现；逐字节 NOT_VERIFIED） |
| 数据质量 | 10 项问题已登记，其中 DQ-01、DQ-03 为 NOT_VERIFIED |
| 策略统计检验 | **FAIL**（0/49 达到 DSR 0.95） |
| 向第六阶段推荐策略 | **BLOCKED** |

## 4. 未解决问题

- DQ-01 / DQ-03：第二阶段原始输入未保留，无法证明是否混入未收盘 K 线（影响至多 1 根）。
- 加密 PBO 高，变体相关性导致有效独立试验数小于名义数。
- 实际成本未实测（H-P5-01，依赖前瞻模拟）。
- H-P5-01 ~ H-P5-07 均为“已登记·未运行”。

## 5. 工作包提交

| 提交 | 说明 |
|---|---|
| `90ba6ad` | feat(phase5): read-only offline review + report renderer (snapshot 20261104, formal data copied to temp, no network, $0) |
| `8d37b0d` | docs(phase5/P5-C1): data quality issue list (coverage, dual-source, revisions, unclosed bars) |
| `0e6c62a` | docs(phase5/P5-C2): 49-variant evidence table incl. buy-and-hold lag flags (no rows dropped) |
| `545da3a` | docs(phase5/P5-C3): independent approximate reproduction of 49 variants on snapshot 20261104 |
| `10990a8` | docs(phase5/P5-C4): single-strategy and all-variants equal-weight portfolio risk (descriptive, no post-hoc subset) |
| `d1ac540` | docs(phase5/P5-C5): cost sensitivity 0x-5x and breakeven cost multiples |
| `6a4653d` | docs+test(phase5/P5-C6): evidence grades under pre-declared rules (DSR 0.95 unchanged, no pass) + invariant tests |
| `56a383c` | docs(phase5/P5-C7): pre-registered follow-up hypotheses (registered, not run) |

## 6. 测试

- 产物不变量：`reports/phase5/logs/P5_invariants_pytest.log`（6 passed，退出码 0）
- 本分支全量：`reports/phase5/logs/P5_full_suite_pytest.log`（379 passed，退出码 0；= 基点 373 + 本包 6）
