# 04 三个脚本：修改前后 SHA256 与设计

| 文件 | 修改前（8ff85d2） | 修改后（dfc3ebe，b0b0805 起未再变） |
|---|---|---|
| scripts/init_desk.py | 7c20fbfa77e23bbb3379868d58f47db70a7e608cb41a261b0e540ff4ce15e33e | c9ed736ae6319557ca6944dfd96933c3e0dbc978496a75fc69869e9d2998095a |
| scripts/paper_smoke.py | 505976d490b4c39daec361b755aa682dd2bd5b8a281c48b009825c992974e824 | 00827bf1c5022563baec5a5fbba24bb89121e62e8d30ea2af5be302ef4915266 |
| scripts/validate_paper_engine.py | 3bd537759140fd25bc0ef02014e4ec2f1fb18116ceed4227ed9e7fa66eec7e15 | 9d918521105e93752738b3492ef161c69df0b737c1228924d6f781289d7c15ea |
| tests/test_t44ua9_scripts_sim_db.py（新增） | — | e1d48a7a5b56bff6199077d6503aaad011caefdb78f1810da9e248884bd65254 |

只改了这三个脚本与一个新测试文件；src/ 下任何文件未改（`git diff --stat 8ff85d2 dfc3ebe` 见 07）。

## 共同设计（三个脚本相同的代码块）
- 必须给 `--sim-db PATH`；缺少或为空 → stderr "refusing: --sim-db PATH is required … no default database and no fallback"，退出码 2。
  **没有默认库、没有回退**，不假设 research.sqlite / paper_sim.sqlite 存在。
- 路径必须是**新文件**：父目录必须存在；拒绝正式 db 目录 /workspace/quant-desk/db 与仓库 PATHS["db"] 目录内的任何路径；
  目标或其 -wal/-shm/-journal 已存在 → 拒绝；以 `目标名.` 开头的旧伴随文件已存在 → 拒绝；
  `is_official_desk_db()`（只 stat、失败关闭）对目标或父目录判定为正式库 → 拒绝。
- 原子构建：先在同目录临时文件 `.<名>.tmp-<pid>-<hex>` 上完成全部写入 → refuse_official_db 复核 → wal_checkpoint(TRUNCATE) + journal_mode=DELETE
  → `os.link` 到目标名（不覆盖已有文件）；任何异常都删除已链接文件并清除临时文件 → **没有部分写入**。
- init_desk：init_db(tmp) + seed_paper_accounts（配置中的 US/crypto 资金，即两个 10,000 空仓账户）。**不调用 seed_real_holdings、不导出 snapshot.json、不写任何持仓**，
  不在正式库上建表或迁移。
- paper_smoke：同样的冒烟步骤，PaperEngine("us", db_path=临时库)。
- validate_paper_engine：reset_paper(db_path) 显式路径；报告写在模拟库旁 `<sim-db>.paper_engine_validation.json` / `_summary.json`（O_EXCL，已存在则拒绝），
  不再写仓库 reports/；保留嵌套 pytest 子进程；返回退出码而不是抛出。
- 正式 DB 路径、正式数据：未改、未迁移。
