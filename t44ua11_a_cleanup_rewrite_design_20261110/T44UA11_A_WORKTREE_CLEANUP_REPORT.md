# T44UA11 A 类工作树清理报告

范围：只处理 t44ua10 清单中的 22 个 A 类工作树。B/C 类对象、用户附件目录、分支和共享仓库历史都没有动。时间均为 UTC+8（2026-11-10）。

## 1. 结果
- **已删除 20 个**：全部用 `git worktree remove <path>` 删除，没有用 --force，也没有直接递归删除 .git 元数据。每次 rc=0。
- **跳过 2 个**：quant-desk-review3、quant-desk-morning1110（原因见第 3 节）。
- **分支 0 删除**：20 个分支 tip 删除前后逐个一致。
- 共享仓库 refs 在每次删除后都与删除前一致：开始时 32 个 ref；之后只新增本轮 sprint/t44ua11 分支，共 33 个。
- `git fsck --connectivity-only` 无错误。`git worktree prune --dry-run` 无输出。

## 2. 每个工作树的复核与删除前记录（第二节 7 项条件）
删除前逐个确认了以下条件：
- `git status --porcelain` 为 0 行。
- 未跟踪文件为 0。
- 跟踪文件与 HEAD 一致（tracked_vs_head_mismatch=0）。
- 没有 worktree lock。
- 不是正式工作树，也不是 ua9 / ua10 工作树，且不属于 B/C 类。
- 被忽略的内容只有 logs/ 与 __pycache__ / .pytest_cache 等缓存。

被忽略的 logs/ 可能是独有证据，所以删除前把非空日志复制到 /workspace/t45ua1/preserved_ignored_logs/<名>/，并用 sha256 逐个核对：共 28 个文件，809861 B，t44ua9 已扫描为干净。缓存视为可再生。

每个工作树另记录了以下内容（manifests/<名>/meta.txt、files.sha256）：
- 路径、HEAD、分支、状态；
- 全部文件（不含 .git 指针文件）的逐文件 SHA256 清单；
- 清单本身的 sha256。

逐文件清单只保留在本地，没有上传，因为其中含敏感跟踪文件的哈希。

| 路径 | 分支（保留） | HEAD | 状态 | 跟踪≠HEAD | 文件数 | 清单 sha256 | 保存日志 | 记录时间 UTC+8 | 删除与删除后检查 |
|---|---|---|---|---|---|---|---|---|---|
| /workspace/quant-desk-ca | sprint/def-w1-r2-caller-audit-20261110 | a4887d2dc9a3 | status_lines=0 untracked=0 | 0 | 1742 | 3fea9d42987c25fc… | 1 verified | 21:31:30 | rc=0; refs_unchanged=yes branch_still=a4887d2dc9a31b69b49e15283e98e85e5b30f24e dir_exists=no worktree_meta=no |
| /workspace/quant-desk-ca13 | sprint/def-w1-ca1-ca3-remediation-20261110 | 6b6038472734 | status_lines=0 untracked=0 | 0 | 1766 | 295fe854bae62d07… | 1 verified | 21:31:39 | rc=0; refs_unchanged=yes branch_still=6b6038472734fc8e4da28fbd25b31f423bb2a58d dir_exists=no worktree_meta=no |
| /workspace/quant-desk-def-h3 | sprint/def-h3-fail-closed-20261110 | aa5a98c331fa | status_lines=0 untracked=0 | 0 | 1496 | f193c9913c9b6449… | 0 | 21:32:41 | rc=0; refs_unchanged=yes branch_still=aa5a98c331fa413487ef0ff0f4fef736ded00564 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-gbv2 | sprint/gate-baseline-v2-prep-20261110 | 5c8b7eb7ffa8 | status_lines=0 untracked=0 | 0 | 1569 | 1a529767a2eeeb12… | 0 | 21:32:43 | rc=0; refs_unchanged=yes branch_still=5c8b7eb7ffa89933491b78105b99556603f33c1e dir_exists=no worktree_meta=no |
| /workspace/quant-desk-h3-contract | sprint/def-h3-test-contract-20261110 | 61b014be7816 | status_lines=0 untracked=0 | 0 | 1529 | 07c2a6dc4913a057… | 0 | 21:32:46 | rc=0; refs_unchanged=yes branch_still=61b014be78166d23f6c4680a7d81c37a5d40cde8 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-phase3 | sprint/morning-20261110-phase3-acceptance | 3b715fe7f9f3 | status_lines=0 untracked=0 | 0 | 1430 | af46a809610e299b… | 3 verified | 21:31:51 | rc=0; refs_unchanged=yes branch_still=3b715fe7f9f3c1939c38b0c9a75fef2151188fd9 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-phase4 | sprint/phase4-forward-sim-prep | 6ca412546f29 | status_lines=0 untracked=0 | 0 | 1383 | ff34c84efca48c7c… | 5 verified | 21:31:54 | rc=0; refs_unchanged=yes branch_still=6ca412546f2981203323d6e367927a91dc122859 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-phase5 | sprint/phase5-strategy-review | 2d4c19d5dd88 | status_lines=0 untracked=0 | 0 | 1382 | e1e2f552a5175c3d… | 5 verified | 21:31:57 | rc=0; refs_unchanged=yes branch_still=2d4c19d5dd8895a3173df8a23b713db695516e1f dir_exists=no worktree_meta=no |
| /workspace/quant-desk-phase6 | sprint/phase6-live-readiness | 14b86f61a379 | status_lines=0 untracked=0 | 0 | 1371 | ce0b3dee13e1881a… | 5 verified | 21:31:59 | rc=0; refs_unchanged=yes branch_still=14b86f61a379ce206af84d82b2e2f6b445cbd230 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-remediation-design | sprint/remediation-design-20261110 | e04428e2d322 | status_lines=0 untracked=0 | 0 | 1457 | 69e79f2e7d0e5897… | 0 | 21:32:02 | rc=0; refs_unchanged=yes branch_still=e04428e2d32291d75948f265b075e90bd8793770 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-w1 | sprint/def-w1-hardlink-protection-20261110 | 544b8bf31e4d | status_lines=0 untracked=0 | 0 | 1621 | 69e8be0c8c592dbc… | 0 | 21:32:48 | rc=0; refs_unchanged=yes branch_still=544b8bf31e4db6c1bd9975c304b622b19fe32594 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-w1r2 | sprint/def-w1-r2-hardening-20261110 | 50950c4c7221 | status_lines=0 untracked=0 | 0 | 1681 | 67266bef68ae54f7… | 0 | 21:32:51 | rc=0; refs_unchanged=yes branch_still=50950c4c72215cf134355fc23736687925396d67 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpm | sprint/wpM-idempotency-hardening | 05ff22b17c99 | status_lines=0 untracked=0 | 0 | 1226 | f126db729023a812… | 1 verified | 21:32:11 | rc=0; refs_unchanged=yes branch_still=05ff22b17c997de1fc192b66e84c488f853ec92e dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpp | sprint/wpP-partial-fills | e28c0bf65e3e | status_lines=0 untracked=0 | 0 | 1288 | 4397856ddcda8a61… | 1 verified | 21:32:13 | rc=0; refs_unchanged=yes branch_still=e28c0bf65e3ee6e673d33711512c0882c167970e dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpr | sprint/wpR-multiacct-partial-stress | 1d8242bbe2ec | status_lines=0 untracked=0 | 0 | 1296 | 924200b9096a7695… | 1 verified | 21:32:16 | rc=0; refs_unchanged=yes branch_still=1d8242bbe2ecdd02993355dff3223de6c871ea0a dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wps | sprint/wpS-builder-run-guard | 78c88315ccdd | status_lines=0 untracked=0 | 0 | 1309 | 8e5056c970aac36e… | 1 verified | 21:32:18 | rc=0; refs_unchanged=yes branch_still=78c88315ccddc11c60eed3100a8d0840300c6d4b dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpt | sprint/wpT-builder-result-propagation | 01039e34a2e9 | status_lines=0 untracked=0 | 0 | 1313 | bd6d262fc375d19c… | 1 verified | 21:32:20 | rc=0; refs_unchanged=yes branch_still=01039e34a2e986ff6c99bffb2aff5408e163b28f dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpu | sprint/wpU-builder-crash-recovery | f56d92e8b0e9 | status_lines=0 untracked=0 | 0 | 1324 | b927a49a6c1b5bc0… | 1 verified | 21:32:23 | rc=0; refs_unchanged=yes branch_still=f56d92e8b0e9b610991faabf9f064d2fdcfec8c2 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wpv | sprint/wpV-us-data-quality | 9a4cb1db8b84 | status_lines=0 untracked=0 | 0 | 1342 | 764becdb24886c17… | 2 verified | 21:32:25 | rc=0; refs_unchanged=yes branch_still=9a4cb1db8b84df4bbb8f5a5bdd171b50e64e44c7 dir_exists=no worktree_meta=no |
| /workspace/quant-desk-wrap | sprint/def-w1-ca13-wrapup-20261110 | 8ff85d24e657 | status_lines=0 untracked=0 | 0 | 1813 | 32e7a8bc1f3c622b… | 0 | 21:32:28 | rc=0; refs_unchanged=yes branch_still=8ff85d24e6574201f9e6acbb5590dc2e15db7e51 dir_exists=no worktree_meta=no |

每次删除后的检查（logs/removal_run.txt）：
- 共享仓库 refs 与基线一致；
- 该分支 tip 不变；
- 目录已不存在；
- .git/worktrees/<名> 已移除；
- 其余工作树的 HEAD / 分支 / status 与删除前一致（work/wtstat_*.txt）。

## 3. 跳过的 2 个
| 路径 | 原因 |
|---|---|
| /workspace/quant-desk-review3（sprint/morning-20261110-review3-hardening @ 3a079d7） | 被仓库内跟踪脚本 scripts/phase3_formal_recheck_readonly.sh 写死引用（`sys.path.insert(0, "/workspace/quant-desk-review3/src")`）。另有正式复核脚本 /workspace/morning_20261110_review3_work/formal_recheck.sh、seccheck.sh、/workspace/phase3_work/formal_recheck*.sh 引用。删除会使正式只读复核流程失效，不满足“删除后不影响其他流程”。 |
| /workspace/quant-desk-morning1110（sprint/morning-20261110-data-gates @ c194df0） | /workspace/morning_20261110_review2_full_pack/rerun_all.sh 以 W= 引用它作为复现运行目录，属于活跃的复现依赖。 |

其余 20 个工作树只被历次一次性 upload/post_verify.sh 脚本以路径引用。这些归档已经验证完毕，分支提交仍在共享仓库，可重新检出，所以判定为不阻塞删除。

## 4. 执行中的问题（如实记录）
- **首轮误跳过 5 个**：def-h3、gbv2、h3-contract、w1、w1r2 的 logs/ 只有 0 字节文件，对空列表执行 `sha256sum -c` 返回失败，脚本按“不确定即跳过”处理了这 5 个。修正为“只有存在非空日志时才复制并核对”后，重新复核这 5 个工作树均未变化，再删除。
- 跳过后出现的“OTHERS CHANGED”提示是误报：比较集合排除了仍然存在的工作树。逐项核对后确认其他工作树没有变化。

## 5. 恢复方法与有效副本
- 分支全部保留，可从共享仓库恢复：`git -C /workspace/quant-desk worktree add <路径> <分支>`。
- 恢复后跟踪文件与删除前清单逐字节可比，因为 HEAD 相同且 mismatch=0。
- 注意：远端各轮孤立归档分支只含交付物，不含完整工作树。完整树的有效副本是共享仓库中的分支提交本身。
- 删除工作树**不会**消除敏感历史，因为对象仍在共享 .git 中，这由历史重写方案处理。

## 6. 剩余工作树（13 个）
- quant-desk（正式）
- e2e_copy_20261106T005855
- quant-desk-morning1110（跳过）
- quant-desk-review3（跳过）
- quant-desk-ua9、quant-desk-ua10
- quant-desk-wpf、wpj、wpk、wpn、wpo
- wpB_copy_20261106T005346
- quant-desk-ua11（本轮新建，用于报告）
