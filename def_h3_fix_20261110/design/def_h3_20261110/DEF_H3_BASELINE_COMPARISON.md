# DEF-H3 测试基线比较报告（第六节）

所有 pytest 都通过 `scripts/phase3_archive_pytest.sh` 在 `git archive <rev>` 临时副本中运行，结束后删除副本。命令、开始和结束时间、时长、退出码由 run_logged 记录在每份日志头尾。逐项比较由 `tools/h3_compare_runs.py` 完成，结果见 `logs/13_baseline_per_test_comparison.txt`。

## 1. 全量 `pytest tests`

| | 基线 e04428e（`logs/10_full_baseline_e04428e.log`） | 修复后 4fc8781（`DEF_H3_FULL_REGRESSION.log`） |
|---|---|---|
| passed | 393 | 474（393 − 2 + 83 新增） |
| failed | 0 | **2** |
| xfailed | 3 | 3（同一组 3 项：DEF-H1/H2 的 x01–x03） |
| deselected | 2 | 2（相同） |
| 退出码 | 0 | 1 |

逐项比较：

- 基线中有、修复后没有的测试：**0**（没有删除，也没有改名）。
- 新增测试：83 项，全部在 H3 新文件内，全部 PASSED。
- 同一测试结果改变的有 2 项，逐项说明如下：
  1. `tests/test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline`：PASSED → FAILED。
  2. `tests/test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`：PASSED → FAILED。
  - 原因：两项都断言 `scripts/run_builder_gated.py` 与 commit 9a4cb1d **字节完全相同**，是早晨数据闸门和 review2 工作包的“登记闸门文件冻结”守卫。H3 修复必须修改这个文件，所以这两项必然失败。
  - 处理：按指令，这是其他工作包的契约测试，**没有改写，也没有 skip**，作为冲突上报（待用户决定：放宽为“只允许经过登记的变更”，或改为对比新的批准基线）。
- xfail 集合与基线完全相同（3 对 3）。
- `git diff e04428e..4fc8781 -- tests`：除新增 H3 测试文件外，**没有任何原有测试文件改动**。没有新增 skip 或 xfail，没有降低断言。

## 2. 闸门、ER、HOLD、DSR 防护子集

子集包括：

- test_iss0006_classify
- test_j2_builder_isolation_refuse
- test_wps_builder_run_guard
- test_wpt_builder_result_propagation
- test_wpu_builder_crash_recovery
- test_path_isolation
- test_morning1110_data_gates（含 h02：DSR 0.95 未降低）
- test_morning1110_review2（含 g02：新代码不碰 HOLD 或正式路径）
- test_morning1110_review3（含 brief_facts HOLD 链校验）
- test_phase3_acceptance_defects

结果：基线 222 passed、3 xfailed，退出码 0；修复后 220 passed、2 failed（同样是上面两项）、3 xfailed，退出码 1。其余全部相同。DSR 0.95 守卫（h02）通过。

## 3. 两项按规则未运行的原有 pytest 测试

- `tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused`
- `tests/test_wpo_account_isolation.py::test_wpo_official_db_refused`

这两项以 `mode=ro` 打开正式 `/workspace/quant-desk/db/desk.sqlite`，而指令第九节规定“测试需要访问正式数据库”时必须停止。处理方式：

- 基线和修复后都用相同的 `--deselect` 排除，比较口径一致；
- 没有修改或删除这两项测试；
- 两项都与 `run_builder_gated.py` 无关（测的是账户隔离迁移拒绝正式库）。

## 4. 原有 phase3j / phase3k 脚本式闸门测试（未运行）与语义冲突

`scripts/phase3j_gate_tests.py`、`scripts/phase3k_tests.py`、`scripts/e2e_sim.py`、`scripts/phase3k_rerun_3j.py` 都不是 pytest，都通过 `phase3f_run_tests.fresh()` 把**正式** `/workspace/quant-desk/db/desk.sqlite` 和正式数据复制进临时副本。`phase3k_tests.py` 的 K13 还会对正式账本做拒绝写入的探测。按停止条件，**没有运行**这些脚本。

静态分析（读源码）得出的预期影响：

| 用例 | 依赖 | 新语义下的预期 |
|---|---|---|
| phase3k K12_gated_entry_still_works_when_released（期望 8 笔成交） | 在副本中用 `chain_append` 写入**完整重算、形式合法**的 RELEASED | **失败**：入口恒为 HOLD，0 成交 |
| e2e_sim 中 release=True 的正向场景（如 S15_HOLD_released_in_copy_only，期望 10 PROCESSED、8 笔成交） | 同上 | **失败** |
| phase3k_rerun_3j 重跑的 phase3j 正向用例（如 T01 正常补成交） | 同上 | **失败** |
| K11、S14 等 release=False 的 HOLD 阻断用例 | HOLD | 仍通过（HOLD 阻断） |
| K02–K10 绕过、篡改、哈希不匹配类用例 | 与 HOLD 无关，或本来就是阻断 | 预期不变；修复后需要先在副本中重新登记，演练流程见 DEF_H3_GATE_ER_ISOLATED_REHEARSAL.md |

这些“放行后应成交”的正向对照，本质上就是“本地写一条合法 RELEASED 即可放行”的旧契约，正是本包按指令禁止的路径。它们与新安全语义**直接冲突**，属于 HOLD 放行契约测试。按指令，**没有修改它们**，在此上报。H1/H2 离线检查点实施前，它们无法在不削弱安全语义的情况下恢复通过。需要用户决定处理方式，例如改为“未授权 RELEASED 必须阻断”的负向用例，或等 H1/H2 完成后再改。

## 5. 新增测试统计

- 20 个测试函数，参数化后 83 个测试项，46 条 assert 语句，1 个 pytest.raises。
- 红灯（未修复入口）：67 failed、16 passed，退出码 1。16 个通过项都是修复前本来就是 HOLD 的场景、源码检查或测试替身自检。
- 绿灯：83 passed，退出码 0。
- 变异测试：24 个变异全部杀死。

## 6. 独立验证

- 原始 H3 复现（`design/remediation_20261110/repro/test_repro_phase3_current_behavior.py`，断言的是**缺陷行为**）：
  - 基线：4 passed（缺陷存在）；
  - 修复后：test_cur_h1、h2、h3 在 `m.hold_state() == "RELEASED"` 这一断言处失败（实际为 HOLD），即缺陷不再复现；
  - `missing_or_corrupt` 一项通过。
  - 日志：`logs/40`、`logs/41`。
- 全新临时目录重建（`tools/h3_independent_rebuild.sh`，日志 `logs/50_independent_fresh_rebuild.log`）：
  - git archive 4fc8781 到全新目录，删除全部登记文件（剩余 0 个）；
  - H3 测试 83 passed，退出码 0；
  - 原始复现：h1、h2、h3 失败（缺陷消失）；
  - 用原有脚本从零生成新的合成登记和 HOLD 链，再追加一条形式合法的 RELEASED（`chain_verify` 返回 ok=True、records=2），门禁 RECOGNIZED，但 `hold_chain_status = VALID_RELEASED_UNCONFIRMED`，`hold_state() = HOLD`，执行器 0 次，full 写窗口未打开；
  - 没有复用之前任何运行产生的登记文件。
- 测试没有调用正式 Builder，没有修改正式文件，没有写入真实交易接口（见 `logs/70`、`logs/71`，以及 DEF_H3_IMPLEMENTATION_REPORT 第 8 节）。

## 7. 静态检查（`logs/60_static_check.log`）

- 工具：ruff 0.17.4、pyflakes 4.1.0、bandit 1.9.4，装在 /tmp 下的独立 venv。
- `py_compile`：基线和修复后都 OK。
- pyflakes：基线和修复后都是 0 个问题。
- bandit：`run_builder_gated.py` 基线和修复后都是 0 个问题。
- ruff：`run_builder_gated.py` 基线 7 项、修复后 6 项，都是原有的 import 排序、shebang、宽泛 except 等风格问题，**没有新增问题**；新增的宽泛 except 是有意的失败关闭，带 `noqa: BLE001`。测试文件有 5 项风格提示（未使用的解包变量、多余的 noqa），不影响行为。
