# 统一任务看板（本轮执行后状态，2026-11-10 北京时间）

- 本文件是执行后的看板快照；首次交付的总计划（含初始看板）保持不变：`PHASE3_6_MASTER_PLAN.md`。
- 分支 tip：第三阶段（另一执行者，只读引用）`2ecb19e`；第四阶段 `6ca4125`；第五阶段 `2d4c19d`；第六阶段 `14b86f6`。提交与文件 SHA256 见 `EVIDENCE_INDEX.md`。

| 阶段 | 工作包 | 当前状态 | 前置条件 | 证据位置 | 风险/阻塞项 | 下一步 |
|---|---|---|---|---|---|---|
| 3 | P3-A1~A8 工程验收 | 进行中（另一执行者；本执行者未参与、未改动） | 3a079d7 | 分支 sprint/morning-20261110-phase3-acceptance（tip 2ecb19e） | 结论未出 | 等工作流 A 报告与 ChatGPT 审计 |
| 4 | P4-B1 RUNBOOK | 完成初稿 | — | reports/phase4/P4_B1_RUNBOOK.md | 美股第二源发布延迟只有 1 次观测（WEAK） | 审阅 |
| 4 | P4-B2 字段规范 | 完成初稿（含实测表结构差距） | — | reports/phase4/P4_B2_EVENT_LEDGER_SPEC.md | 缺 is_simulated 等字段（提案，未改代码） | 审阅 |
| 4 | P4-B3 数据完整性/双源 | 完成初稿 | — | reports/phase4/P4_B3_DATA_INTEGRITY.md | 加密第二源 NOT_VERIFIED；经济日历未定 | 用户决定数据源 |
| 4 | P4-B4 异常矩阵 | 完成初稿（E01–E25） | — | reports/phase4/P4_B4_EXCEPTION_MATRIX.md | E18 缺口、E22 假日顺延规则未定 | 审阅 |
| 4 | P4-B5 报告模板 | 完成初稿 | — | reports/phase4/P4_B5_REPORT_TEMPLATES.md | — | 审阅 |
| 4 | P4-B6 合成压力测试 | PASS（合成/临时库）；事件完整性 WEAK | 3a079d7 现有模块 | tests/test_phase4_synthetic_stress.py；reports/phase4/logs/ | P4-F1 重复提交继续成交；P4-F2 非最新订单哈希篡改检不出 | 修复 P4-F2 需用户另行指示 |
| 4 | P4-B7 准入条件/阻塞项 | 完成初稿 | P3 结论 | reports/phase4/P4_B7_ENTRY_CRITERIA_BLOCKERS.md | EC-01~EC-10 均未满足 | 等第三阶段 |
| 4 | P4-RUN 正式前瞻模拟运行 | **BLOCKED** | P3 PASS + 用户批准 + 解除 HOLD + EC 全部满足 | — | BLK-01/02/03 | 等待 |
| 5 | P5-C1 数据质量 | 完成（10 项问题） | — | reports/phase5/P5_C1_DATA_QUALITY_ISSUES.md | DQ-01/03 NOT_VERIFIED | — |
| 5 | P5-C2 证据总表 | 完成（49/49） | — | reports/phase5/P5_C2_EVIDENCE_TABLE.md | DSR≥0.95：0/49 | — |
| 5 | P5-C3 独立复现 | WEAK（近似复现；交易次数 49/49 一致，其余差 ≤ 0.01；逐字节 NOT_VERIFIED） | 快照 20261104 | reports/phase5/P5_C3_REPRODUCTION.md | 原始 CSV 未保留 | — |
| 5 | P5-C4 风险报告 | 完成（描述性，全部变体等权，无事后挑选） | P5-C3 | reports/phase5/P5_C4_RISK_REPORT.md | — | — |
| 5 | P5-C5 成本敏感性 | 完成 | P5-C3 | reports/phase5/P5_C5_COST_SENSITIVITY.md | 实际成本未实测 | H-P5-01（依赖前瞻） |
| 5 | P5-C6 证据等级 | 完成；策略统计检验 **FAIL**（0/49） | — | reports/phase5/P5_C6_EVIDENCE_GRADES.md | 无“通过” | — |
| 5 | P5-C7 预登记假设 | 已登记 7 条，未运行 | — | reports/phase5/P5_C7_PREREGISTERED_HYPOTHESES.md | 运行需单独指令 | 等用户决定 |
| 5 | 向第六阶段推荐策略 | **BLOCKED** | DSR≥0.95 + 前瞻证据 | — | BLK-04/05 | 等待 |
| 6 | P6-D1 RUNBOOK | 完成初稿 | — | reports/phase6/P6_D1_LIVE_READINESS_RUNBOOK.md | 成本/汇率/税多项 NOT_VERIFIED | 审阅 |
| 6 | P6-D2 风险矩阵 | 完成初稿（实盘数值待批准） | — | reports/phase6/P6_D2_RISK_CONTROL_MATRIX.md | 实时行情源未定 | 用户批准数值 |
| 6 | P6-D3 账户权限清单 | 完成初稿 | — | reports/phase6/P6_D3_ACCOUNT_PERMISSION_CHECKLIST.md | Agentic Wallet 仅 demo/只读 | — |
| 6 | P6-D4 应急停止手册 | 完成初稿 | — | reports/phase6/P6_D4_EMERGENCY_STOP_RECOVERY.md | 交易所侧演练只能由用户做 | — |
| 6 | P6-D5 技术阻断 | PASS（隔离环境，55 项）；进程内控制可被绕过 | 3a079d7 | src/live/real_trade_guard.py；tests/test_phase6_real_trade_guard.py | BLK-09 | 阻断事件落盘（V11）需另行指示 |
| 6 | P6-D6 审计/变更控制 | 完成初稿 | — | reports/phase6/P6_D6_AUDIT_CHANGE_CONTROL.md | — | — |
| 6 | P6-D7 上线前验收清单 | 完成；16 项中仅 V10 满足（隔离） | — | reports/phase6/P6_D7_PRELAUNCH_ACCEPTANCE.md | 四条件全部未满足 | — |
| 6 | 实盘上线 | **BLOCKED** | 四条件全部满足 + 用户逐项批准 | reports/phase6/live_gate_conditions.json | BLK-04/05/11 | 等待 |
