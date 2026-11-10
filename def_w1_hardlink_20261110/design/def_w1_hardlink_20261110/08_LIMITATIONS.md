# 局限：TOCTOU / 硬链接 / WAL-SHM / ATTACH / bind mount

1. **TOCTOU（检查到使用之间）**：缓解措施 = ①入口检查 ②持写锁（BEGIN IMMEDIATE）后、第一条写前复核 ③/proc/self/fd 身份扫描（捕获“连接已持有正式 inode、但路径已被改名/替换”的情形）。
   残余风险：复核与第一条写之间仍有极短窗口；但 SQLite 写入落在**连接已打开的 fd** 上，而 fd 层面的身份已由 ③ 检查，路径替换不会把写重定向到别的 inode。
   若调用方在调用前已开启事务（`conn.in_transaction`），复核不持有本函数获取的写锁（但仍在第一条写前执行）。
2. **/proc 不可用**（非 Linux、受限容器）：③ 失效（返回“未持有”），① ② 仍有效。不是失败关闭——这是有意的：/proc 缺失不代表主身份不确定。已文档化。
3. **设计取舍（E5）**：本进程若同时持有正式库的任何 fd（例如另一个只读连接），即便目标是独立库也一律拒绝（无法排除 fd 级别别名）。生产中 migrate 不应与正式库连接同进程运行；若有此需求会被拒绝。
4. **硬链接**：同一文件系统内的硬链接由 (st_dev, st_ino) 判别，已覆盖（C 组）。跨文件系统无法硬链接。**复制**（cp）是不同 inode、内容相同的独立文件 → 不被识别为正式库（这是正确的：写复制品不会改动正式库）。
5. **bind mount**：同一底层文件经 bind mount 暴露时，Linux 上 stat 返回相同 st_dev/st_ino，预期会被识别；但本环境无 root，无法构造 → **NOT VERIFIED**。overlayfs / 网络文件系统（NFS、FUSE）上 st_dev/st_ino 的稳定性 **NOT VERIFIED**。
6. **WAL/SHM**：检查的是 database_list 中每个文件名 + "-wal"/"-shm" 的身份。若 SQLite 编译/VFS 使用非默认 WAL 文件名，或调用方使用自定义 VFS，该层可能失效 **NOT VERIFIED**。正式库不存在、但残留旁路存在的情况不保护（正式主文件不存在 → 视为无需保护）。
7. **ATTACH**：检查发生在调用 migrate 时。迁移过程中如有其他代码在同一连接上 ATTACH 正式库，本修复不覆盖（迁移函数本身不执行 ATTACH）。
8. **正式路径常量**：仍是硬编码 `/workspace/quant-desk/db/desk.sqlite`；部署到其他路径时需要同步（未改动，超出范围）。
9. **测试替身**：所有验证均针对 tmp 中的合成“正式”替身（monkeypatch OFFICIAL_DESK_DB）。修复在运行时对**真实**正式路径只做 os.stat 元数据访问（修复前已有 exists()/resolve() 元数据访问）——已有测试在 tmp 库上调用 migrate 时会发生这种 stat，不是 open。修复代码对真实正式库的端到端行为 **NOT VERIFIED**（按约束不可验证）。
