# 私有 GitHub 归档分支与全新 clone 逐文件校验（第 11、12 项）

* 仓库：`Zwuji5588-ctrl/quant-desk-morning-review2-20261110`（PRIVATE，推送前后均核对）。
* 新分支：`archive/def-w1-hardlink-protection-20261110`，**孤儿提交**，普通 push（无 force），不触碰其他 9 个 ref（HEAD + 8 个归档分支，含 1e25f78 / 88d2618 / bc629f8）。
* 内容：`MANIFEST.md`、`ARCHIVE_SHA256SUMS`、`instruction/`（指令原文 + sha256）、`def_w1_hardlink_20261110/`（本目录、src/paper/account_isolation.py、tests/test_def_w1_hardlink_protection.py，与本地 tip 逐字节相同）、`upload_checks/`（扫描脚本、上传前扫描、本地包 sha）。不含任何 .sqlite / WAL / SHM。
* 推送后：`gh repo view` 可见性、`git ls-remote` 与推送前对比（其他 ref 不变）、全新 clone 检查孤儿/文件数/工作树干净、`sha256sum -c ARCHIVE_SHA256SUMS`、包内 SHA256SUMS、与本地 tip 逐文件 sha256 比对、与上传树逐文件比对、数据库类文件检查、clone 后再次安全扫描。
* 结果不能写进它自己所在的提交，因此记录在本地 `/workspace/def_w1/upload/post_upload_verify.txt` 并在最终报告中给出。
