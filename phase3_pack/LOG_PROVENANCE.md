# 日志来源

- 04_evidence 中带 `### 命令/开始/结束/时长/退出码` 头部的日志，都由 `scripts/phase3_run_logged.sh` 生成，内容未过滤，与验收分支 tip 3b715fe 中 `reports/phase3/evidence/` 下的文件逐字节相同（见 SHA256SUMS，也可与 bundle 比对）。
- 测试在 `git archive <rev>` 临时副本中运行（`scripts/phase3_archive_pytest.sh`）。副本的 DESK_ROOT 指向临时目录，不会触及正式 db。不同分支或提交的测试结果分开记录，不混用；每份日志都标明修订号。
- 两份作废日志按原样保留并标注：`*attempt1_FAILED_env_error*`（GIT_DIR 为空导致的环境错误）、`*attempt1_ABORTED_by_operator*`（重复并发运行，已终止）。它们不作为结论依据。
- 07_restore_check/restore_phase3_bundle_chain_log.txt 是打包时生成的，不在仓库内。
- 正式只读复核：evidence/wp37_formal_readonly_recheck_final.txt。复核在打包前、提交 3b715fe 之前执行，因此其中记录的 phase3 分支为 69ed866。之后的 3b715fe 只增加了这份日志和重新生成的日志索引。
- 打包前 gitleaks（gitleaks dir，打包目录）：no leaks found；文件名扫描：未发现 sqlite/db/snapshot/real_holdings/env/secret/key 文件。
