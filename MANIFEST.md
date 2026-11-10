# 归档：DEF-H3 后续测试契约整理（独立工作包），供 ChatGPT 独立审阅

- 本分支 `archive/def-h3-test-contract-20261110` 是**孤儿提交**：没有父提交，与仓库其他分支没有共同祖先；只上传经过扫描的文件快照，本地历史未推送。
- 对应本地来源：分支 `sprint/def-h3-test-contract-20261110`，tip `61b014be78166d23f6c4680a7d81c37a5d40cde8`，基于 DEF-H3 修复提交 `aa5a98c331fa413487ef0ff0f4fef736ded00564`（未改动；其归档 archive/def-h3-fix-20261110 @1e25f78 未触碰）。
- 本地提交：2f84b5a 契约测试 + 原测试 sha 快照 → e58ed86 参数化 id → f041dc2 交付物/日志 → 61b014b SHA256SUMS。
- **只改测试**：scripts/、src/ 与 aa5a98c 无差异；原有 29 个 tests 文件与 5 个旧脚本测试逐字节一致。
- 本地 zip 包：`/workspace/def_h3_test_contract/h3_test_contract_pack_20261110.zip`，sha256 `b1bb79f75484e2a42f342f2b6cde7b37d9422ad488371b46e323b1c48f022183`（zip 本身不上传；内容与本目录相同文件一致）。

## 内容
- `instruction/`：指令原文及 sha256（b69f19c3…715f）。
- `def_h3_test_contract_20261110/`：与本地 tip 中对应路径逐字节相同：
  - `tests/test_h3_contract_A_approved_exception.py`（方案 A 候选，37 项）、`tests/test_h3_contract_B_gate_baseline_v2.py`（方案 B 候选，34 项）、`tests/test_h3_phase3jk_negative_recontract.py`（68 项）、`tests/h3_contract_support.py`、`tests/fixtures_h3_contract/`；
  - `design/def_h3_test_contract_20261110/`：10 个交付物、日志、工具、原测试 sha 快照、包内 SHA256SUMS。
- `upload_checks/`：上传前扫描、扫描脚本、本地 zip 包 sha。
- `ARCHIVE_SHA256SUMS`：本分支全部文件 sha256（不含其自身）。

## 不含
sqlite、WAL、SHM、real_holdings、快照、数据库、凭证、正式登记文件。

## 状态
A/B 均为候选，**未选择、未合并**，待用户决定。**本工作包完成不代表 H3 正式部署，不代表 HOLD 解除，不代表第三阶段验收通过。**
