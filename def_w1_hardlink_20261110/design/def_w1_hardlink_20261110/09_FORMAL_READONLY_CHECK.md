# 正式环境只读前后对比（未打开任何数据库）

方法：git rev-parse / git status、对非数据库文件 sha256sum、`ls -la --time-style=full-iso db`（仅元数据）。未打开 desk.sqlite，未读取 -wal/-shm 内容。

| 项目 | 开工前（09:22:01Z = 北京 17:22） | 收尾（09:36:39Z = 北京 17:36） | 结论 |
|---|---|---|---|
| 正式 HEAD | 7c3e4b7f86b3…（master） | 7c3e4b7f86b3…（master） | 不变 |
| 20 个已修改文件 sha256 | 记录值 | 全部 OK（20） | 不变 |
| 32 个账本 sha256 | 参考值 | 全部 OK（32） | 不变 |
| hold_registry.jsonl | 4a2a2ddb… | 4a2a2ddb… | 不变 |
| gate_registry.jsonl | 2f3fcf5c… | 2f3fcf5c… | 不变 |
| entry_restriction_registry.jsonl | fe9bb521… | fe9bb521… | 不变 |
| git status --porcelain | 96 行 | 96 行，diff 为空 | 不变 |
| db/ 列表 | desk.sqlite 1458176 B @04:09:05Z；-shm 32768 B @04:36:58Z；-wal 0 B @04:27:42Z | 相同 | 不变 |
| HOLD 尾部状态 | HOLD | HOLD | 不变 |

开工前未记录 inode 号 → inode 前后对比 **NOT VERIFIED**（size/mtime 已对比）。
所有 pytest 运行的 W1 守卫事件日志：探针 1 条（预期，拦截于 open 之前）；RED / GREEN / 全量基线 / 全量修复 / 独立复建：**无事件**；变异运行：6 条 os.remove 误报（tmp 符号链接，见 PRIOR_BREACH_DISCLOSURE.md）。
原始输出：logs/40_formal_readonly_before_after.txt；开工记录见 logs/00_baseline_record.txt。
