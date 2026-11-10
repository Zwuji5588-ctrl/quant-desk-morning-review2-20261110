# ⚠ 先前轮次约束违反披露：已有测试以普通文件方式读取了正式 desk.sqlite

**发现时间**：本轮（t44ua4）开工审计时，2026-11-10 约 09:2x UTC（北京时间 17:2x）。

**事实**：已有测试 `tests/test_path_isolation.py::test_sanitize_index_does_not_touch_official`（非本人编写，早于本系列任务）
调用 `common.path_isolation.snapshot_official()`，后者默认对 `official_root()/db/desk.sqlite`
（OFFICIAL_ROOT=/workspace/quant-desk）执行 `Path.read_bytes()` 计算 SHA256；该测试调用两次。
即：以只读方式 `open()` 并读取正式 desk.sqlite **主文件**的全部字节（不是 SQLite 连接；该代码不访问 -wal/-shm）。

**影响到的先前运行**（按保留的日志；每次运行读取 2 次）：

| 开始时间 UTC（北京时间） | 轮次 | 运行 |
|---|---|---|
| 05:47:43（13:47） | t44ua1 DEF-H3 修复 | 全量基线 e04428e、全量修复 f4b7f32（并行） |
| 05:52:02（13:52） | t44ua1 | gate-guard 子集基线/修复 + DEF_H3_FULL_REGRESSION |
| 08:06:07（16:06） | t44ua2 H3 测试契约 | 全量基线 aa5a98c |
| 08:07:58（16:07） | t44ua2 | H3_FULL_REGRESSION |
| 08:33:25（16:33） | t44ua3 GBv2 准备 | 全量基线 61b014b |
| 08:38:38（16:38） | t44ua3 | FULL_REGRESSION |

另有若干被覆盖日志的重跑（t44ua2、t44ua3 各 1–2 次）同样执行了该测试；精确次数 **NOT VERIFIED**。
这违反了 t44ua2 起明确的“不得打开正式 desk.sqlite，包括只读打开”约束；当时未发现，此前报告也未披露。

**可证据化的范围**：正式 db/ 目录的 size 与 mtime 在各轮前后记录中未变（本轮开工记录与收尾记录一致：desk.sqlite 1458176 B，mtime 04:09:05Z；-wal 0 B；-shm 32768 B）。
读取不改变内容；atime 未记录 → 访问时间影响 **NOT VERIFIED**。该代码路径无写操作。

**本轮处置**：
1. 所有 pytest 在审计钩子守卫（tools/w1_guard_sitecustomize.py，经 PYTHONPATH 加载）下运行：任何指向 /workspace/quant-desk/db/ 的 open / sqlite3.connect / os.link / rename / remove / truncate / copyfile 在系统调用**之前**被拒绝并记录。
2. 单独复现探针（logs/01_probe_formal_db_reader.log + logs/guard_events_probe.log）：该测试在守卫下 FAILED，守卫记录 `BLOCKED event=open path='/workspace/quant-desk/db/desk.sqlite'` —— 证明它确实会打开正式库，且本轮没有真正打开。
3. 依第 9 节“发现需要打开正式数据库才能完成验证 → 立即停止相关测试并报告”，该测试在基线与修复全量回归中**均**被 deselect（3 项 deselect，两边一致）。
4. 未修改该测试或 snapshot_official（不在本轮允许修改范围内）。建议后续单独立项：让 snapshot_official 对正式库只取 stat 元数据，或在测试中注入合成 OFFICIAL_ROOT —— **需要决策**。

守卫的一个误报（如实记录）：logs/guard_events_mutations.log 中有 6 条 `os.remove` 被拦截，对象是 pytest 清理旧 tmp 目录时删除
`test_path_isolation.py::test_refuse_symlink_to_official` 创建的**符号链接** `escape_db -> /workspace/quant-desk/db/desk.sqlite`。
删除符号链接不会触及目标文件；守卫按 realpath 判断因此误拦。残留的 3 个符号链接随后已用 shell `rm` 删除（仅删除链接本身）。
