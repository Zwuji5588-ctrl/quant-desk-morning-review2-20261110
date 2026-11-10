# 03 跟踪文档清理与独立历史重写计划（未推送、未替换正式仓库）

## A. 隔离分支上的跟踪文档清理（sprint/t44ua9-scrub-scripts-20261110）
- 60ff339 docs scrub：
  - RULES.md：真实持仓段落正文（7 行）改为说明文字（无替代数据）。
  - README.md：一条要点改写；docs/ARCHITECTURE.md：dust 句改写。
  - real_holdings/snapshot.json：删除；新增 real_holdings/README.md 空状态说明（无字段数值）。
  - reports/PHASE1_STATUS.json：5 个条目置空，新增 `real_holdings_tracking_only_note`，其他字段不重排。
  - wpE2E 证据副本 db.py：seed_real_holdings 改为失败关闭的 raise。
  - design/def_w1_ca1_ca3_20261110/14_…md：CNY 合计改为“合计金额已遮盖（t44ua9）”；同目录 SHA256SUMS 中该文件 sha
    17beacff…→bbacfadd…（`logs/doc14_sha_change.txt`）。
- dfc3ebe：删除 6 个经深度扫描含敏感内容的被追踪压缩包，两个目录各加 REMOVED_IN_t44ua9.md 记录原 sha256（原 SHA256SUMS 保留）：
  handoff_docs_20261106T010305.tar.gz (9170640a…)、quant-desk_final_20261106T010305.git.bundle (5ec4fa6e…)、
  quant-desk_final_20261106T010305.tar.gz (be1305e0…)、quant-desk_wpA_20261105T165242.git.bundle (ff1ca6e9…)、
  quant-desk_wpA_20261105T165242.tar.gz (b617cbf1…)、phase3_wpn/…/quant-desk_sprint_wpm_wpn_20261106.git.bundle (1ddcf7bb…)。没有测试引用这些文件。
- 分支 tip 扫描：0 命中；但分支**历史**仍继承 172 个敏感提交（见 02）——只有历史重写才能去除。

## B. 独立镜像中的 git-filter-repo 试运行
- 镜像：`git clone --mirror --no-local /workspace/quant-desk/.git /workspace/t44ua9/history_mirror/quant-desk-mirror.git`
  （只读取共享仓库的 git 对象；未触碰正式工作树、正式 DB；镜像 origin 已被 filter-repo 移除；**没有推送**）。
- 脚本（只在本地，sha 见 `logs/local_tools_sha256.txt`）：filter_repo_plan.py = git_filter_repo 库 +
  - `--invert-paths` 删除：real_holdings/snapshot.json、上述 6 个压缩包路径、design/def_w1_ca13_wrapup_20261110/tools/redact_holdings.py；
  - blob 回调：仅对检测器命中的 blob 改写；命中行中等于参考值的数字 → `None`（Python）/ `null`（JSON）/ `[REDACTED]`（其他）；8 位小数片段 → `[REDACTED]`；参考值在运行时从 6b60384 推导，脚本内无数值。不生成任何替代数据。
- 结果（`logs/filter_repo_stats.json`、`logs/filter_repo_ref_changes.txt`）：
  - blob 回调看到 2024 个 blob，改写 22 个，改写后仍命中 0 个。
  - commit-map：202 个提交 **全部换 SHA**（首个改变的提交 55d2885 "Phase1 baseline + priority RULES" → b8ff337，即根提交）。
  - ref-map：31/31 个 ref 全部改变（例：master 7c3e4b7→40fdba3；t44ua9 dfc3ebe→9bc3f90；wpV 9a4cb1d→71cd134）。
  - 重写后镜像历史扫描：202 个提交 / 2014 个 blob，**0 个敏感**（`logs/history_scan_mirror_after_rewrite.json`）；历史中不再有任何 .bundle/.tar/.gz/.zip 路径。
  - master 新 tip 与旧 tip 的树差异只在：README.md、RULES.md、docs/ARCHITECTURE.md、reports/PHASE1_STATUS.json、src/common/db.py、wpE2E 副本 db.py（改写），以及 snapshot.json 和 5 个 handoff 压缩包（删除）。改写后的 db.py 两份可以被 ast 解析，PHASE1_STATUS.json 是合法 JSON。
  - t44ua9 tip 改写前后树**完全一致**（内容已干净）。
  - filter-repo 提示：提交信息中有子串 `20261104`、`20261105` 与被删提交缩写相似，按原样保留（是日期，不是 SHA）。

## C. 替换正式仓库前必须审核的影响（未执行）
1. 所有 202 个提交 SHA 改变，包括正式 HEAD 7c3e4b7 与本轮约束中列出的所有本地 tip（aa5a98c、61b014b、5c8b7eb、544b8bf、50950c4、a4887d2、6b60384、8ff85d2）。
2. 固定历史 SHA 的测试会失效：至少 tests/test_morning1110_data_gates.py、test_morning1110_review2.py（h01/g01 的 `git show 9a4cb1d:`）、
   test_morning1110_review3.py、test_h3_contract_A/B、test_h01_g01_v2_candidate.py、gbv2_support.py、_legacy_closed_bars_9a4cb1d.py 及 fixtures 中的 SHA。
   重写后需要一份旧→新 SHA 对照（commit-map）并经批准做版本化迁移；不得静默替换。
3. 正式 gate/ER 登记、HOLD 链、32 个账本、各轮文档与远端归档中记录的提交 SHA 会与新历史不一致——需要对照表，登记本身不应被改写。
4. 2 个只在 reflog/游离 HEAD 中的提交不在镜像中；约 30 个工作树与共享 .git 绑定，替换需逐个处理。
5. 本地其他副本（01 中的 11 个敏感 git 目录、15 个敏感压缩包、用户附件）不会因重写而消失。
6. 远端 quant-desk 仓库可达历史已干净；GitHub 缓存/旧 SHA 清除需 GitHub Support，未做。
**状态：只是计划和试运行。等待 ChatGPT 审核；没有替换正式仓库，没有推送。**
