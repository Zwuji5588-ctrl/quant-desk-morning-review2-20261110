# 独立复现脚本
- `tools/ca_startup_independent_repro.py`（见 04）。仅标准库 + 被测系统；入口 `from paper.engine import PaperEngine`；真实 EACCES；不调用 pin/refuse/is_official/startup_identity_failures。
- 结果：
| 版本 | PaperEngine(原正式 inode 的别名) | PaperEngine(独立库) |
|---|---|---|
| dc00bb1 | 构造成功；隔离迁移写入原正式 inode（bypass） | 构造成功 |
| 修复 6784543 | OfficialDatabaseForbidden；未隔离迁移；主文件 sha 不变；逻辑 dump 改变（幂等迁移写入，CA-1） | OfficialDatabaseForbidden；同左 |
