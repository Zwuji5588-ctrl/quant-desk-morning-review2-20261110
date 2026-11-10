# snapshot_official 调用方与改动
## 改动（src/common/path_isolation.py）
- 旧：`hashlib.sha256(p.read_bytes())` —— 读取真实正式文件内容（含 desk.sqlite）。
- 新：只 `os.stat` → `{exists, size, mtime_ns, ctime_ns, dev, ino, nlink, mode}`；不存在或非普通文件 → `{exists: False}`；其他 OSError 抛出（旧实现 `is_file()` 会静默返回 False）。无 read_bytes / open / connect / mmap / copy / 内容哈希（SNAP1 运行时审计、SNAP6 AST 静态检查）。
- 检测能力：大小、mtime、ctime、inode 变化均被检测；ctime 不可由用户回拨，因此“同大小改写并恢复 mtime”在跨 ctime tick 时仍被检测（SNAP3）。**限制**：同一 ctime tick 内、同大小、恢复 mtime 的改写无法由元数据检测。

## 调用方清单（全仓 grep，SNAP7 固化）
| 位置 | 用法 | 影响 |
|---|---|---|
| src/common/path_isolation.py | 定义；`diff_snapshots` 对字典逐键比较 | 结构变化自动适配 |
| scripts/wpj_iss0006_persist_tests.py | 仅 `snapshot_official` + `diff_snapshots`，不索引 `["sha256"]` | 兼容；**本次未运行该脚本**（它对真实正式根做快照；元数据化后不再读内容，但仍对真实路径 stat） |
| tests/test_path_isolation.py | sanitize 测试（已重设计，见 08） | 不再对真实路径调用 |
| tests/test_def_w1_r2_snapshot_metadata.py | 新测试，全部在合成根 | — |

测试中不再对真实正式路径调用 snapshot_official（SNAP7 + 守卫）。
