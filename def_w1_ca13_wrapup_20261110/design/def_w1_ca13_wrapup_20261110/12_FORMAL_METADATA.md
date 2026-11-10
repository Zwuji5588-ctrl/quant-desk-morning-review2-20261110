# 正式环境元数据检查（只用 stat / 非 DB 文件哈希；从未打开、读取或连接 desk.sqlite / -wal / -shm；未使用内容哈希快照）

| 项目 | 之前 2026-11-10 19:51:27 (UTC+8) | 之后 2026-11-10 20:05:20 (UTC+8) |
|---|---|---|
| HEAD | 7c3e4b7f… master | 7c3e4b7f… master |
| 20 个已修改文件 | ALL OK | ALL OK |
| 32 个账本 | ALL OK | ALL OK |
| HOLD/gate/ER 登记 | ALL OK | ALL OK |
| HOLD 最后状态 | HOLD | HOLD |
| db stat（dev/ino/nlink/size/mtime/ctime） | 与 t44ua6 基线相同 | 与 t44ua6 基线相同 |
| db/ 列表 | 相同 | 相同 |
| git status porcelain | 96 行，相同 | 97 行：多出未跟踪的 findings/findings_20261110T120135+0000.jsonl（见 11 第 8 条） |

原始输出：formal_check/formal_before.txt、formal_after.txt、formal_db_stat_*.txt；脚本 tools/formal_metadata_check.sh。
