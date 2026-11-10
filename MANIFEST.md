# 归档：DEF-H3 隔离修复（U-05 已批准），供 ChatGPT 独立审阅

- 本分支 `archive/def-h3-fix-20261110` 是**孤儿提交**：没有父提交，与仓库其他分支没有共同祖先。
- 本地 sprint 历史**没有推送**：本地仓库更早的历史含有未改写的 real_holdings 记录，所以只上传经过扫描的文件快照。
- 对应的本地来源：
  - 分支 `sprint/def-h3-fail-closed-20261110`，tip `aa5a98c331fa413487ef0ff0f4fef736ded00564`；
  - 起点为整改设计 tip `e04428e2d32291d75948f265b075e90bd8793770`（源代码基线 3b715fe7f9f3c1939c38b0c9a75fef2151188fd9）。
- 本地提交序列：
  - 40a293b：先写测试（红灯）
  - f4b7f32：修复
  - 4fc8781：加强测试，最终代码与测试
  - 05beded：证据
  - aa5a98c：交付物和 SHA256SUMS
- 正式代码 7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853 只用于确认缺陷来源，**没有修改**。

## 内容
- `instruction/`：执行指令原文及其 sha256（e5426c24…f188）。
- `def_h3_fix_20261110/`：与本地 tip 中对应路径逐字节相同。
  - `scripts/run_builder_gated.py`：修复后的入口，sha256 d342c4ad0184d54b737cbba150b755502d56339adfa16184cec74fa79f0047e5。
  - `tests/test_def_h3_hold_chain_fail_closed.py`：H3 测试，83 项。
  - `design/def_h3_20261110/`：10 个交付物、原始日志、工具和包内 SHA256SUMS。
  - `run_builder_gated.fix.patch`：e04428e 到 tip 的入口代码 diff。
  - `run_builder_gated.BEFORE_e04428e.py`：修复前的入口文件，便于对照。
- `upload_checks/`：上传前扫描结果和扫描脚本。
- `ARCHIVE_SHA256SUMS`：本分支全部文件的 sha256（不含它自身）。

## 不含
sqlite、WAL、SHM、real_holdings、快照、数据库、凭证、正式登记文件。

## 最终状态
H3 隔离修复完成；正式系统仍为 HOLD；没有合并，没有 RELEASE，没有运行正式 Builder。
