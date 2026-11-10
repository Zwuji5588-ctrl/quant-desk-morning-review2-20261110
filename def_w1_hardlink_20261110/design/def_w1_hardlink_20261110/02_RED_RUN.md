# 修复前失败日志（测试先行）

* 测试先行提交：fa23a06 → a33c329（Row 工厂与生产 get_conn 一致）→ 7ea016c（迁移表名更正）；此时生产代码与 5c8b7eb 完全相同（`git diff 5c8b7eb 7ea016c -- src` 为空）。
* 修复后又补了测试（bdc487d：C6b 的竞态触发点改到预检之后；0301e3f：D1c/C1c/G8）。为保证“最终测试文件在修复前代码上为红”，RED 运行使用 `git archive 7ea016c` + 覆盖最终测试文件 `0301e3f:tests/test_def_w1_hardlink_protection.py`。
* 日志：`DEF_W1_RED_PREFIX.log`（= logs/02_red_prefix.log，原始未过滤输出）。W1 审计守卫开启，守卫事件日志为空。
* 结果：**25 failed, 23 passed**（48 个）。失败的 25 个正是硬链接/ATTACH/WAL 旁路/TOCTOU/失败关闭/锁内复核相关用例；通过的 23 个是修复前已正确的护栏（见 04 矩阵）。
* 核心验收项 `test_C1_CORE_hardlink_alias_refused` 修复前 FAILED（未拒绝），修复后 PASSED。
