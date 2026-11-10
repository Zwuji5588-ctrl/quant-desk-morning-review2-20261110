# 基线核对：dc00bb1 与 50950c4
- `dc00bb19b5e89a9743da8777244d2b5586d3179f` 存在，位于 `sprint/def-w1-r2-hardening-20261110`，是该分支 tip `50950c4` 的**父提交**（祖先）。
- 远端归档 `archive/def-w1-r2-hardening-20261110` = `cdab7efeb3ba2b102af856fc424b272a804f7ef1`（已核对），是 dc00bb1 的文件快照。
- `50950c4` 只在 dc00bb1 之上增加上传后核验记录（design/def_w1_r2_20261110 下 4 个文件：16_ARCHIVE_AND_FRESH_CLONE_VERIFY.md、SHA256SUMS、logs/50_post_upload_verify.txt、tools/w1r2_post_verify.sh）；src/ 与 tests/ 与 dc00bb1 完全相同。
- 上一轮报告的 tip 50950c4 与指令中的 dc00bb1 的差异即此：50950c4 = 上传后补记的证据提交。
- **本轮基于 dc00bb1**（指令指定版本、即已归档并供审阅的版本）。新分支 `sprint/def-w1-r2-caller-audit-20261110`，工作树 `/workspace/quant-desk-ca`。R2 分支与其归档未修改。
