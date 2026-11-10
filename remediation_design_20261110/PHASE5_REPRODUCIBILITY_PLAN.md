# 第五阶段可复现性计划（PHASE5_REPRODUCIBILITY_PLAN）

> 本轮不改代码，不运行 7 条新假设，不推荐任何策略，DSR ≥ 0.95 门槛不变。
> 基线：第五阶段分支 2d4c19d（与归档 `archive/phase5-phase6-deliverables-20261110` 中的 bundle 头一致）。

## 1. 现状（只陈述事实）
- 第二阶段 49 个变体的原始结果和失败结论**保留不动**：0/49 达到 DSR ≥ 0.95（2d4c19d:reports/phase5/P5_PHASE_REPORT.md:24-28）。
- DQ-01：第二阶段运行时用的原始 CSV 没有保留。按登记的 combined data_hash 在 /workspace 下逐个文件比对，找不到匹配文件（P5_C1_DATA_QUALITY_ISSUES.md:75）。所以只能在快照 20261104 上近似复现：交易次数全部一致，其余指标差 ≤ 0.01；逐字节复现 NOT_VERIFIED（P5_C3_REPRODUCTION.md:6）。
- `RUN_MANIFEST.json` 已记录正式输入的路径、sha256、字节数、脚本 sha256、network_used、cost_usd，但**没有把原始字节归档**，也没有记录环境（Python 和库版本）、随机种子、参数集哈希和输出哈希。
- 7 条预登记假设 H-P5-01～07：状态都是“已登记·未运行”。本轮**不运行**。

## 2. 目标
任何一次策略评估（包括将来的 H-P5-07 复算）都要能做到：
1. 用归档的原始字节，逐字节重建输入；
2. 用 run manifest 重建环境和参数；
3. 得到逐字节相同的输出哈希，或者得到逐项列出的差异。

## 3. 原始数据归档设计（$0，本机加私有 Git，不用付费云）
- 归档目录：`data/archive/raw/<source>/<symbol>/<fetch_time_utc>_<sha256[:16]>.<ext>`。这是内容寻址的只追加存储：文件名带哈希，同名已存在时只核对、不覆盖。
- 每个归档文件旁边放一份 `.meta.json`，内容包括：source、url 或接口、请求参数、HTTP 状态、fetch_time_utc（真实墙钟，见 DEF-A3）、bytes、sha256、`clock_mode`。
- 现有 `common.atomic_io.archive_raw` 已有归档写入，需要核对它是否覆盖所有采集路径（yfinance、Nasdaq、Binance、OKX）。核对结果先标为 NOT VERIFIED，作为实施第一步。
- 体积估算：每个 US 符号日线 CSV 约 250 KB，7 个符号、每天抓取 4 次，约 7 MB/天。压缩后保存在本机。是否把它同步到私有 Git 仓库（需要 LFS 时会产生费用，因此**只同步哈希清单，不同步原始字节**）由用户决定（U-11）。
- **禁止**上传 real_holdings、数据库、快照（指令的上传约束）。原始行情是公开数据，但上传前仍按上传规则扫描。

## 4. data_hash 定义
- `file_hash` = sha256(原始字节)。
- `dataset_hash` = sha256(规范化清单)。清单按 (market, symbol, source) 排序，每行是 `market|symbol|source|file_hash|rows|first_date|last_date`。
- `frame_hash` = sha256(规范化后进入回测的 DataFrame)：列名、dtype、索引按固定顺序，CSV 用固定浮点格式 `%.10g` 序列化。它用来区分“原始字节相同、但解析结果不同”（库版本差异）的情况。
- 三层哈希都写进 run manifest。复现时逐层比对，能定位差异出在哪一层。

## 5. 可复现运行清单（run manifest v2）字段
`run_id, created_utc, git_commit, git_tree, dirty=false（必须）, script_path, script_sha256, entrypoint_args, python_version, platform, pip_freeze_sha256（并附上 freeze 文本）, key_libs{pandas, numpy, yfinance, exchange_calendars}, random_seeds, params_hash（49 个变体参数的规范化 JSON 哈希）, trial_count_N（DSR 用的全部试验数）, dsr_threshold=0.95（只读常量，记录用于审计）, inputs[{path, file_hash, archive_path}], dataset_hash, frame_hashes, outputs[{path, sha256}], network_used, cost_usd=0, temp_dir_deleted, operator_note`。

## 6. 复现流程（文档化，本轮不执行）
1. 从归档取输入，并核对 file_hash 和 dataset_hash；
2. 在隔离副本（`git archive <commit>`）中按 manifest 的 entrypoint_args 运行，用相同的种子；
3. 比对 frame_hashes 和 outputs；
4. 结论只分三档：BYTE_IDENTICAL、NUMERIC_WITHIN_TOL（列出每项差值和容差），或 NOT_REPRODUCIBLE（列出原因）；
5. 任何结论都不改变 49 个变体的历史失败结论，也不改变 DSR 门槛。

## 7. 对第二阶段历史结果的处理
- 第二阶段运行的原始字节已经不可得，**不能**补造。在历史结果上永久保留 `byte_reproducible=false (DQ-01)` 标记。
- 允许做的只有：H-P5-07（快照替换复算）以新的 run manifest v2 运行时，作为“数据修订敏感性”证据，与历史结论**并列**展示，不覆盖历史结论。是否运行由用户决定（本轮不运行）。

## 8. 测试设计（实施时）
- manifest 必填字段校验：缺字段或 dirty=true 时拒绝生成结论；
- 归档幂等：同一字节重复归档，不产生新文件；字节不同但文件名冲突时报错；
- 哈希稳定：对同一输入两次计算 dataset_hash 和 frame_hash，结果相同；
- 故障注入：篡改归档文件 1 字节 → 复现判 NOT_REPRODUCIBLE 并指出文件；删除归档 → 判 NOT_REPRODUCIBLE，不回退到读“当前正式 CSV”；
- 回归：第五阶段的 invariants 测试（保留 49 行、DSR 0.95、不推荐）全部保留。

## 9. 需要用户决定
U-11（原始字节是否离开本机，同步到私有仓库的哪一层）、U-12（H-P5-07 何时运行）。在用户决定之前，不运行任何新假设。
