# 正式工作区核验（只用元数据与非数据库文件哈希；从未打开 desk.sqlite / -wal / -shm）
- 开始前：`formal_check/00_baseline_before.txt`（2026-11-10 18:09 北京时间）。结束后：`formal_check/01_formal_after.txt`（18:33 北京时间）。
- HEAD 7c3e4b7 master；20 个已修改文件 ALL OK；32 本账本 ALL OK；登记表 hold 4a2a2ddb… / gate 2f3fcf5c… / ER fe9bb521… 不变；porcelain 96 行一致；db/ 列表一致；desk.sqlite、-wal、-shm 的 dev/ino/nlink/size/mtime/ctime 一致；HOLD 最后一条仍为 HOLD。
- 8 笔挂单、2 个空仓账户位于数据库内，未打开数据库，因而未直接核验其内容；数据库文件元数据（含 ctime）不变。
