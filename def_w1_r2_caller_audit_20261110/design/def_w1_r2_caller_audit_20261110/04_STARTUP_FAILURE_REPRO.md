# 启动身份核验失败被吞掉——复现与修复
## 问题（dc00bb1 已确认）
`pin_official_identity()` 在模块导入时调用；`_official_identities()` 抛出 OfficialDatabaseForbidden 时被 `except: pass` 吞掉，不留任何记录。之后正式文件恢复可读，进程照常迁移；启动时没能记录的原正式 inode 不受保护。

## 复现方式（真实模块初始化路径）
- `tests/ca_startup_harness.py`（pytest 用，每场景全新子进程）：meta-path finder 提供 account_isolation.py 的真实源码，只把 OFFICIAL_DESK_DB 字面量指向 tmp 合成替身（断言恰好一处）；模块体与导入时 pin 原样执行。
- 失败由内核在合成替身上产生：chmod 000（EACCES）、自环符号链接（ELOOP）、父路径为普通文件（ENOTDIR）、替身为目录（非普通文件）、文件缺失而目录存在、-wal 为自环符号链接；仅 EIO 用限定于替身路径的 os.stat 包装模拟（无法在无硬件故障时产生）。
- 恢复后第一步攻击：对原正式 inode 建硬链接别名 → 删除 canonical → 在 canonical 处新建无关库（别名 nlink=1）→ 迁移别名。
- 独立脚本 `tools/ca_startup_independent_repro.py`：不同实现（SourceFileLoader 子类经正常 PathFinder），入口是生产启动链 `from paper.engine import PaperEngine`，真实 EACCES，然后 PaperEngine(别名) / PaperEngine(独立库)；不调用任何修复 helper。

## 修复前（dc00bb1）结果
- pytest 红测：`logs/05_red_new_tests_on_dc00bb1_code.log` 9 failed / 43 passed（失败：S1×7、S2、S5；通过的 S3/S4 为“保持正常语义”的测试，caller/availability/E4 测试刻画的是未改动的调用方行为，在 dc00bb1 上同样通过）。
- EACCES 场景：恢复后别名（原正式 inode）**被迁移**（写入原正式 inode）；独立库、重新 pin、设置环境变量、reload、重新导入后均继续迁移。
- 独立复现（`logs/31_startup_independent_dc00bb1.*`）：PaperEngine(别名) 构造成功、隔离迁移写入原正式 inode；PaperEngine(独立库) 构造成功。

## 修复（仅 src/paper/account_isolation.py；9 → 7e79b372…）
- 进程级、只增不减的启动失败锁存 `_StartupIdentityLatch`（__slots__，无 clear/reset/remove，属性不可重新赋值），对象存放在 `sys` 模块属性上：importlib.reload 与删除 sys.modules 后重新导入都复用同一锁存。
- `pin_official_identity()` 不再吞掉失败：记录 (kind, suffix, detail)。分类：`permission_denied`（EACCES/EPERM）、`io_error`（EIO）、`identity_uncertain`（其他 OSError、正式文件或 sidecar 不是普通文件）、`official_missing_directory_present`（文件 ENOENT 而目录存在或目录无法核验）。**真正未安装（文件与目录均 ENOENT）不记录**。
- `refuse_official_db` 第一步检查锁存 → 在任何 SQL（包括 PRAGMA database_list）之前拒绝；`is_official_desk_db` 在锁存时返回 True；所有迁移入口（含 ensure_paper_account）因此失败关闭。
- 新增只读 `startup_identity_failures()`（返回元组）。无环境变量、参数或开关；重新调用 pin 只能追加记录。
- 正常启动：身份被记录（S3：恢复后别名被拒绝），不锁存。

## 修复后结果
- pytest：`logs/06_green_tip.log` 206 passed；S1×7 场景中恢复后攻击、独立库、重新 pin、环境变量、reload、重新导入**全部拒绝**，0 条 SQL、total_changes 0、库不变。
- 独立复现（`logs/31_startup_independent_6784543.*`）：PaperEngine(别名)、PaperEngine(独立库) 均被拒绝，未进行隔离迁移；**但**两者的逻辑 dump 仍改变——这是 PaperEngine.__init__ 在隔离迁移之前运行 migrate_paper_idempotency 的写入（调用方层面问题 CA-1，见 11_RISK_LIST.md）。

## 无法保证
- 同一进程内故意改写私有解释器状态（如删除 sys 上的锁存属性）不在威胁模型内——此类代码同样可以替换本模块。
- 启动时正式库“未安装”、之后才出现的正式库：之后的第一次检查才会记录身份；若在第一次检查前即被别名+替换，无法检测（S4 场景中的攻击结果作为记录保存，不断言）。
