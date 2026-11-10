# t44ua6 总结：DEF-W1 R2 生产调用路径审计 + 启动身份失败关闭补强
- 基线 dc00bb1（R2 分支 tip 50950c4 的父提交；归档 cdab7ef 的快照）。新分支 sprint/def-w1-r2-caller-audit-20261110。
- 修复（仅 account_isolation.py）：启动身份核验失败不再被吞掉 → 进程级只增不减锁存，之后所有迁移在任何 SQL 前失败关闭；区分 EACCES/EIO/不确定/文件缺失而目录存在；未安装语义保留。
- 调用路径审计：8 个直接调用点 + 启动路径；发现调用方层面高风险问题 CA-1（幂等迁移在隔离检查前写入正式库）、CA-2（作业/Builder 的 init_db 在正式库上必然失败）、CA-3（幂等迁移提交调用方事务，绕过 R2 事务规则）——仅提出修复，未改其他生产文件。
- 测试：新增 56 项（全部通过）；红测 9 failed（dc00bb1）；变异 26/26；全量 934 passed / 2 failed（h01/g01 既有）/ 3 xfailed，逐项：+56、无删除、无变化。
- 16 线程压力：0 拒绝、0 误拒，最大约 0.9 s。守卫零事件。正式环境前后一致。
- 完成 ≠ 部署 / Gate Baseline v2 采用 / DEF-H3 部署 / 第三阶段验收 / 解除 HOLD / Builder 运行授权。$0。

## 逐文件 SHA256（dc00bb1 → tip）
| 文件 | dc00bb1 | tip |
|---|---|---|
| src/paper/account_isolation.py | 36169208dd546f9163bb49e076927601b70ee8ee34040185af015c6b00a960b4 | 7e79b372ca3aec518bd33c8ac09d11c0d760ce6e535638a86b2e73e766babb81 |
| src/common/path_isolation.py | 2095809fb5e0fb5632ccb3653289674bb5b57266792e52212335fffe7649f63d | 2095809fb5e0fb5632ccb3653289674bb5b57266792e52212335fffe7649f63d |
| tests/ca_startup_harness.py | （新） | 984bcda27f9500f9704309178a68240f7b2e38a50db198666be95a291b511066 |
| tests/test_def_w1_r2_ca_startup.py | （新） | 70348c957a481ad356ae04ca6144f8543c104ee48729973e1af6b6558eb03332 |
| tests/test_def_w1_r2_ca_callers.py | （新） | 42a1a6af59d9a3cf17e935d1285f7e51825e2beffeae77facc5f4f82270ec6b2 |
| tests/test_def_w1_r2_ca_availability.py | （新） | dc69548ac7396df16f4f3bd53472bf8a48ef3e3d6de926a79ff15ac008f86c04 |
| tests/test_def_w1_r2_ca_e4_contract.py | （新） | c7987f46dc3a20e5ab05dc2865ebd65325cbe6ad80f9d21e7d51fb44ffc09ec5 |
