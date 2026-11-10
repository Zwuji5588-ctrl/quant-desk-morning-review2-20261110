# MANIFEST — archive/phase5-phase6-deliverables-20261110

仓库：git@github.com:Zwuji5588-ctrl/quant-desk-morning-review2-20261110 (private)
生成时间：2026-11-10 12:54（Asia/Shanghai，UTC+8）
性质：**仅归档**。不是修复、验收或上线授权；HOLD 未解除；未合并任何分支；未启动正式 Builder / 前瞻模拟；无真实交易。

## 1. 归档提交 → 来源分支 → 来源 tip（完整 SHA）

| 归档分支 | 来源分支（本地 /workspace/quant-desk） | 来源 tip 完整 SHA | 本分支内的导出目录 |
|---|---|---|---|
| `archive/phase5-phase6-deliverables-20261110` | `sprint/phase5-strategy-review` | `2d4c19d5dd8895a3173df8a23b713db695516e1f` | `phase5/source_branch_export/` |
| `archive/phase5-phase6-deliverables-20261110` | `sprint/phase6-live-readiness` | `14b86f61a379ce206af84d82b2e2f6b445cbd230` | `phase6/source_branch_export/` |

基点（base）：`3a079d763d615437fdaaafcdf9956a1feaa3f8ef`（3a079d7）。

## 2. 为什么远程 HEAD 与来源 tip 不同

本分支是 **orphan 分支，只含文件，不含 sprint 分支的 git 历史**。来源分支的本地历史未改写，其更早的提交里仍有 `real_holdings/snapshot.json` 和嵌套归档，因此出于安全没有推送任何来源提交；远程 HEAD 是一个新的归档提交，其 SHA 必然不同于来源 tip。

## 3. 如何核验来源 tip

1. 增量 bundle（3a079d7..tip，前置条件为基点 3a079d7）：
   - `phase3_6_pack_20261110/02_git/phase5_incremental_3a079d7..2d4c19d.bundle`
   - `phase3_6_pack_20261110/02_git/phase6_incremental_3a079d7..14b86f6.bundle`
   - `phase5/source_branch_export/incremental_3a079d7..2d4c19d.bundle`
   - `phase6/source_branch_export/incremental_3a079d7..14b86f6.bundle`
   `git bundle list-heads <bundle>` 输出即来源 tip；本分支已附输出：`*/bundle_verify.txt`、`verification/bundle_object_scans/*.txt`。
2. 补丁：`*/patches/*.patch`（git format-patch 3a079d7..tip），在 3a079d7 上依次 `git am` 后的 HEAD 树应与 tip 树一致；提交链见 `*/commit_chain.txt`、`*/commit_log_full.txt`。
3. 改动文件原文：`*/files/`（`git archive <tip>` 导出 A/M 文件），与包内副本的逐文件比对见 `verification/source_export_vs_pack_copy.txt`。

## 4. 内容

- `phase3_6_pack_20261110/`：交付包 ZIP 完整解压（原目录结构）中属于本分支的子集 + 共享部分（00_plan、01_formal_readonly_recheck、03_security_scan、README.md、原 SHA256SUMS、02_git/bundle_verify.txt）。
- 来源导出目录（见第 1 节）：files/、patches/、commit_chain.txt、commit_log_full.txt、diffstat_vs_base.txt、name_status_vs_base.txt、changed_files.txt、增量 bundle、bundle_verify.txt、SOURCE.txt。
- `plans/phase3-phase6/`：总计划 PHASE3_6_MASTER_PLAN.md、TASK_BOARD、EVIDENCE_INDEX、两份任务书原文（三个归档分支上都有同一份）。
- `verification/`：原 ZIP sha256、解压后逐文件核验、导出与包内副本比对、bundle 对象扫描、上传前敏感扫描。
- `ARCHIVE_SHA256SUMS`：本提交全部文件（除自身）的 sha256；`FILE_LIST.txt`：文件清单；`EXCLUSIONS.md`：未上传内容及原因。
- `upload_reports/`（后续第二个提交加入）：分支上传报告、总报告、推送后 fresh clone 核验与扫描记录。

## 5. 校验数据

- 原 ZIP：`phase3_6_pack_20261110.zip` sha256 `def42389ac8cccf46c70c27ba1668e4873afda3bb82e4313040f41dc1edaa9ea`
- 解压后逐文件核验：条目 98，OK 76，FAIL 0，本分支缺省 22（全部在 archive/phase4-forward-sim-prep-20261110）
