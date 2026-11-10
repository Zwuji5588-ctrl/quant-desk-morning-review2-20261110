# 第三阶段：全量 / 专项测试日志索引（未过滤原始日志）

每份日志由 `scripts/phase3_run_logged.sh` 生成：开头写命令、工作目录、环境、开始时间，结尾写结束时间、时长、退出码，中间是完整的 stdout+stderr，没有过滤。时间是 UTC，后面附北京时间（UTC+8），日期都是 2026-11-10。测试解释器：`/workspace/quant-desk/.venv/bin/python`（Python 3.13.5，pytest 9.2.0，只读使用）。在 archive 副本里运行时，`GIT_DIR` 只读地指向共享对象库（p1f13/g01/h01 需要用到 git 对象）。

| 日志（reports/phase3/evidence/） | 开始 UTC / 北京 | 结束 UTC / 北京 | 时长 s | 退出码 | 结果行 |
|---|---|---|---|---|---|
| `wp31_b11_original_body_on_tip_code.txt` | 04:09:20.683 / 12:09:20 | 04:09:21.814 / 12:09:21 | 1.13 | 1 | 1 failed, 27 deselected, 8 warnings in 0.85s |
| `wp31_green_added_p1t09_p1t10_on_c194df0_code.txt` | 04:09:02.516 / 12:09:02 | 04:09:05.068 / 12:09:05 | 2.55 | 1 | 2 failed, 42 deselected, 4 warnings in 2.28s |
| `wp31_original42_tests_3f9b466_on_tip_code.txt` | 04:08:26.430 / 12:08:26 | 04:08:31.069 / 12:08:31 | 4.64 | 0 | 42 passed, 12 warnings in 4.37s |
| `wp31_original42_tests_on_c194df0_code_red.txt` | 04:08:31.378 / 12:08:31 | 04:08:42.115 / 12:08:42 | 10.74 | 1 | 31 failed, 11 passed, 12 warnings in 10.47s |
| `wp31_original42_with_original_review2_helpers_on_tip_code.txt` | 04:09:52.099 / 12:09:52 | 04:09:56.386 / 12:09:56 | 4.29 | 0 | 42 passed, 12 warnings in 4.04s |
| `wp31_original_review2_tests_c194df0_on_tip_code.txt` | 04:08:42.401 / 12:08:42 | 04:08:56.805 / 12:08:56 | 14.40 | 1 | 6 failed, 22 passed, 12 warnings in 14.13s |
| `wp31_tip_review3_tests_on_tip.txt` | 04:08:57.090 / 12:08:57 | 04:09:02.224 / 12:09:02 | 5.13 | 0 | 48 passed, 12 warnings in 4.87s |
| `wp32_defect_tests_GREEN_on_fix_commit_normal.txt` | 04:15:06.709 / 12:15:06 | 04:15:09.637 / 12:15:09 | 2.93 | 0 | 16 passed, 3 xfailed, 12 warnings in 2.70s |
| `wp32_defect_tests_GREEN_on_fix_commit_runxfail.txt` | 04:15:03.914 / 12:15:03 | 04:15:06.471 / 12:15:06 | 2.56 | 1 | 3 failed, 16 passed, 12 warnings in 2.32s |
| `wp32_defect_tests_RED_on_3a079d7_code_runxfail.txt` | 04:12:36.123 / 12:12:36 | 04:12:38.604 / 12:12:38 | 2.48 | 1 | 18 failed, 1 passed, 12 warnings in 2.24s |
| `wp33_DEF-T5_a12_GREEN_on_2ecb19e.txt` | 04:25:04.829 / 12:25:04 | 04:25:05.829 / 12:25:05 | 1.00 | 0 | 2 passed, 23 deselected, 12 warnings in 0.79s |
| `wp33_DEF-T5_a12_RED_on_9e2c15b.txt` | 04:25:02.951 / 12:25:02 | 04:25:04.580 / 12:25:04 | 1.63 | 1 | 1 failed, 1 passed, 23 deselected, 12 warnings in 1.39s |
| `wp33_dsr_hold_guard_acceptance_HEAD.txt` | 04:17:16.825 / 12:17:16 | 04:17:18.748 / 12:17:18 | 1.92 | 0 | 9 passed, 383 deselected in 1.70s |
| `wp33_dsr_hold_guard_same_selection_as_review3.txt` | 04:17:51.011 / 12:17:51 | 04:17:52.075 / 12:17:52 | 1.06 | 0 | 7 passed, 72 deselected, 4 warnings in 0.84s |
| `wp33_full_suite_acceptance_HEAD.txt` | 04:15:21.214 / 12:15:21 | 04:15:59.896 / 12:15:59 | 38.68 | 0 | 389 passed, 3 xfailed, 8 warnings in 38.34s |
| `wp33_full_suite_review3_tip_3a079d7.txt` | 04:16:00.110 / 12:16:00 | 04:16:44.708 / 12:16:44 | 44.61 | 0 | 373 passed, 8 warnings in 44.26s |
| `wp33_mutation_phase3_18_attempt1_ABORTED_by_operator.txt` | 04:15:21.061 / 12:15:21 |  /  |  |  |  |
| `wp33_mutation_phase3_18_on_acceptance_HEAD.txt` | 04:18:43.961 / 12:18:43 | 04:20:14.480 / 12:20:14 | 90.52 | 0 | mutants18 killed12 survived6 ['P02', 'P04', 'P05', 'P07', 'P08', 'P15'] not_applied0 [] base_okTrue |
| `wp33_mutation_phase3_18_round2_on_692a287.txt` | 04:22:48.593 / 12:22:48 | 04:24:17.840 / 12:24:17 | 89.25 | 0 | mutants18 killed17 survived1 ['P07'] not_applied0 [] base_okTrue |
| `wp33_mutation_review3_36_on_acceptance_HEAD.txt` | 04:16:15.357 / 12:16:15 | 04:18:43.956 / 12:18:43 | 148.60 | 0 | mutants36 killed35 survived1 ['Q21'] not_applied0 [] base_okTrue |
| `wp33_mutation_review3_36_on_acceptance_HEAD_attempt1_FAILED_env_error.txt` | 04:15:20.999 / 12:15:20 | 04:15:21.057 / 12:15:21 | 0.06 | 1 |  |
| `wp33_real_brief_replay_run_acceptance_HEAD.txt` | 04:17:52.334 / 12:17:52 | 04:17:54.098 / 12:17:54 | 1.76 | 0 | {"status": "INCONSISTENT", "n_problems": 6, "n_not_verified": 14, "n_warnings": 2, "price_statements_checked": 17, "formal_unchanged": true} |
| `wp33_regression_review2_round1_acceptance_HEAD.txt` | 04:17:00.158 / 12:17:00 | 04:17:16.574 / 12:17:16 | 16.42 | 0 | 82 passed, 12 warnings in 16.18s |
| `wp33_targeted_p0a_acceptance_HEAD.txt` | 04:16:45.046 / 12:16:45 | 04:16:50.165 / 12:16:50 | 5.12 | 0 | 6 passed, 61 deselected, 12 warnings in 4.84s |
| `wp33_targeted_p0b_acceptance_HEAD.txt` | 04:16:50.412 / 12:16:50 | 04:16:52.156 / 12:16:52 | 1.74 | 0 | 6 passed, 60 deselected, 1 xfailed, 12 warnings in 1.49s |
| `wp33_targeted_p1f_acceptance_HEAD.txt` | 04:16:58.193 / 12:16:58 | 04:16:59.919 / 12:16:59 | 1.73 | 0 | 24 passed, 43 deselected, 12 warnings in 1.51s |
| `wp33_targeted_p1h_acceptance_HEAD.txt` | 04:16:56.802 / 12:16:56 | 04:16:57.956 / 12:16:57 | 1.15 | 0 | 9 passed, 56 deselected, 2 xfailed, 12 warnings in 0.94s |
| `wp33_targeted_p1t_acceptance_HEAD.txt` | 04:16:52.395 / 12:16:52 | 04:16:56.567 / 12:16:56 | 4.17 | 0 | 24 passed, 43 deselected, 12 warnings in 3.94s |
| `wp34_independent_restore_review3_pack.txt` | 04:31:10.339 / 12:31:10 | 04:31:44.973 / 12:31:44 | 34.63 | 0 | 373 passed, 8 warnings in 33.14s |
| `wp35_FINAL_defect_tests_all25_on_3a079d7_code_runxfail.txt` | 04:33:53.850 / 12:33:53 | 04:33:57.127 / 12:33:57 | 3.28 | 1 | 22 failed, 3 passed, 12 warnings in 3.05s |
| `wp35_FINAL_dsr_hold_guard_on_2ecb19e.txt` | 04:26:23.893 / 12:26:23 | 04:26:24.661 / 12:26:24 | 0.77 | 0 | 7 passed, 72 deselected, 4 warnings in 0.55s |
| `wp35_FINAL_full_suite_on_2ecb19e.txt` | 04:25:19.555 / 12:25:19 | 04:25:55.573 / 12:25:55 | 36.02 | 0 | 395 passed, 3 xfailed, 8 warnings in 35.74s |
| `wp35_FINAL_mutation_phase3_18_round3_on_2ecb19e.txt` | 04:28:50.644 / 12:28:50 | 04:30:17.457 / 12:30:17 | 86.81 | 0 | mutants18 killed18 survived0 [] not_applied0 [] base_okTrue |
| `wp35_FINAL_mutation_review3_36_on_2ecb19e.txt` | 04:26:30.927 / 12:26:30 | 04:28:50.638 / 12:28:50 | 139.71 | 0 | mutants36 killed35 survived1 ['Q21'] not_applied0 [] base_okTrue |
| `wp35_FINAL_original42_3f9b466_on_2ecb19e.txt` | 04:26:24.870 / 12:26:24 | 04:26:28.967 / 12:26:28 | 4.10 | 0 | 42 passed, 12 warnings in 3.87s |
| `wp35_FINAL_real_brief_replay_run_on_2ecb19e.txt` | 04:26:29.184 / 12:26:29 | 04:26:30.897 / 12:26:30 | 1.71 | 0 | {"status": "INCONSISTENT", "n_problems": 6, "n_not_verified": 14, "n_warnings": 2, "price_statements_checked": 17, "formal_unchanged": true} |
| `wp35_FINAL_regression_review2_round1_on_2ecb19e.txt` | 04:26:09.176 / 12:26:09 | 04:26:23.679 / 12:26:23 | 14.50 | 0 | 82 passed, 12 warnings in 14.27s |
| `wp35_FINAL_targeted_p0a_on_2ecb19e.txt` | 04:25:55.824 / 12:25:55 | 04:25:58.363 / 12:25:58 | 2.54 | 0 | 6 passed, 67 deselected, 12 warnings in 2.31s |
| `wp35_FINAL_targeted_p0b_on_2ecb19e.txt` | 04:25:58.584 / 12:25:58 | 04:26:00.170 / 12:26:00 | 1.59 | 0 | 6 passed, 66 deselected, 1 xfailed, 12 warnings in 1.37s |
| `wp35_FINAL_targeted_p1f_on_2ecb19e.txt` | 04:26:07.243 / 12:26:07 | 04:26:08.964 / 12:26:08 | 1.72 | 0 | 25 passed, 48 deselected, 12 warnings in 1.50s |
| `wp35_FINAL_targeted_p1h_on_2ecb19e.txt` | 04:26:05.840 / 12:26:05 | 04:26:07.023 / 12:26:07 | 1.18 | 0 | 9 passed, 62 deselected, 2 xfailed, 12 warnings in 0.96s |
| `wp35_FINAL_targeted_p1t_on_2ecb19e.txt` | 04:26:00.403 / 12:26:00 | 04:26:05.591 / 12:26:05 | 5.19 | 0 | 29 passed, 44 deselected, 12 warnings in 4.95s |
| `wp35_FINAL_targeted_p1t_precise_on_2ecb19e.txt` | 04:31:00.698 / 12:31:00 | 04:31:04.422 / 12:31:04 | 3.72 | 0 | 24 passed, 45 deselected, 12 warnings in 3.50s |
| `wp36_security_bandit_changed_files.txt` | 04:25:29.671 / 12:25:29 | 04:25:29.928 / 12:25:29 | 0.26 | 1 | 218	    assert p.returncode ! 0 and out.get("status") ! "通过", out |
| `wp36_security_gitleaks_commit_range.txt` | 04:34:48.046 / 12:34:48 | 04:34:48.453 / 12:34:48 | 0.41 | 0 | 4:34AM INF no leaks found |
| `wp36_security_gitleaks_scripts_phase3.txt` | 04:34:55.969 / 12:34:55 | 04:34:56.310 / 12:34:56 | 0.34 | 0 | 4:34AM INF no leaks found |
| `wp36_security_gitleaks_untracked_reports_scripts.txt` | 04:34:48.458 / 12:34:48 | 04:34:48.874 / 12:34:48 | 0.42 | 0 | 4:34AM INF no leaks found |
| `wp37_formal_readonly_recheck_1.txt` | 04:31:59.455 / 12:31:59 | 04:31:59.841 / 12:31:59 | 0.39 | 0 | HEAD7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853 branchmaster master7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853  期望 7c3e4b7f86b3a1ddeea3d8718d5bb06 |
| `wp37_formal_readonly_recheck_final.txt` | 04:36:57.862 / 12:36:57 | 04:36:58.218 / 12:36:58 | 0.36 | 0 | HEAD7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853 branchmaster master7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853  期望 7c3e4b7f86b3a1ddeea3d8718d5bb06 |

注：没有结束时间 / 退出码的那一行是被中止的作废运行（见 PRE_POST §5）。`wp36_security_bandit_changed_files.txt` 的退出码 1 表示“有发现”（bandit 的约定）。结果：1 个 High（phase3_acceptance_mutation.py 里内部常量拼的 git archive 管道用了 `shell=True`，是从第三轮的变异脚本照搬的，没有外部输入，只用于测试），其余都是 Low（subprocess、assert、try/except）。gitleaks 结果见 `wp36_security_gitleaks_*.txt`。
