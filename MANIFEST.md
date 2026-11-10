# 归档：DEF-W1 第二轮加固（正式路径消失/替换、WAL/SHM、fd 扫描失败关闭、已有事务、snapshot_official 元数据化、GBv2 F01/P2b 契约修正）——隔离修复，供 ChatGPT 独立审阅

- 本分支 `archive/def-w1-r2-hardening-20261110` 是**孤儿提交**（无父提交、与其他分支无共同祖先）；只上传扫描过的文件快照，本地历史未推送。
- 本地来源：分支 `sprint/def-w1-r2-hardening-20261110`，tip `dc00bb19b5e89a9743da8777244d2b5586d3179f`，基于 DEF-W1 tip `544b8bf31e4db6c1bd9975c304b622b19fe32594`（未改动；其归档 123e549 未改动）。
- 本地提交：35f6950 测试先行 → ee64d9f SNAP6 AST → ce4b244 修复 → ab9d9b9 SNAP3 ctime tick → fa67711 fd 扫描退避（k6 可用性）→ 414762a 文档换行 → 266ebe3 N6/N7（杀死存活变异 P03/X05）→ 6364620 / c71edb8 / dc00bb1 交付物。
- **生产代码改动仅 2 个文件**：`src/paper/account_isolation.py`（9875b561… → 36169208…）、`src/common/path_isolation.py`（828b504b… → 2095809f…）。
- 测试：新增 test_def_w1_r2_hardening.py（34）、test_def_w1_r2_snapshot_metadata.py（7）、w1r2_content_guard.py（守卫 helper）；修改 test_path_isolation.py（sanitize 重设计）、test_wpr_wpo_synthetic_db.py（F01/P2b）、test_def_w1_hardlink_protection.py（E4 增加 rmdir，已披露）。
- 本地 zip 包：/workspace/def_w1_r2/def_w1_r2_hardening_pack_20261110.zip（上传后生成，sha 在本地 .sha256 文件中；zip 不上传）。

## 内容
- `instruction/`：指令原文及 sha256（2448d596…523a）。
- `def_w1_r2_hardening_20261110/`：与本地 tip 对应路径逐字节相同：上述 src 2 个文件、tests 6 个文件、`design/def_w1_r2_20261110/`（交付物、日志、工具、正式核验元数据记录、包内 SHA256SUMS）。
- `upload_checks/`：扫描脚本、上传前扫描结果。
- `ARCHIVE_SHA256SUMS`：全部文件 sha256（不含其自身）。

## 不含
任何 .sqlite / WAL / SHM / 数据库（合成库由测试在 tmp 中生成）、real_holdings、快照数据、凭证、正式登记文件。

## 状态
仅存在于隔离分支。**未部署、未合并、未推送 quant-desk 仓库、未改正式 worktree / HOLD / gate / ER / 账本 / 正式库；从未打开正式 desk.sqlite 或其 WAL/SHM。** 完成不代表部署、B 采用、H3 部署、第三阶段验收或解除 HOLD。

## 披露（保留）
- DEF-W1 PRIOR_BREACH_DISCLOSURE（旧 sanitize 测试在 t44ua1–t44ua3 读取正式 desk.sqlite 字节）保留在 DEF-W1 归档，未改写。
- 本轮守卫自检首次运行曾包含一次对真实正式路径的 open 探测，被守卫在系统调用前拦截，随后删除（11_GUARD_EVENTS.md）。
- 更正：DEF-W1 报告称迁移无生产调用方，有误（01_DEFECT_ANALYSIS.md R2-P）。
