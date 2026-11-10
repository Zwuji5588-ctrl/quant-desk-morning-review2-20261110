# PART 1 — 远端分支删除证据（仅删除授权的一个分支）

- 仓库：`Zwuji5588-ctrl/quant-desk-morning-review2-20261110`（private，forks_count 0）
- 删除对象：`refs/heads/archive/def-w1-ca1-ca3-remediation-20261110`
- 前置条件（删除前逐项核验，全部满足）：
  - ls-remote 中该分支 SHA 恰为 `3764bc253fe7f58d0d2a25d994583bddad8e1ae2`（`deletion/ls_remote_before_delete.txt`）
  - 文件清单 57 个文件（`deletion/target_branch_filelist.txt`）
  - `git grep` 确认其中 `src/common/db.py` 含硬编码持仓常量（数值未写入任何证据文件）
- 操作：普通 `git push origin --delete archive/def-w1-ca1-ca3-remediation-20261110`（无 force、无其他 ref），
  输出见 `deletion/delete_push_output.txt`：`- [deleted] archive/def-w1-ca1-ca3-remediation-20261110`
- 删除时间：2026-11-10 19:51:54（UTC+8）（push 输出文件写入时间）
- 删除前 ls-remote：13 个 ref（HEAD + 12 个分支，含目标）；删除后：12 个 ref（HEAD + 11 个归档分支）
  `diff` 结果：唯一差异即目标分支那一行。
- 其余 11 个归档分支逐字节不变：删除前后对每个分支记录 commit sha、tree sha、`ls-tree -r` 全量清单的 sha256
  （`deletion/other_branches_tree_before.txt` / `..._after.txt`），去掉目标分支一行后完全一致。
- 删除后 GitHub API `repos/.../commits/3764bc25…` **仍返回该提交**（`deletion/sha_url_check_after_delete.txt`）：
  分支删除不会立即清除对象；按 SHA 的直接 URL / API 仍可能访问到它，直到 GitHub 自行 GC，或经 GitHub Support 请求清除缓存视图。
- 删除后对其余 11 个远端分支做持仓数值扫描（tip 全部文件 + 每个历史提交）：均为 0
  （`deletion/remote_other_branches_holdings_scan_after_delete.txt`）。
- 本地在操作中用于核验的临时镜像（含该对象）已删除。
- 未触碰其他分支或其他仓库；未 force。
