# 修复设计与逐文件 SHA256
分支 `sprint/def-w1-r2-hardening-20261110`（自 544b8bf），工作树 `/workspace/quant-desk-w1r2`；生产代码最终版本 266ebe3（代码与 414762a 相同；6364620 只加工具/日志）。

## 逐文件 SHA256（544b8bf → 最终）
| 文件 | 544b8bf | 最终 |
|---|---|---|
| src/paper/account_isolation.py | 9875b561d99b79c7fbcf0bb3145f7a51af4bf213fc7a387eace69a391844afa5 | 36169208dd546f9163bb49e076927601b70ee8ee34040185af015c6b00a960b4 |
| src/common/path_isolation.py | 828b504bfc9608db376fe47938a954961c83f9e2b161efeabb34e5bf374538ce | 2095809fb5e0fb5632ccb3653289674bb5b57266792e52212335fffe7649f63d |
| tests/test_def_w1_r2_hardening.py | （新） | dd80d445827094fefc78048273d0844d13ce9d933d02fc078ed0c817b1819427 |
| tests/test_def_w1_r2_snapshot_metadata.py | （新） | cf64375a8e6bdae1e2fb0e5d96b54f8f4b9c185f8dda6368a761bedc967e0060 |
| tests/w1r2_content_guard.py | （新） | 608ebed290532c7ab73866ccc605fbc61693c04b41806fde146e5bf27def3744 |
| tests/test_path_isolation.py | bc7c518c243796bff9b7258482b68c99650d1b6b77680d3069c963ab0c37e618 | df03ef64da02d37b8d73bc35a931bb9ac6e9b4424f358512beee28a4ea668d20 |
| tests/test_def_w1_hardlink_protection.py | 3cf5d45b904ca742ebf70b75c078753cda2d9242e40332cec65283d9c0581de8 | d7e007d7691545b28ce3935e2f9d4e7822c5255913fb43cf4f67d8a0a1ca3801 |
| tests/test_wpr_wpo_synthetic_db.py | aa2bd50f7a7cc7f416a336d7fee770609f5df48d51379d16a8aa7ac98b2c62ef | 84242eba9aa8331cd97b669c4e87d48bc6e8522aa374bbb6ec939ae96a4c2b5c |

补丁：`fix_src.patch`（src 全部改动）。无环境变量、参数、开关或旁路（S1 静态测试 + 安全扫描确认）。

## 设计
1. **身份钉住**：模块导入时 `pin_official_identity()` 记录正式主库及 -wal/-shm 的 (st_dev, st_ino)；之后每次观察到的正式身份也加入 `_OBSERVED_OFFICIAL`（只增不减）。被保护身份 = 当前 ∪ 已钉住。→ 修复 B（替换后旧 inode 仍被识别）、A2、C2/C3/C6/C7。
2. **正式缺失失败关闭**：正式文件不存在但其目录存在（或目录 stat 失败）→ 无法证明连接文件不是正式库 → 拒绝；`is_official_desk_db` 同样返回 True。只有“文件和目录都不存在”（未安装）才放行。→ 修复 A1/A4、N6。
3. **未知硬链接拒绝**：数据库文件或其 -wal/-shm 的 st_nlink > 1 → 拒绝（无法区分正式别名与无害多链接）。→ B1、C4、N1、N5。
4. **fd 扫描失败关闭**：listdir(/proc/self/fd) → 对每个数字 fd `os.fstat`（EBADF=已关闭，跳过；其他错误或非数字条目 → 拒绝）→ 再次 listdir，两次必须一致；否则指数退避重试最多 40 次后拒绝；listdir 出错 → 拒绝。扫描目标含已钉住身份。→ D1–D5、A3。
5. **已有事务拒绝（首选方案）**：`refuse_official_db(conn)` 之后立刻 `if conn.in_transaction: raise OfficialDatabaseForbidden`；迁移只在自己的 `BEGIN IMMEDIATE` 下执行，锁内复核保留。→ E1–E3。
6. **ATTACH**：对 `PRAGMA database_list` 每个有文件的库逐一执行以上检查。
7. **snapshot_official 只取元数据**（见 07）。

## E5 策略（保留）
进程内只要持有正式库（或其 sidecar）的 fd，任何连接的迁移都被拒绝（fd 身份扫描）。迁移应在独立进程中运行；没有旁路；`/proc` 不可用时不返回“无正式 fd”而是拒绝（D7 证明 E5 在 fd 扫描不可用时仍失败关闭）。测试：W1 `test_E5_documented_fail_closed_when_process_holds_official_open`、R2 D1/D2/D7。

## 无法保证（不夸大）
- 进程启动**之前**正式库已被 rename 走且旧名删除、canonical 处已放入新库、别名 nlink=1、没有钉住 → 无法检测（无任何持久记录可比）。
- 进程启动前 WAL/SHM 被删除或替换且未钉住 → 同上。
- 合法替换后 inode 复用可能导致误拒（失败关闭方向）。
- bind mount / 不同挂载命名空间：未验证。
