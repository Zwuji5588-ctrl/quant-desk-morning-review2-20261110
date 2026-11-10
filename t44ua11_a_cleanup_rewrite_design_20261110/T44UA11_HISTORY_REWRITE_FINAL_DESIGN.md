# T44UA11 历史重写最终方案（执行前设计；本轮未重写共享仓库）

本轮依据：
- t44ua9 试运行；
- t44ua10 映射；
- 本轮 A/B 隔离对照（见 T44UA11_PRESERVE_COMMIT_HASHES_COMPARISON.md）；
- reflog 审计（见 T44UA11_REFLOG_ONLY_COMMIT_AUDIT.md）。

本轮共享仓库 /workspace/quant-desk/.git 没有执行 filter-repo，没有 force，也没有推送。

## 1. 对象分类
分类说明：
- **重写**：内容需要清洗，或只因祖先改变而需要换 SHA。
- **已清洁**：树中没有敏感内容。
- **独立清洁归档**：作为不与旧历史相连的干净快照保留。
- **不入新历史**：不能出现在新历史中。
- **审计证据归档**：离线保存，访问受控，不可从共享仓库或 GitHub 到达。

| # | 对象 | 数量 | 分类 | 依据 / 处理 |
|---|---|---|---|---|
| 1 | 已映射提交（t44ua10 映射的 202 个） | 202 | **重写** | 200 个树中含 7 个敏感路径，或含已追踪的 bundle/tarball。60ff339 的树中仍含 6 个已追踪的包，会被 --invert-paths 改树。dfc3ebe 的树已清洁（新旧树 SHA 相同），只因祖先改变而换 SHA。全部用 B 组参数重写，作者/时间保持不变。 |
| 2 | reflog-only：0e4b693、42994b4 | 2 | **不入新历史** + **审计证据（只存元数据）** | 含敏感内容（继承的 7 个路径）。树与 3f9b466 / 31325b8 完全相同，没有独有内容。重写后执行 `reflog expire --expire-unreachable=now --all` 与 `gc --prune=now`，使它们从共享仓库消失。 |
| 3 | 315f229（t44ua9 分支 tip） | 1 | **重写（内容已清洁）** | 树没有敏感内容；重写前后树 SHA 不变，只换 SHA（B 组 a5aa7cc9…）。原始 315f229 已作为独立清洁归档存在：远端 archive/t44ua9-scrub-scripts-20261110 @ 1c44fa3。 |
| 4 | 3d4b4de（t44ua10 报告提交）与本轮 t44ua11 报告提交 | 2 | **重写（内容已清洁）**，加上**独立清洁归档** | 树清洁，只换 SHA（3d4b4de→B 组 57db8d9c…）。报告已分别在远端孤立分支 archive/t44ua10-…（17d8e93）与 archive/t44ua11-…（本轮）中保留。本轮报告提交是在 A/B 镜像建立之后才创建的，正式重写时一并映射。 |
| 5 | 31 个旧 ref（t44ua9 口径），另加本轮已存在的 sprint/t44ua10、sprint/t44ua11 | 31（+2） | **重写** | ref-map 33/33 改变。不新增 tag 或 replace ref。旧 ref 不保留在新仓库；旧 tip 只记录在 ref 对照表中（tables/T44UA11_REF_MAP_AB.tsv）。 |
| 6 | 32 个工作树（本轮已删除 20 个 A 类，剩 12 个，另加 ua11） | 32 | 正式重写前逐个处理 | 剩余工作树的 HEAD 指向旧 SHA。重写后需要按 commit-map 重新检出。7 个 C 类工作树（e2e_copy 35、wpB_copy 38、wpo 3、wpf/wpj/wpk/wpn 各 1）的未提交内容必须先导出为补丁并扫描，再进入**审计证据归档**，不得直接进入新历史。正式工作树只在获得正式批准后才切换。review3 与 morning1110 因被引用，需要先修改引用它们的脚本。 |
| 7 | 15 个敏感压缩包（t44ua9 口径，含 B 类 6 个已追踪 bundle/tarball 与用户附件中同 sha 的副本） | 15 | **不入新历史** + **审计证据归档** | 6 个已追踪的包由 --invert-paths 从历史中删除（A/B 两组历史中包路径都是 0）。本地副本与附件副本保留在原位（附件目录本轮未修改），属于离线证据。4 个无法完整扫描的 tarball 视为敏感，同样处理。 |
| 8a | 11 个敏感恢复类 git 目录（/tmp/wpn_restore_*×2、final_archive_verification/restore×4、final_restore_*/from_bundle、remediation_design/work/src_repo、restore_probe_*×2、wpp_checkpoint_seal/restore_*/repo） | 11 | **不入新历史** + **审计证据归档** | 全部历史都含敏感内容，它们只携带共享仓库已有的对象（0 个未映射提交）。是否删除需要另行授权。 |
| 8b | 干净的孤立仓库与上传仓库（各轮 upload/tree、github_migration/clean_upload_candidate 98 个提交、phase3_6 上传仓库等 22 个） | 22 | **已清洁** + **独立清洁归档** | 与 202 映射无关，不需要重写。 |
| 8c | 远端私有仓库中的各轮孤立 archive 分支 | — | **已清洁** + **独立清洁归档** | 每轮上传前后都已扫描。不随共享仓库一起重写，只引用旧 SHA 文本，用对照表解释。 |
| 8d | 隔离副本：t44ua9 镜像、本轮 A/B 镜像、iso_reflog.git | 4 | A/B 与 t44ua9 镜像已清洁，但其 filter-repo 目录含旧 SHA 映射；iso_reflog 含敏感内容 | 只在本地保存，不上传。iso_reflog 归入**审计证据**。A 组镜像不得用于正式发布。 |

## 2. 正式执行步骤（需要另行批准；本轮不执行）
1. **冻结**：确认正式 HEAD 为 7c3e4b7 且状态为 HOLD；运行元数据检查（formal_check.sh before）。
2. **证据备份**：`git bundle create --all` 生成完整旧历史的离线证据包，写入访问受控的位置。不上传 GitHub，也不放进新仓库。
3. **C 类保护**：把 7 个 C 类工作树的未提交内容导出为补丁，并执行扫描和 sha256。
4. **在全新镜像上执行重写**：使用 `git filter-repo --force --invert-paths --preserve-commit-hashes`，8 个路径加上 blob 回调与本次 B 组完全相同。保存 commit-map、ref-map 和 first-changed-commits。
5. **验证**：
   - history_scan 结果为敏感 0；
   - 包路径为 0；
   - 树与 B 组预览逐个一致（输入相同时）；
   - 身份与时间 204/204 一致；
   - 正式登记、账本、冻结文件的内容哈希不变。
6. **生成对照表**：生成旧→新 SHA 对照包（见固定 SHA 迁移方案），上传到独立的审计孤立分支。
7. **切换共享仓库**：用新镜像替换共享 .git，旧 .git 进入证据备份；执行 reflog expire 与 gc --prune=now；然后重新检出剩余工作树。正式工作树需要单独批准。
8. **远端**：新历史只推送到新建的私有仓库或新分支命名空间，不对现有正式分支 force push。旧远端孤立归档保持不变。
9. **事后验证**：重新 clone，执行扫描和逐文件 sha256；运行 formal_check after。

## 3. 本轮确认的残余风险
- B 组的新 SHA 只在输入完全一致时可复现。本轮之后新增的提交（例如 t44ua11 报告提交）会改变后代的 SHA，所以正式执行时必须重新生成对照表。
- 本地还保留旧对象的位置：iso_reflog、证据 bundle、附件、恢复目录、C 类工作树中的跟踪文件。在获得授权并处理之前，敏感数据仍存在于本机。
