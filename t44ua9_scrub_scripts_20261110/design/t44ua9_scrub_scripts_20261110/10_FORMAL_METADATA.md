# 10 正式环境元数据核对（只做经审计的元数据检查；从未打开/读取/连接正式 desk.sqlite、WAL、SHM）

脚本 /workspace/t44ua9/formal_check.sh（stat + 非 DB 文件哈希；不使用旧的内容哈希快照方式）。
| 项目 | 本轮开始 20:18:38 UTC+8（`logs/formal_before.txt`） | 本轮结束 20:56:26 UTC+8（`logs/formal_after.txt`） |
|---|---|---|
| 正式 HEAD | 7c3e4b7（master） | 7c3e4b7（master） |
| 20 个已修改文件 | 全部一致 | 全部一致 |
| 32 个账本 | 全部一致 | 全部一致 |
| HOLD / gate / ER 登记 | 一致 | 一致 |
| HOLD 最后状态 | HOLD | HOLD |
| db stat（dev/ino/nlink/size/mtime/ctime）与 db/ 目录列表 | 与 t44ua6 基线一致 | 与 t44ua6 基线一致 |

git status --porcelain：开始与结束均 97 行且完全相同。与 def_w1_r2 的 96 行基线相比，唯一新增是
`findings/findings_20261110T120135+0000.jsonl`（20:01:35 UTC+8）——由每 4 小时运行一次的 **Scout 例行任务**生成，不是本轮操作产生的。
（findings_20261110T040911、T080236 同样来自 Scout，已在之前轮次的基线中。）
未运行 Builder；未合并、未推送 quant-desk；费用 $0。
