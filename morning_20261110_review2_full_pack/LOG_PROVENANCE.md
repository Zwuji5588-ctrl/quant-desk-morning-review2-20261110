# 日志来源说明（原始 vs 重跑）

| 文件 | 类型 | 生成时间(UTC) | 说明 |
|---|---|---|---|
| 04_test_logs_original/review2_test_first_red_run.txt | **原始** | 2026-11-10T00:29:49Z（提交 ced8829 前，修复代码之前） | 第二轮测试先行红灯：16 failed, 2 passed, 10 errors。原始记录未含退出码/时长，且已过滤 pandas 警告行 |
| 04_test_logs_original/full_suite_run.txt | **原始** | 2026-11-10T00:41:24Z | 325 passed（已过滤 pandas 警告行；无退出码） |
| 04_test_logs_original/waiting_data_propagation_tests.txt | **原始** | 2026-11-10T00:41:55Z | 30 passed |
| 04_test_logs_original/dsr_hold_guard_tests.txt | **原始** | 2026-11-10T00:42:02Z | 7 passed |
| 04_test_logs_original/review2_new_tests_verbose.txt | **原始** | 2026-11-10T00:41:09Z | 31 passed |
| 04_test_logs_original/mutation_round1.txt / mutation_round2.txt | **原始** | 00:36:39–00:38:36Z / 00:39:00–00:41:02Z | 22/26、25/26 杀死 |
| 04_test_logs_original/real_brief_replay.json | **原始** | 第二轮 | 真实 11-10 晨报回放 INCONSISTENT |
| 04_test_logs_original/final_formal_state_verification_review2.txt | **原始** | 2026-11-10T00:43:28Z | 第二轮正式状态复核 |
| 05_test_logs_rerun/RERUN_full_suite_325.txt | **重跑** | 2026-11-10T01:45Z | 因原始日志缺退出码/时长而重跑；未过滤；含命令、起止时间、时长、退出码 |
| 05_test_logs_rerun/RERUN_waiting_data_30.txt | **重跑** | 2026-11-10T01:46Z | 同上 |
| 05_test_logs_rerun/RERUN_dsr_hold_guard_7.txt | **重跑** | 2026-11-10T01:46Z | 同上 |
| 05_test_logs_rerun/RERUN_mutation_26.txt + MUTATION_26_PER_MUTANT_SUMMARY.md | **重跑** | 2026-11-10T01:46–01:48Z | 逐变异结果 + 存活原因 |
| 06_red_green/RED_reproduction_ced8829_review2_tests.txt | **重现** | 2026-11-10T01:46Z | 在 `git archive ced8829` 解压的临时目录运行（未用 `git worktree add`，以免在正式仓库 .git 写入 worktree 元数据）；GIT_DIR 只读指向 /workspace/quant-desk/.git 供 g01 的 `git show`；结果与原始红灯一致：16 failed, 2 passed, 10 errors，退出码 1；临时目录已删除 |
| 06_red_green/GREEN_reproduction_43fcf5f_review2_tests.txt | **重现** | 2026-11-10T01:46Z | 修复提交 43fcf5f：28 passed，退出码 0（m01–m03 在 830e99a 才加入） |
| 06_red_green/GREEN_rerun_tip_c194df0_new_tests_31.txt | **重跑** | 2026-11-10T01:46Z | tip c194df0：31 passed，退出码 0 |
| 07_formal_recheck/FORMAL_READONLY_RECHECK.txt | **本次新做** | 2026-11-10T01:45:41Z | 正式基线只读复核 |

所有重跑都在 tip c194df0 的工作树（干净，未提交任何内容）或临时目录中进行，设置了 PYTHONDONTWRITEBYTECODE=1；只往打包目录和 /tmp 写入。
