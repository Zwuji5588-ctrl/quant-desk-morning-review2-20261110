# 整改设计自审报告（DESIGN_REVIEW_REPORT）

**结论**：设计包已完成，可交 ChatGPT 逐项审阅，并等待用户决定。本轮没有实施任何修复。

## 1. 范围与约束遵守

| 约束 | 遵守情况 | 证据 |
|---|---|---|
| 不写生产代码 | `git diff --stat 3b715fe HEAD -- src scripts tests config` 为空，只新增 `design/remediation_20261110/` | 本节第 5 项；T01 |
| 不运行正式任务、不运行正式 Builder、不启动前瞻 | 只在 `git archive` 临时副本中运行复现测试，临时目录均已删除 | R01～R04（每份日志都有 `removed /tmp/...`） |
| 不修改正式库、账本、HOLD、pending、账户 | 正式库只以 `mode=ro&immutable=1` 打开；E01 与 E04 前后对比 db 目录无变化；desk.sqlite 的 sha256 仍为 ce27d1df…（与第三阶段最终复核相同） | E01、E04 |
| HOLD 保持 | hold_registry sha256 4a2a2ddb…，1 条记录，RELEASED 0 | E04 |
| 32 账本、8 pending、两个 $10k 账户、orders 0、positions 0、Builder 最新仍为 id 36 | 全部一致 | E04 |
| 不合并、不推送本地 sprint 历史 | 本地分支只提交；GitHub 上传的是孤儿分支，只含文件 | 上传报告（包外，见交付说明） |
| $0、不用付费服务、不建密钥 | 只做了只读的 GitHub GET 查询（E03） | E03 |
| 不删除、弱化或跳过测试 | tests/ 与 3b715fe 相同（`git diff --quiet` exit 0）；全量 395 passed / 3 xfailed，与基线 3b715fe 相同 | T01、T02 |
| DSR 0.95 不变 | 没有触及相关代码和配置 | — |
| 不替用户做需批准的决定 | 全部列入 U-01～U-17 | USER_DECISIONS_REQUIRED.md |

## 2. 源码依据
- 全新 clone 了 GitHub 私有仓库（`git ls-remote` 四条分支，见 E00），并用 3a079d7 作为前置提交导入归档 bundle。重建出的提交 SHA 与本地 3b715fe、6ca4125、2d4c19d、14b86f6 完全相同；归档逐文件导出与提交对象逐一比较 sha256：77+10+24+13 = 124 个文件全部一致。
- 正式代码 7c3e4b7 只用 `git show` / `git archive` 读取对象。正式工作区有 20 个已跟踪文件处于修改状态（例程运行产生，E00 末行），不是本轮造成的，本轮也没有读取或改动它们。

## 3. 复现与测试结果（时间为北京时间 UTC+8）

| 日志 | 开始（北京） | 内容 | 结果 | 退出码 |
|---|---|---|---|---|
| E00_archive_source_crosscheck | 13:09:42 | 归档 bundle、导出文件与本地交叉核对 | 124/124 一致；4 个 worktree 都 MATCH | 0 |
| R01_phase3_repro_on_3b715fe | 13:13:53 | 第三阶段复现（初版文件） | 20 passed | 0 |
| R01_phase3_repro_on_3b715fe_final | 13:14:12 | 第三阶段复现（最终版文件） | 20 passed | 0 |
| R02_hold_entry_repro_on_formal_7c3e4b7 | 13:14:15 | 正式代码副本上的 B1 与 H 系列 | 11 passed, 9 deselected | 0 |
| R03_phase4_repro_on_6ca4125 | 13:14:16 | 第四阶段复现（合成临时库） | 9 passed | 0 |
| E01_scheduler_behavior_readonly | 13:14:38 | 调度器只读证据 | 见 PHASE3 B2 | 0 |
| R04_phase6_bypass_on_14b86f6 | 13:15:25 | 第六阶段绕过路径（无网络） | 5 passed | 0 |
| E02_os_privilege_boundary | 13:15 前后（静态采集） | sudo -n -l、id、.pth | NOPASSWD: ALL | — |
| E03_github_protection_availability | 13:17:17 | GitHub 只读 GET | 私有 Free 仓库规则集和分支保护返回 403；令牌有 admin 权限 | — |
| T01_attempt1_INVALID_no_git_metadata_full_suite | 13:25:20 | **作废**：tar 副本没有 git 元数据，h01、g01、p1f13 失败 | 3 failed / 392 passed | 1 |
| T01_full_suite_on_design_tip_128d5db | 13:26:44 | 设计提交全量测试（git archive，GIT_DIR 只读） | 395 passed, 3 xfailed | 0 |
| T02_baseline_full_suite_on_3b715fe | 13:27:20 | 对照：基线全量测试 | 395 passed, 3 xfailed | 0 |
| E04_formal_readonly_recheck | 13:28:17 | 正式只读复核（immutable） | 全部一致 | 0 |

复现测试断言的是**缺陷的当前行为**，PASS 即表示缺陷存在。它们放在 `design/…/repro/`，不在 `tests/` 下，不进入正式测试套件。

## 4. 主要设计结论（每项一行）
- **DEF-B1**：只有链有效、sha 一致且 CONSISTENT 才返回 0；`--path-only` 不能绕过；registry 异常时失败关闭；旧记录判为 NOT_VERIFIED；退出码建议保持二值（U-01）。
- **DEF-B2**：调度器行为**没有证据**（job_runs 从未出现 error，例程提示词在仓库外且读不到），按指令不提出修改正式脚本的执行方案；先取证，再定 0/10/11/1/2、幂等键和不重试约定；job_runs 仍只用 ok/error。
- **DEF-B3**：生产上已发生（11-03 三次运行写同一个文件）。建议统一原子保存（link 不覆盖、flock、registry），正文相同则幂等，不同则加新版本和 supersedes。
- **DEF-H1/H2**：同一权限域的文件不是外部锚点（box 有 NOPASSWD sudo）。Free 私有仓库无法开启分支保护，Git 远端只能作“box 可改写的见证”。建议以用户离线检查点作为放行权威，加私有远端见证和晨报公布链尾哈希。
- **DEF-H3（新，高）**：Builder 入口不校验 HOLD 链（正式 7c3e4b7 已复现）。建议列为第一个修复。
- **DEF-A2**：只校验新写入；run_id 做格式、存在、完成、来源校验；data-date 用 ISO 格式并与运行比对；旧运行须显式 historical。
- **DEF-A3**：模拟时钟绑定测试根、标记文件和夹具；meta 分三个字段；新登记 schedule_version。
- **R3-2**：run 目录写订单和成交事件的哈希链；数据库为权威，outbox 派生；按 run_id 重建；四方对账；不改变 UNKNOWN 语义。
- **P4-F2**：新增 paper_ledger_entries（连续 seq）和生产函数 verify_full_ledger；consistency_report 必须调用；失败时 HALT 并阻断模拟成交；旧数据中的中间哈希诚实标为“无法补证”。
- **P4-F1**：重复 submit 改为纯重放；剩余量只能经由显式事件；既有契约测试 k3_15、s2c 的改写需批准。
- **P5**：内容寻址的原始归档、三层 data_hash、manifest v2；不运行假设；49 个变体的结论不动。
- **P6**：进程内守卫只是第零层。进程外和 OS 级仍在 box 的权限域内；交易所账户权限是唯一真正的外部边界。

## 5. 变更清单（本地设计分支）
- 分支 `sprint/remediation-design-20261110`，基于 3b715fe：
  - 提交 128d5db：设计文档、复现、证据；
  - 之后一次提交：本报告、证据补充、SHA256SUMS。
- 只新增 `design/remediation_20261110/**`。每个文件的 sha256 见同目录的 `SHA256SUMS`。

## 6. 未解决事项与局限
1. **调度器行为证据缺失**（DEF-B2）：例程提示词和重试策略不可读。这是本设计最大的未知量。
2. **末尾截断加 tip 回退**（P4-F2）以及 **HOLD 截断**（H1）：没有外部锚点就无法从机内检测。锚点方案在 $0 约束下只能做到“检测加用户确认”，做不到“阻止”。
3. DEF-A3：正式 data/meta 历史中是否出现过 sim_now_utc 非空的写入，本轮没有检查（NOT VERIFIED）。
4. P5：`archive_raw` 是否覆盖所有采集路径，NOT VERIFIED。
5. P4-F1 的语义变更与既有契约测试 test_k3_15 直接冲突，必须由用户裁决。
6. DEF-H3 的实际可利用性受其他闸门（代码哈希、ER 哈希、写权限）限制，但这些都在同一权限域内。
7. 设计尚未经过独立审阅（等待 ChatGPT）。

## 7. 判定
| 项 | 判定 |
|---|---|
| 设计包完整性（12 个文件，每个缺陷 12 个要素） | PASS（本包范围） |
| 复现证据 | PASS（11 个缺陷项中 10 项有动态复现，R3-2 为静态证据） |
| DEF-B2 调度器证据 | **BLOCKED**（需要 U-03） |
| 约束遵守 | PASS |
| 任何缺陷“已修复” | **否**，本轮不修复 |
