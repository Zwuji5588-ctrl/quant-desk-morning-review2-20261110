# 正式环境元数据前后核验（只用元数据与非数据库文件哈希；未调用旧的内容哈希快照）
- 前：`formal_check/formal_before.txt`；后：`formal_check/formal_after.txt`。
- 内容：HEAD 7c3e4b7 master；20 个已修改文件、32 本账本、hold/gate/ER 登记表 sha256 一致；porcelain 96 行一致；db/ 列表与 desk.sqlite/-wal/-shm 的 dev/ino/nlink/size/mtime/ctime 一致；HOLD 最后状态 HOLD。
- 本轮从未打开、连接、读取正式 desk.sqlite 或其 WAL/SHM；未运行 Builder、作业或迁移程序。
