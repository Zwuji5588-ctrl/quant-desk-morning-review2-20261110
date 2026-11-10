# DEF-W1 总结：硬链接绕过正式数据库保护——隔离修复

* 分支 `sprint/def-w1-hardlink-protection-20261110`（基于 5c8b7eb，worktree /workspace/quant-desk-w1）。只改 `src/paper/account_isolation.py`（2da6a7f3… → 9875b561…）+ 新增 `tests/test_def_w1_hardlink_protection.py`（48 个测试）。
* 修复：以 (st_dev, st_ino) 文件身份比较 database_list 中**所有**磁盘数据库（main/temp/ATTACH）及其 -wal/-shm；保留路径比较；/proc/self/fd 身份扫描兜底 TOCTOU；持写锁后、首写前复核；身份不确定一律 OfficialDatabaseForbidden；无任何旁路开关。
* **核心验收：硬链接被拒绝**（C1/C1c/C2/C3/C4/C7/D2–D4/D5b，修复前全部红，修复后全部绿；拒绝前只执行 PRAGMA database_list，正式替身 SHA/逻辑/元数据/身份全部不变）。
* RED：25 failed / 23 passed（最终测试文件 + 修复前代码）。GREEN：48/48。
* 变异：20/20 杀死（第一轮 18/20，M11、M19 存活 → 新增 D1c/C1c/G8 后全部杀死，已披露）。
* 独立复建：修复前 BYPASS_REPRODUCED，修复后 REFUSED_NO_WRITE。
* 全量回归（同 3 项 deselect）：基线 788p/2f/3xf → 修复 834p/4f/3xf；无测试消失；新增 48 全过；变化仅 GBv2 F01、P2b PASSED→FAILED（预期行为变化，未修改）。
* GBv2：account_isolation.py 不属于 gate/ER/pin，门禁基线无影响。
* 正式环境：HEAD、20 文件、32 账本、3 个登记、porcelain、db/ 元数据、HOLD 全部不变；本轮未打开正式库。
* ⚠ **披露**：已有测试 test_sanitize_index_does_not_touch_official 在 t44ua1–t44ua3 的全量回归中以普通文件方式读取了正式 desk.sqlite 主文件（见 PRIOR_BREACH_DISCLOSURE.md）；本轮已排除并加守卫。
* 完成不代表部署、不代表 B 采用、不代表 H3 部署、不代表第三阶段验收、不解除 HOLD。$0。

## 交付物索引（第 8 节 12 项）
1 缺陷分析 01_DEFECT_ANALYSIS.md ｜ 2 修复前失败日志 02_RED_RUN.md + DEF_W1_RED_PREFIX.log ｜ 3 修复代码与 SHA256 03_FIX_CODE.md + fix_account_isolation.patch ｜ 4 矩阵与结果 04_TEST_MATRIX_AND_RESULTS.md ｜ 5 变异 05_MUTATION_RESULTS.md ｜ 6 独立复建 06_INDEPENDENT_REBUILD.md ｜ 7 全量回归与差异 DEF_W1_FULL_REGRESSION.log + 07_REGRESSION_DIFF.md ｜ 8 局限 08_LIMITATIONS.md ｜ 9 正式只读前后对比 09_FORMAL_READONLY_CHECK.md ｜ 10 安全扫描 10_SECURITY_SCAN.md ｜ 11/12 归档与全新 clone 校验 11_12_ARCHIVE_AND_FRESH_CLONE_VERIFY.md ｜ 另：GBV2_IMPACT.md、PRIOR_BREACH_DISCLOSURE.md、tools/、logs/、SHA256SUMS。
