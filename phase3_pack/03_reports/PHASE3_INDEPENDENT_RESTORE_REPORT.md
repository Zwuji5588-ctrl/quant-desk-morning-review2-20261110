# 第三阶段 WP3-4：独立恢复测试报告

**结论：PASS**（恢复后的提交和 tree 完全一致，在恢复出来的代码树里跑全量测试：373 passed）。日志：`evidence/wp34_independent_restore_review3_pack.txt`；脚本：`scripts/phase3_independent_restore.sh`。

| 步骤 | 做法 | 结果 |
|---|---|---|
| 1. 第三轮交付包 | 核对 `morning_20261110_review3_pack.zip` 的 sha256；解压后跑 `sha256sum -c SHA256SUMS` | sha256 = b6592225…6b84 **MATCH**；54 个文件全部 OK |
| 2. 基底（c194df0） | 用第二轮产物 `morning_20261110_review2_full_pack/content/01_git/sprint_morning-20261110-data-gates_full.bundle`（先按该包的 SHA256SUMS 核对，sha256 04165c5b…2dbd）`git clone --no-checkout` 到临时目录 | 基底含有 c194df0：是 |
| 3. 增量 bundle | `git bundle verify` 交付包里的 `review3_incremental_c194df0..tip.bundle`，再 fetch | bundle okay；恢复出的 tip = 3a079d763d615437fdaaafcdf9956a1feaa3f8ef **MATCH**；tree = 9e994d0a37ae8c640299953dd2f59ccc84d44c92，与原仓库 **MATCH**；提交链 5 个，作者 quant-desk |
| 4. 只检出干净的源码 | sparse-checkout 排除 `real_holdings/` 后检出 | HEAD = 3a079d7；工作树里没有 real_holdings |
| 5. 完整性 | `git fsck --no-dangling` | 退出码 0 |
| 6. 全量测试 | 在恢复出来的代码树里 `pytest tests` | **373 passed**，退出码 0（与原分支的独立复跑 373 一致） |
| 7. 清理 | 删除临时目录 | 已删除 |

说明与限制：
- 第二轮唯一能提供 c194df0 完整历史的产物，是那份**未清理**的完整 bundle（历史里含 real_holdings/snapshot.json 这个 blob）。这次只在本机临时目录里**读取**它：工作树用 sparse-checkout 排除了 real_holdings/，测试结束后整个临时目录已删除；没有上传，也没有放进第三阶段的包。“只用干净源码”在这里是指**检出的工作树**里不含敏感文件；临时 .git 对象库里仍有那个 blob（和正式仓库 /workspace/quant-desk/.git 本来就有的一样）。如果要求连对象库都不含，就需要一个历史已清理、哈希会变的基底，那就无法再验证 c194df0 / 3a079d7 原来的哈希，这一点需要用户决定。
- 测试用的解释器是正式仓库的 `.venv`（只读使用，没有安装任何东西）。
- 第三阶段自己的包里也带了验收分支的增量 bundle（3a079d7..tip），打包后用同样的方法核对过（见总报告 §6）。
