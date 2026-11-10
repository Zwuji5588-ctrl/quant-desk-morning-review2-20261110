# 上传报告 — `archive/phase5-phase6-deliverables-20261110`

仓库：Zwuji5588-ctrl/quant-desk-morning-review2-20261110（私有，推送前后 gh api 均为 private=true）
性质：**仅归档**。不是修复、验收或上线授权；未解除 HOLD；未合并；未启动正式 Builder/前瞻模拟；无真实交易；$0。

## 提交
- 第 1 个提交（内容）：`6dbd931036438a38d9aac35b7506949c9b8a60b7`（orphan，无父提交，无来源历史）。
- 第 2 个提交（本报告所在）：加入 `upload_reports/`，并更正 MANIFEST.md 中的生成时间时区标注（第 1 版误把 UTC 时间标为 Asia/Shanghai；改为 Asia/Shanghai 实际时间），相应重算 FILE_LIST.txt 与 ARCHIVE_SHA256SUMS。普通追加提交，未强推。第 2 个提交的 SHA 无法写入自身，见本地总报告 /workspace/phase3_6/github_upload/GITHUB_PHASE3_6_UPLOAD_REPORT.md 及 ChatGPT 回报。

## 来源映射
| 来源分支 | 来源 tip（完整 SHA） |
|---|---|
| `sprint/phase5-strategy-review` | `2d4c19d5dd8895a3173df8a23b713db695516e1f` |
| `sprint/phase6-live-readiness` | `14b86f61a379ce206af84d82b2e2f6b445cbd230` |

远程 HEAD ≠ 来源 tip：来源历史出于安全未推送（早期提交含 real_holdings/snapshot.json 与嵌套归档）。核验方法见 MANIFEST.md 第 3 节（bundle list-heads + format-patch + git archive 导出）。

## 内容与数量
- 第 1 个提交文件数：167（含 ARCHIVE_SHA256SUMS）。
- 交付包解压：phase3_6_pack_20261110/（phase5 + phase6 + 共享部分）；phase5/、phase6/ 分开的来源导出
- 原 ZIP sha256：def42389ac8c… phase3_6_pack_20261110.zip（完整值见 verification/original_zip_sha256.txt）
- 解压后逐文件核验：76 OK，0 FAIL；22 条在 phase4 分支（按阶段拆分）（verification/post_extraction_verify.txt）
- 来源导出比对：phase5 24 个、phase6 13 个改动文件导出与包内副本逐一相同（verification/source_export_vs_pack_copy.txt）
- 总计划：`plans/phase3-phase6/PHASE3_6_MASTER_PLAN.md`（三个分支都有）

## 推送后 fresh clone 核验（round1，第 1 个提交）
- HEAD = ls-remote = `6dbd931036438a38d9aac35b7506949c9b8a60b7`；分支提交数 1；工作树干净。
- ARCHIVE_SHA256SUMS：166/166 OK，0 FAILED；已跟踪文件与清单一致（diff 0 行）。
- 来源 tip 出现在 MANIFEST 与 bundle list-heads 中。
- 推送后 gitleaks：no leaks found；路径扫描 0 个真实敏感文件（b2/b3 仅命中扫描报告文件名 secret_scan.txt）。
- 记录：`upload_reports/post_verify_round1/`

## 排除与说明
见 EXCLUSIONS.md：来源 git 历史、原 ZIP 本体、real_holdings、desk.sqlite/WAL/SHM、任何凭证均未上传；无“不确定而排除”的文件。

## 未解决事项
- bundle 为 thin pack（依赖基点 3a079d7 的对象），离开基点无法独立 `git bundle unbundle`；对象清单以来源仓库 `rev-list --objects 3a079d7..tip` 为准并已扫描。
