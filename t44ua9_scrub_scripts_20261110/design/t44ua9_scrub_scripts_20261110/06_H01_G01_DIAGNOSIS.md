# 06 H01 / G01 根因诊断（只读：未修复、未删除、未 skip、未 xfail）

## 1. 测试具体断言
- H01 `tests/test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline`（第 655 行，来自 31325b8）
- G01 `tests/test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`（第 615 行，来自 ced8829）
- 两者完全相同：对 5 个文件
  scripts/continuity_gate.py、scripts/run_builder_gated.py、src/paper/sched_data.py、src/paper/run_gate.py、src/paper/shadow_runner.py，
  断言工作树字节 == `git show 9a4cb1d:<文件>` 的字节（严格字节冻结；9a4cb1d = wpV "docs(wpv): fill markdown git identifiers"，2026-11-06）。

## 2. 当前失败原因
- 5 个文件中只有 **scripts/run_builder_gated.py** 不同；其余 4 个字节一致。
- 失败信息：`AssertionError: scripts/run_builder_gated.py … At index 2313 diff: b'_' != b'd'`（`logs/full_tip_dfc3ebe.log`）。
- 该文件 sha256 前缀：9a4cb1d = c2594c58…；f4b7f32 = HEAD(dfc3ebe) = d342c4ad…（本轮未改该文件）；正式 master 7c3e4b7 = 2ef2fdea…（9a4cb1d 不是正式 master 的祖先）。

## 3. 与历史基线的差异
- 引入提交：**f4b7f32**（2026-11-10 13:46:48 UTC+8）"def-h3(fix): run_builder_gated.hold_state verifies the whole HOLD chain and is ALWAYS HOLD (no release path)"，+60/−5。
- 内容：新增 hold_chain_status()（严格校验 HOLD 登记链，仅用于诊断）；hold_state() 由“最新记录为 RELEASED 则放行”改为**永远返回 HOLD**；
  main() 增加一行 OPERATOR_HOLD 日志。f4b7f32 之后该文件再无改动。
- 在 DEF-H3 基线 e04428e 上 H01/G01 为 PASSED（design/def_h3_20261110/logs/10_full_baseline_e04428e.log），f4b7f32 之后变为 FAILED。

## 4. 是否由已批准的后续代码变化造成
- 是由 DEF-H3 修复（在隔离分支 sprint/def-h3-fail-closed-20261110 上按 DEF-H3 授权实施）造成；该改动包含在 def-h3、def-w1*、gate-baseline-v2-prep、wrap-up、t44ua9 分支中，**不在正式 master**。
- 当时已作为冲突上报（design/def_h3_20261110/DEF_H3_BASELINE_COMPARISON.md 第 20–23 行、DEF_H3_IMPLEMENTATION_REPORT.md 第 137 行），
  按指令“没有改写，也没有 skip”，待用户决定。DEF-H3 **未被正式部署/采纳**，因此“已批准实施（隔离分支）”但“未批准为新基线”。

## 5. 是否属于真实安全缺陷
- **不是安全缺陷。** 差异方向是收紧：去掉了唯一的放行路径（RELEASED → 放行），入口永远 HOLD、失败关闭。
  失败表示“登记的门禁代码与冻结基线不一致”这一守卫正常起作用——它检测到了一次真实的、未经基线登记的门禁代码变化。
- 但有一个连带后果需要记录：run_builder_gated.py 同时在 GATE_FILES 和 ER_FILES 中，其改动会改变 gate_code_hash 与 ER 哈希；
  若将来部署，必须走 gate/ER 重新登记流程，本轮未触碰任何登记。

## 6. 是否适合未来版本化迁移
- 适合，且已有候选：gate-baseline-v2-prep 分支的 tests/test_h01_g01_v2_candidate.py（88276e7，候选、**未采用**，本轮全量回归中全部 PASSED），
  以及 h3-test-contract 的 A/B 契约测试。迁移方式应与 t44ua8 的 p1f13 一致：v1 历史基线保留、v2 只批准 run_builder_gated.py 的完整 sha、其他文件继续严格冻结。
- 前提：用户批准 DEF-H3 变更为新基线，并同时完成 gate/ER 重新登记。本轮不做。
- 注意：若执行 03 的历史重写，`git show 9a4cb1d:` 中的 SHA 会改变，迁移必须同时处理旧→新 SHA 对照。

## 7. 如迁移，必须保留的旧测试证据与安全目的
- 保留原 H01/G01 文件与函数（字节不变）及其 9a4cb1d v1 冻结意义；保留 e04428e 上 PASSED、f4b7f32 后 FAILED 的日志。
- 保留安全目的：任何门禁/ER 文件（continuity_gate、run_builder_gated、sched_data、run_gate、shadow_runner，及 v2 扩展的 qd_ledger_guard、ledger_perms）
  未经登记的变化必须失败；缺少完整批准 sha、sha 不匹配、未知文件、版本跳跃/重复、通过“回退登记”来回到 v1 均失败关闭；不得改成恒通过。
- 记录断言方向：v2 中 run_builder_gated.py 的批准内容是“永远 HOLD”，不得接受任何恢复放行路径的版本。
