# 修复代码与逐文件 SHA256

分支 `sprint/def-w1-hardlink-protection-20261110`（基于 5c8b7eb，独立 worktree `/workspace/quant-desk-w1`）。
**只修改了一个生产文件**：`src/paper/account_isolation.py`（且只改保护相关函数 + migrate 中一行复核）。正式 worktree 未改。

| 文件 | 修复前 sha256（5c8b7eb） | 修复后 sha256（tip） |
|---|---|---|
| src/paper/account_isolation.py | 2da6a7f3935e8de84a54d155cebaa42f5715f7fee0e35ba0b78f4e24c4d43b18 | 9875b561d99b79c7fbcf0bb3145f7a51af4bf213fc7a387eace69a391844afa5 |
| tests/test_def_w1_hardlink_protection.py（新增） | — | 3cf5d45b904ca742ebf70b75c078753cda2d9242e40332cec65283d9c0581de8 |

完整 diff：`fix_account_isolation.patch`（+143 / −8）。

## 改动要点
1. `import os`。
2. `_file_identity(path)`：`os.stat` → `(st_dev, st_ino)`（跟随符号链接）。
3. `_official_identities()`：正式主文件与 `-wal`/`-shm` 的身份；**不存在 → None**（无需保护），**其他 OSError → OfficialDatabaseForbidden**（失败关闭）。
4. `_connection_db_files(conn)`：`PRAGMA database_list` 的所有有文件名的行（main、磁盘 temp、ATTACH）；该 PRAGMA 失败 → OfficialDatabaseForbidden。
5. `refuse_official_db(conn)`：对每个文件：stat 失败 → 拒绝；resolve 路径相等 **或** (st_dev, st_ino) 相等 → 拒绝；该文件的 `-wal`/`-shm` 与正式 `-wal`/`-shm` 身份相等 → 拒绝（旁路 stat 失败且非“不存在” → 拒绝）；最后 `/proc/self/fd` 扫描：本进程持有正式 inode（主/旁路）的任何 fd → 拒绝。**拒绝前只执行一条 SQL（PRAGMA database_list）**，其余全部是文件系统元数据。
6. `is_official_desk_db(path)`：路径相等或身份相等 → True；正式库不存在 / 候选路径不存在 → False；其余不确定（正式身份不确定、resolve 失败、候选 stat 失败）→ **True**（失败关闭）。
7. `migrate_account_isolation`：第一条语句仍是 `refuse_official_db(conn)`（未改）；在 `try:` 内、`_migrate_accounts_table`（第一条写）之前**再次** `refuse_official_db(conn)`——此时若由本函数开启事务则已持有 `BEGIN IMMEDIATE` 写锁；复核抛错走原有 rollback 分支后重新抛出。
8. **没有**任何环境变量 / 参数 / 开关可允许迁移正式库（H1 静态检查：无 `os.environ`/`getenv`；签名仅 `conn`）；无 catch-and-continue；原有路径检查保留（未弱化）。
9. `connection_db_path` 保持原样（兼容；保护逻辑不再依赖它）。
