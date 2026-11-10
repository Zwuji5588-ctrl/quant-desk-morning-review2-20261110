# T44UA10 最终审阅报告（剩余敏感数据分类审计 + Git 历史重写影响核验）

指令：/workspace/t45ua0/INSTRUCTION_t45ua0_20261110.txt（sha256 6c64227824aae89cd43234cce956fea735aa580493be756acf6edc5ca62b49fc）。
基线：本地分支 sprint/t44ua10-remainder-audit-20261110（自 315f229，只新增本目录报告）。
本轮**只读**：没有删除任何文件；没有运行 git-filter-repo（只复核 t44ua9 的独立镜像）；没有修改代码、测试或任何 SHA 引用；没有修改用户附件目录；没有运行 pytest；没有运行 Builder；费用 $0。

## 1. 剩余本地敏感对象（T44UA10_LOCAL_REMAINDER_INVENTORY.md）
共 96 个对象：A 22 / B 9 / C 65。
- 工作树 32 个：A 22（干净检出，可重建；删除检出不消除历史）、B 3（正式工作树、ua9、ua10）、C 7（有未提交内容：e2e_copy 35、wpB_copy 38、wpo 3、wpf/wpj/wpk/wpn 各 1）。
- 恢复/审计 git 目录 11 个：全部 C（提交全在共享仓库且在映射内，但被文档引用为恢复验证证据；restore_probe/quant-desk 有 78 项未提交内容）。
- 敏感压缩包 14 个（附件中的 1 个计入附件组）：B 6（共享仓库 30 个分支仍跟踪的 handoff/wpn bundle 与 tarball 的检出副本）、C 8。
- 无法扫描 4 个：C（嵌套 gzip 截断，不能视为 0 命中）。
- t44ua8 红灯证据日志：C。
- 用户附件 34 个：全部 C（应用管理、只读）。分卷已核对：M 系列 = morning review2 full pack（0 命中）、X 系列 = supplement_7c3e4b7 bundle（确认敏感）、Y 系列 = phase3_handoff_full tarball（无法扫描）；2 个 docx 全部 xml 成员 0 命中。

## 2. 历史重写完整性（T44UA10_GIT_HISTORY_MAPPING_AUDIT.md + T44UA10_COMMIT_MAP_FULL.tsv）
- 202 条完整旧→新映射；31/31 ref 改变；作者/时间戳不变；树变化只在敏感路径，gate/ER/测试/登记文件内容 0 变化。
- 未映射提交：0e4b693、42994b4（只在 reflog）；315f229 及本轮报告提交（镜像之后创建）。本地 11 个敏感 git 目录与全部 bundle：0 个未映射提交。不在映射中的只有孤立归档/上传仓库与 github_migration 的干净重写历史（均 0 敏感）。
- 未映射 ref：sprint/t44ua10-remainder-audit-20261110（新建）；sprint/t44ua9-scrub-scripts-20261110 已前进到 315f229（镜像中映射的是旧 tip dfc3ebe）。无 tag / remote / stash。
- **发现**：filter-repo 默认改写了 8 个提交信息中的缩写 SHA；与“不得修改 SHA 引用”冲突，正式执行时应使用 --preserve-commit-hashes。

## 3. 固定 SHA 依赖（T44UA10_FIXED_SHA_DEPENDENCY_MATRIX.md + T44UA10_FIXED_SHA_REFERENCES.tsv）
- 测试 10 个文件 38 处、fixture 3 个文件 7 处、代码 3 个文件 13 处（含恢复脚本 phase3_independent_restore.sh）。
- gate/ER/HOLD 登记：0 处提交 SHA（只用内容哈希），重写不影响其哈希。
- 正式冻结文件 reports/experiment_registry.jsonl：238 处完整 SHA（10 个提交，含 7c3e4b7）；26 个正式账本文件 31 处——不得修改，重写后会断链。
- 文档/日志：397 个文件 2993 处。

## 4. 脚本补充审计（T44UA10_SCRIPT_SECURITY_REVIEW.md）
8 项中 1、2a、2b、2e、3、5、7、8 通过；问题：
- 中：正式 db 目录若经 bind mount 暴露在其他路径，realpath 字符串比较拦不住（建议比较父目录 dev/ino）。
- 低：父目录 TOCTOU；SIGKILL 残留临时文件不被检测；主文件已链接、伴随文件未链接时被杀会留下缺少 ledger 伴随文件的库；get_conn/init_db 间接调用 ensure_layout（只建目录）；reset_paper 本身不拒绝正式库；validate 在库发布后若报告写入失败，库不回滚——t44ua9 文档“异常时无部分写入”只对建库阶段成立。
- 未修改代码。

## 5. H01/G01（T44UA10_H01_G01_PRESERVATION.md）
v1 测试文件 sha 未变（ea6a54ee… / 8f61aa80…）；9a4cb1d 基线、f4b7f32 修改（仅 run_builder_gated.py，永远 HOLD）、v2 候选（未采用）与完整 SHA 白名单均与 315f229 实际文件一致；重新登记需要方案 B 决定 + DEF-H3 正式部署批准等 6 个条件。重写会使 v1/v2 固定锚点失效。

## 6. 正式环境前后核验（formal_before.txt / formal_after.txt）
| 项目 | 开始 21:09:44 UTC+8 | 结束 21:18:06 UTC+8 |
|---|---|---|
| HEAD | 7c3e4b7（master） | 7c3e4b7（master） |
| HOLD | HOLD | HOLD |
| gate/ER/HOLD 登记 | 一致 | 一致 |
| 32 个账本 | 一致 | 一致 |
| 20 个冻结文件 | 一致 | 一致 |
| 正式库 stat（dev/ino/nlink/size/mtime/ctime）与 db/ 列表 | 与 t44ua6 基线一致 | 与 t44ua6 基线一致 |
| git status --porcelain | 97 行 | 97 行，完全相同 |
| Builder | 未运行（无进程；库 stat 未变） | 未运行 |
porcelain 中比 def_w1_r2 基线多出的 findings/findings_20261110T120135+0000.jsonl 来自每 4 小时运行的 Scout 例行任务。正式 desk.sqlite / WAL / SHM 只做 stat，从未打开、读取或连接。

## 7. 本轮不代表
未删除任何对象、未重写历史、未推送正式仓库、未解除 HOLD、未采用 gate-baseline v2、未实施 CA-2、未授权 Builder 或真实交易。等待 ChatGPT 独立审阅。
