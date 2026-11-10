# T44UA11 最终报告：A 类工作树安全清理与 Git 历史重写最终方案准备

时间：2026-11-10 21:29–约 21:45（UTC+8）。

基线：
- 本地分支 sprint/t44ua11-a-cleanup-rewrite-design-20261110，从 3d4b4de 拉出，独立工作树 /workspace/quant-desk-ua11；
- 本分支只新增本目录。

本轮**没有**做以下事情：
- 没有重写共享仓库历史，没有 force，没有 merge 或 deploy；
- 没有打开 desk.sqlite、WAL 或 SHM，也没有建立 SQLite 连接；
- 没有运行 Builder，没有运行 pytest，没有运行正式脚本；
- 没有修改 HOLD、gate、ER、32 个账本或 20 个冻结文件；
- 没有删除任何分支；
- 没有删除 B/C 类对象；
- 没有修改用户附件目录；
- 没有输出持仓数值；
- 费用为 $0。

## 1. A 类工作树（详见 T44UA11_A_WORKTREE_CLEANUP_REPORT.md）
- **删除 20 个**（git worktree remove，不加 --force；分支全部保留）：ca、ca13、def-h3、gbv2、h3-contract、phase3、phase4、phase5、phase6、remediation-design、w1、w1r2、wpm、wpp、wpr、wps、wpt、wpu、wpv、wrap。
- 删除前每个都记录了路径、HEAD、分支、状态和逐文件 SHA256 清单（只保存在本地）。
- 被忽略的 logs 共 28 个文件，复制保存并用 sha 核对。
- 每次删除后检查：refs 不变、分支不变、其他工作树不变。
- **跳过 2 个**：
  - review3：被仓库跟踪脚本和正式复核脚本写死引用；
  - morning1110：rerun_all.sh 复现流程依赖它。
- 首轮因 0 字节日志的校验误判跳过了 5 个，已如实记录；复核后删除。

## 2. reflog-only 提交（详见 T44UA11_REFLOG_ONLY_COMMIT_AUDIT.md）
- 0e4b693 与 42994b4 **都含敏感内容**：继承了 7 个已知敏感路径，规则 J/S/W/T，不输出数值。
- 它们的树分别与 3f9b466 / 31325b8 **完全相同**（4 秒后重新提交的版本），没有独有内容。
- 分类：不进入新历史；只在审计归档中保存元数据。
- 检查只在没有 alternates 的隔离裸仓库中进行，这个仓库没有上传。

## 3. 重写分类（详见 T44UA11_HISTORY_REWRITE_FINAL_DESIGN.md）
- 202 个映射提交：全部**重写**。其中 dfc3ebe 树已清洁，只换 SHA。
- 315f229、3d4b4de 以及本轮报告提交：树清洁，**只换 SHA**，并另有独立清洁归档。
- 31 个旧 ref 加 2 个新 ref：全部重写。
- 32 个工作树：已删除 20 个；剩余的工作树在重写后重新检出；7 个 C 类工作树的未提交内容先导出为证据。
- 以下对象**不入新历史，作为审计证据离线保存**：
  - 15 个敏感压缩包；
  - 4 个无法扫描的压缩包；
  - 11 个敏感恢复目录；
  - 2 个 reflog-only 提交。
- 干净的孤立仓库和远端归档：已清洁，作为独立清洁归档。

## 4. A/B 参数对照（详见 T44UA11_PRESERVE_COMMIT_HASHES_COMPARISON.md）
| 项目 | A 默认 | B --preserve-commit-hashes |
|---|---|---|
| 8 条受影响信息 | 被改写，只替换了其中的 9 个 SHA 词元 | 与原始逐字节一致 |
| commit SHA | 204/204 改变 | 204/204 改变（参数不保留对象 SHA） |
| A 与 B 新 SHA | 28 同 / 176 不同 | — |
| 树 | 与 B 204/204 相同 | — |
| 身份与时间 | 204/204 不变 | 204/204 不变 |
| 敏感扫描 | 0 | 0 |

- ref-map：33 个 ref 全部改变；A 与 B 的新 tip 33/33 不同。
- A 组与 t44ua9 试运行的结果 202/202 一致，说明 filter-repo 结果可复现。
- A/B 两组都没有推送，也没有互相覆盖。
- 正式重写采用 B 组参数。

## 5. 旧→新 SHA 查询（详见 T44UA11_FIXED_SHA_MIGRATION_PLAN.md）
- 主方案：对照包，包括 commit 表、ref 表、EXCLUDED_REFLOG_ONLY 标记和 SHA256SUMS，放在私有仓库的孤立审计分支上。另外设计一个只读的 `sha_lookup` 工具，支持缩写查询，并用树 SHA 校验。
- git notes 和本地 replace 只作为可选的便利层。
- 旧对象只保存在离线证据 bundle 中；共享仓库执行 reflog expire 与 gc --prune=now。
- 正式 ER 的 238 处和账本的 31 处引用都不修改，在 B 组预览中全部能解析。
- gate/ER/HOLD 使用的是内容 sha256，不受重写影响。
- 测试、fixture、代码改为“内容哈希 + 对照表解析”，在重写之后另行审批执行。
- 本轮的 B 组新 SHA 只是预览；正式执行时以实际生成的 commit-map 重新生成。

## 6. 脚本修复方案（详见 T44UA11_SCRIPT_REMEDIATION_DESIGN.md）
- R1：比较父目录的 (st_dev, st_ino)。
- R2：用 dir_fd 加 O_NOFOLLOW，逐级固定父目录。
- R3：检测临时文件残留并以 fail-closed 方式拒绝运行，不自动删除。
- R4：发布顺序改为先伴随文件、后主文件，或者整个目录原子 rename。
- R5：reset_paper 在打开数据库前拒绝正式路径。
- R6：报告先于发布写入，或者以明确的退出码 4 记录“库已发布但报告失败”的状态。
- R7：在文档中说明 ensure_layout 的间接调用。
- 本轮只做设计，没有修改代码。

## 7. 正式元数据（只检查元数据）
| 检查项 | 之前（21:30） | 之后（21:39） |
|---|---|---|
| HEAD | 7c3e4b7 master | 7c3e4b7 master |
| 20 个冻结文件 | ALL OK | ALL OK |
| 32 个账本 | ALL OK | ALL OK |
| hold/gate/ER 登记 | ALL OK | ALL OK |
| desk.sqlite/WAL/SHM stat（dev/ino/nlink/size/mtime/ctime） | 与 t44ua6 基线一致 | 与 t44ua6 基线一致 |
| db/ 目录列表 | 一致 | 一致 |
| HOLD | HOLD | HOLD |
| porcelain | 97 行 | 97 行，与之前完全一致 |
