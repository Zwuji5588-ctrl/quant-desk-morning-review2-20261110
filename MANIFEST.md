# 归档：DEF-W1 硬链接绕过正式数据库保护——隔离修复，供 ChatGPT 独立审阅

- 本分支 `archive/def-w1-hardlink-protection-20261110` 是**孤儿提交**（无父提交、与其他分支无共同祖先）；只上传扫描过的文件快照，本地历史未推送。
- 本地来源：分支 `sprint/def-w1-hardlink-protection-20261110`，tip `544b8bf31e4db6c1bd9975c304b622b19fe32594`，基于 GBv2 准备 tip `5c8b7eb7ffa89933491b78105b99556603f33c1e`（未改动）。
- 本地提交：fa23a06 / a33c329 / 7ea016c 测试先行（红；生产代码与 5c8b7eb 相同）→ 1d560f5 修复 → bdc487d C6b 竞态触发点调整 → 0301e3f 纵深防御测试（杀死 M11/M19）→ d6ec07f 交付物 → 544b8bf SHA256SUMS。
- **生产代码改动仅一个文件**：`src/paper/account_isolation.py`（2da6a7f3… → 9875b561…）。新增测试 `tests/test_def_w1_hardlink_protection.py`（48 个）。其他 tests/ 未改（含 GBv2 F01/P2b，按指令不编辑）。
- 本地 zip 包：`/workspace/def_w1/def_w1_hardlink_pack_20261110.zip`（sha256 见 upload_checks/local_pack.sha256；zip 不上传）。

## 内容
- `instruction/`：指令原文及 sha256（63cfd59a…c19a）。
- `def_w1_hardlink_20261110/`：与本地 tip 对应路径逐字节相同：`src/paper/account_isolation.py`、`tests/test_def_w1_hardlink_protection.py`、`design/def_w1_hardlink_20261110/`（12 项交付物 + SUMMARY、GBV2_IMPACT、PRIOR_BREACH_DISCLOSURE、日志、工具、包内 SHA256SUMS）。
- `upload_checks/`：上传前扫描、扫描脚本、本地包 sha。
- `ARCHIVE_SHA256SUMS`：全部文件 sha256（不含其自身）。

## 不含
任何 .sqlite / WAL / SHM / 数据库（合成库由测试在 tmp 中生成）、real_holdings、快照、凭证、正式登记文件。

## 状态
本修复仅存在于隔离分支。**未部署、未合并、未推送 quant-desk 仓库、未改正式 worktree / HOLD / gate / ER / 账本 / 正式库**。完成不代表部署、不代表 B 采用、不代表 H3 部署、不代表第三阶段验收、不解除 HOLD。

## ⚠ 披露
已有测试 `tests/test_path_isolation.py::test_sanitize_index_does_not_touch_official` 在先前轮次（t44ua1–t44ua3）的全量回归中以普通文件方式读取了正式 desk.sqlite 主文件字节；本轮已发现、用审计守卫拦截并在两边全量回归中排除。详见 design/def_w1_hardlink_20261110/PRIOR_BREACH_DISCLOSURE.md。
