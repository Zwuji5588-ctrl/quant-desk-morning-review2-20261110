# DEF-W1 缺陷分析：硬链接绕过正式数据库保护

## 1. 现象（GBv2 准备轮发现，`tests/test_wpr_wpo_synthetic_db.py::test_wprwpo_F01_FINDING_hardlink_alias_is_not_refused`）
对“正式 desk.sqlite”（合成替身）建立硬链接 `alias.sqlite`，用 `sqlite3.connect(alias)` 打开后调用
`migrate_account_isolation(conn)`：**没有拒绝，迁移成功写入**，正式替身文件 SHA256 改变。

## 2. 根因（基线 5c8b7eb，`src/paper/account_isolation.py` sha256 2da6a7f3…4b18）
* `connection_db_path(conn)`：取 `PRAGMA database_list` 中 **main** 行的文件名并 `Path.resolve()`。
* `is_official_desk_db(path)`：仅当 `OFFICIAL_DESK_DB.exists()` 且 **resolve 后路径字符串相等** 时返回 True。
* 硬链接是同一 inode 的另一个目录项，`resolve()` 只展开符号链接与 `..`，**不会**把硬链接映射到原路径
  → 路径比较判定“不是正式库”。
* 其他同类缺口（修复前同样存在，本轮一并处理）：
  1. 只检查 main 行，`ATTACH` 的正式库（或其硬链接）完全不检查（GBv2 P2b 记录的是“附加后因无 paper_accounts 被阻断”，属于偶然安全）。
  2. 不检查 `-wal` / `-shm` 旁路文件身份：独立主文件配一个指向正式 `-wal` 的硬链接，写入会进入正式 WAL。
  3. 失败开放：`resolve()` / `exists()` 抛 OSError 时返回 False（视为“不是正式库”）；`PRAGMA database_list` 失败时异常类型不是 OfficialDatabaseForbidden。
  4. TOCTOU：只在迁移入口检查一次；预检后、`BEGIN IMMEDIATE` 前路径被替换时无复核。连接打开后原路径被改名/替换时，database_list 指向的新文件已不是连接真正持有的 inode。

## 3. 影响范围
* `migrate_account_isolation` / `inspect_account_isolation` / `refuse_official_db` / `is_official_desk_db`。
* 仓库内调用方：仅 `src/paper/account_isolation.py` 自身与测试（test_wpo_account_isolation、test_wpr_multiacct_partial_stress、test_wpr_wpo_synthetic_db）；`src/`、`scripts/` 中无其他导入方。
* 不是 GBv2 gate/ER 注册文件（gate_registry / entry_restriction_registry / GBv2 参考实现与 pin 中均无 `account_isolation`，grep 计数 0）。

## 4. 修复思路
以 **文件身份 (st_dev, st_ino)** 为准，对连接上 SQLite 报告的**每一个**磁盘数据库（main / 磁盘 temp / ATTACH）比较：
路径（resolve，保留原检查）+ 主文件身份 + `-wal`/`-shm` 旁路身份；`/proc/self/fd` 身份扫描兜底 TOCTOU；
`BEGIN IMMEDIATE` 之后、第一条写之前复核；任何身份不确定一律 `OfficialDatabaseForbidden`（失败关闭）。
详见 03_FIX_CODE.md。
