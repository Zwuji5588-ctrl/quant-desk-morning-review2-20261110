# 第三至第六阶段缺陷整改总计划（REMEDIATION_MASTER_PLAN）

> **只做设计。** 本包没有修改生产代码，没有运行正式任务，没有改动正式库、账本、HOLD、pending 订单和账户，没有合并，没有解除 HOLD，没有启动前瞻模拟，没有进行真实交易，费用为 $0。DSR ≥ 0.95 不变。所有需要用户批准的接口或生产行为变更都列在 `USER_DECISIONS_REQUIRED.md` 中，本轮没有替用户决定。
>
> 设计分支：`sprint/remediation-design-20261110`，从 3b715fe 分出，仅存在于本地。GitHub 上传的是单独的孤儿分支 `archive/remediation-design-20261110`，只含文件。
> 源码依据：GitHub 归档三条分支经 bundle 重建后，与本地提交 SHA 逐一一致（`evidence/E00`）。正式代码 7c3e4b7 只以 git 对象方式读取。

## 1. 包内文件
| 文件 | 内容 |
|---|---|
| REMEDIATION_MASTER_PLAN.md | 本文件：总览、优先级、实施顺序、关口 |
| PHASE3_DEFECT_REMEDIATION.md | DEF-B1、B2、B3、H1、H2（含新发现的 H3）、A2、A3、R3-2，每项 12 个要素 |
| PHASE4_LEDGER_REMEDIATION.md | P4-F2、P4-F1 |
| PHASE5_REPRODUCIBILITY_PLAN.md | 原始数据归档、data_hash、run manifest v2 |
| PHASE6_EXTERNAL_SECURITY_PLAN.md | 三层阻断与绕过路径 |
| DEFECT_TEST_MATRIX.md | 每个缺陷的复现、正向、负向、故障注入、回归测试 |
| COMPATIBILITY_AND_MIGRATION.md | 契约变化、数据迁移、登记文件流程 |
| ROLLBACK_AND_RECOVERY.md | 回滚与恢复 |
| USER_DECISIONS_REQUIRED.md | U-01～U-17 |
| SOURCE_FILE_AND_LINE_MAP.md | 提交:路径:行 对照 |
| DESIGN_REVIEW_REPORT.md | 自审、证据、约束遵守、未解决事项 |
| SHA256SUMS | 包内所有文件的哈希 |
| repro/ | 复现测试（非生产，不在 tests/ 下）、运行器、只读取证脚本 |
| evidence/ | 未过滤日志（命令、开始、结束、时长、退出码） |

## 2. 缺陷总览与建议（各一行）

| 缺陷 | 严重度 | 复现 | 建议（设计） | 批准 |
|---|---|---|---|---|
| DEF-B1 | 中 | 是（3b715fe 和正式 7c3e4b7） | 只有链有效、sha 一致、consistency=CONSISTENT 才返回 0；`--path-only` 不能绕过；registry 异常时失败关闭；旧记录判为 NOT_VERIFIED | U-01、U-02 |
| DEF-B2 | 中 | 是；调度器行为**无证据** | 先取证（例程提示词或 dry-run）；之后定 0/10/11/1/2 退出码、幂等键和“10、11 不重试”约定；job_runs 仍只用 ok/error | U-03 |
| DEF-B3 | 低→中（生产已发生 3 次覆盖） | 是（E01） | 统一原子保存：tmp 加 link 不覆盖，flock 后追加 registry；正文相同则幂等；不同则生成新版本加 supersedes | U-04 |
| DEF-H1 | 中 | 是 | 外部锚点：用户检查点（放行权威）加私有 Git 见证（box 可改写）加晨报公布；同权限域文件不称为外部锚点 | U-06 |
| DEF-H2 | 中 | 是 | 同 H1；重生成和状态替换以锚点比对检出；不自建密钥 | U-06 |
| **DEF-H3（新）** | **高** | **是（正式 7c3e4b7 入口）** | 入口 hold_state 改用链校验，任何异常都判 HOLD；追加新的闸门登记 | U-05 |
| DEF-A2 | 低 | 是 | run_id 做格式、存在性和完成性校验；data-date 必须是 ISO 日期且与运行一致；跨日期判 INCONSISTENT；旧运行须显式 historical；只校验新写入 | U-07 |
| DEF-A3 | 中 | 是 | 模拟时钟绑定测试根（QD_TEST_ROOT、标记文件、夹具）；meta 拆为 fetch_time_utc / logical_now_utc / clock_mode；新登记 schedule_version | U-08 |
| R3-2 | 中 | 静态证据 | run 目录写 order_events / fill_events 哈希链；数据库事务为权威，outbox 派生；按 run_id 重建；四方对账 | U-16 |
| P4-F2 | 中 | 是（5 种篡改检不出） | paper_ledger_entries 连续 seq 链加生产函数 verify_full_ledger；consistency_report 必须调用它；失败时 HALT 并阻断模拟成交 | U-10 |
| P4-F1 | 中 | 是 | 重复 submit PARTIALLY_FILLED 改为纯重放；剩余量只能经 schedule_remaining、apply_fill_event 或 cancel_remaining；改写 k3_15 / s2c 需批准 | U-09 |
| P5 | — | — | 内容寻址的原始归档、三层 data_hash、manifest v2；不运行 7 条假设；49 个失败结论不动 | U-11、U-12 |
| P6 | — | 是（BP-1～BP-6） | 进程外代理、OS 防火墙（需处理 sudo）、交易所账户权限（唯一外部边界） | U-13～U-15 |

## 3. 实施顺序（获批后；每个工作包使用独立隔离分支，先提交红灯测试再提交修复，各自出报告）

| 顺序 | 工作包 | 依赖 | 原因 |
|---|---|---|---|
| 1 | WP-R1：DEF-H3 入口链校验加闸门重新登记 | U-05 | 影响最大（能直接改变 Builder 放行判断），改动最小 |
| 2 | WP-R2：DEF-B1 加 DEF-A2（只读和输入校验） | U-01、U-02、U-07 | 不改写入路径 |
| 3 | WP-R3：取证 → DEF-B2 加 DEF-B3（统一保存、幂等、退出码） | **U-03 证据**、U-04 | 依赖仓库外例程 |
| 4 | WP-R4：HOLD 锚点（发布器、校验、检查点 0） | U-06 | 依赖 WP-R1 |
| 5 | WP-R5：DEF-A3 时钟绑定与 meta 分字段 | U-08 | 涉及登记文件 |
| 6 | WP-R6：P4-F2 全链校验与 schema | U-10 | 前瞻运行前必须完成 |
| 7 | WP-R7：P4-F1 语义（两步） | U-09 | 依赖 WP-R6 的阻断 |
| 8 | WP-R8：R3-2 Builder 事件 | U-16 | 依赖 WP-R6、WP-R7 |
| 9 | WP-R9：P5 归档和 manifest；P6 第一层和第二层 | U-11～U-15 | 与前瞻运行解耦 |

**每个工作包的出口条件**：
- 红灯测试在修复前失败、修复后通过；
- 全量 pytest 无失败（xfail 只减不增）；
- 变异测试覆盖新判定；
- 正式只读复核：HOLD、32 账本、8 pending、两个账户、orders、positions 全部不变；
- gitleaks 无泄漏；
- 报告标注 PASS / WEAK / FAIL / BLOCKED；
- **不合并**。合并本身另行审批（U-17）。

## 4. 前瞻模拟准入关系
第四阶段 P4-B7 的准入条件 EC-01～EC-10 中，与本设计直接相关的有：
- EC-08 对应 P4-F2；
- EC-09 对应 P4-F1；
- R3-2（成交可验证）；
- DEF-H1/H2/H3（HOLD 可信）。
在 WP-R1、WP-R4、WP-R6、WP-R7、WP-R8 全部完成并经审阅之前，前瞻模拟保持 **BLOCKED**。

## 5. 本轮的重要新发现
**DEF-H3**：Builder 唯一入口 `run_builder_gated.hold_state()` 不校验 HOLD 哈希链。正式代码 7c3e4b7 在临时副本中已复现：在合法 HOLD 链后追加一行未链接的 RELEASED 记录，入口就判为 RELEASED。正式 hold_registry 没有被触碰。今天的实际风险受到其他条件限制：入口还要求 gate 和 ER 的代码哈希匹配，修改 registry 也需要 box 写权限。但它是 HOLD 设计中最薄弱的一环，建议排在第一个修复。
