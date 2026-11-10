# T44UA10 H01/G01 保持原样核对（只读；未迁移、未修改、未 skip、未 xfail）

## 1. v1 测试文件 SHA256（原测试保持不变）
| 文件 | aa5a98c（DEF-H3 批准提交） | 315f229（本轮基线） | 状态 |
|---|---|---|---|
| tests/test_morning1110_data_gates.py（H01，第 655 行） | ea6a54ee0a2a8b08d81c8082f3cc2faaeb772ae8ccefc765341d5d917a14b945 | ea6a54ee0a2a8b08d81c8082f3cc2faaeb772ae8ccefc765341d5d917a14b945 | 字节一致 |
| tests/test_morning1110_review2.py（G01，第 615 行） | 8f61aa805ecad6535be8dcd032c7c8684875820cee7d3d3991a67729022fcb10 | 8f61aa805ecad6535be8dcd032c7c8684875820cee7d3d3991a67729022fcb10 | 字节一致 |
两个文件最后修改提交分别为 43fcf5f、a927cea（都早于 DEF-H3）；两个测试函数内没有 skip/xfail。t44ua9 全量回归（dfc3ebe）中二者为 FAILED（预期，未变）。本轮未运行 pytest。

## 2. 9a4cb1d 原始冻结基线（v1）与各处对比（sha256 前 16 位）
| 文件 | 9a4cb1d（v1） | f4b7f32 | 315f229 | 正式 master 7c3e4b7 | 正式工作树 |
|---|---|---|---|---|---|
| scripts/continuity_gate.py | b7b16312f190e220 | 同 | 同 | 同 | 同 |
| scripts/run_builder_gated.py | c2594c584d079fb4 | **d342c4ad0184d54b** | d342c4ad0184d54b | 2ef2fdea7ff12728 | 2ef2fdea7ff12728 |
| src/paper/sched_data.py | 3f2dd946a93f4392 | 同 | 同 | b235fc46060945ae | b235fc46060945ae |
| src/paper/run_gate.py | 9ebafa2664942fac | 同 | 同 | 9089467acb15fd62 | 9089467acb15fd62 |
| src/paper/shadow_runner.py | 0cd51db2ad9feac8 | 同 | 同 | edb80d94fe345522 | edb80d94fe345522 |
| scripts/qd_ledger_guard.py（ER） | bc348adef399176b | 同 | 同 | 同 | 同 |
| scripts/ledger_perms.py（ER） | 5a13a07b7ffbf5e7 | 同 | 同 | 同 | 同 |
观察：9a4cb1d（wpV 分支，2026-11-06）不是正式 master 的祖先；正式 master 的 4 个门禁文件与 v1 不同（更早的谱系）。H01/G01 及 v1/v2 基线只存在于 sprint 分支，正式环境并未运行这两个测试。

## 3. DEF-H3 f4b7f32 修改内容
- f4b7f3215db3006862ffda3528246b4522a12a58（2026-11-10 13:46:48 UTC+8）“def-h3(fix): run_builder_gated.hold_state verifies the whole HOLD chain and is ALWAYS HOLD (no release path)”。
- 只改 scripts/run_builder_gated.py（+60/−5）：新增 hold_chain_status()（整链严格校验，只用于诊断）；hold_state() 永远返回 "HOLD"（删除“最新记录为 RELEASED 即放行”的路径）；main() 增加 OPERATOR_HOLD 日志行。方向为收紧、失败关闭。
- 该文件同时在 GATE_FILES 与 ER_FILES 中 → gate_code_hash 与 ER 哈希随之改变。

## 4. v2 候选测试与完整 SHA 白名单（候选、未采用）
- tests/test_h01_g01_v2_candidate.py（sha256 79171c54873cb7600b687051ce2e110f9acdaca5c4088eebb7fadd667bf0edc7）。
- tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json（dbbd0bbe…）：status = "CANDIDATE - NOT ADOPTED"；previous.commit = 9a4cb1db8b84df4bbb8f5a5bdd171b50e64e44c7；approved_commit = aa5a98c331fa413487ef0ff0f4fef736ded00564；approval_ref = U-05（批准的是隔离分支上的 DEF-H3 修复；作为 v2 基线采用仍待定）。
- 完整 SHA256 白名单：门禁文件 continuity_gate b7b16312…88869、run_builder_gated d342c4ad…047e5、sched_data 3f2dd946…a3cf0、run_gate 9ebafa26…2943c、shadow_runner 0cd51db2…0793d；ER 文件 qd_ledger_guard bc348ade…3eecb、ledger_perms 5a13a07b…fdff34、run_builder_gated、continuity_gate；gate_code_hash d6ae746257c1742c0a0137f67d219cc1f2ac7465319c40a9da416cabcdd704be。
- 以上白名单与 315f229 的实际文件 sha 一致（第 2 节）。A_approved_exceptions.candidate.json（86446b81…）与迁移计划 design/gate_baseline_v2_prep_20261110/H01_G01_V2_MIGRATION_PLAN.md（46e606b5…）保持不变。

## 5. gate/ER 重新登记所需条件（摘自 GATE_BASELINE_V2_INTEGRATION_DESIGN.md 第 2、3、6 节；本轮不执行）
1. 用户决定是否采用方案 B（D-1）；评审 schema 与固定锚点（v1 = 9a4cb1d、v2 = aa5a98c，v1→v2 只允许 run_builder_gated.py 变化）。
2. 在隔离副本中实现生产版核验器与登记脚本（含测试）。
3. 用户批准写入 v1、v2 两条正式基线记录。
4. **DEF-H3 正式部署获批**后，在正式 gate_registry / entry_restriction_registry 中按 v2 代码重新登记（gate_code_hash、file_sha256、er_code_hash 与工作树一致，整链严格校验）。
5. 闸门接入核验；H01/G01 按迁移计划处理（保留 v1 原测试与历史证据）；全量回归。
6. 任何异常失败关闭；“登记存在”本身不构成通过；回滚必须追加新版本。
附加约束（本轮发现）：若执行历史重写，v1/v2 固定锚点（9a4cb1d → 71cd134…、aa5a98c → c713677…）与 H01/G01 中的 `git show 9a4cb1d:` 都会失效；必须先确定以旧 SHA 还是新 SHA 作为锚点，并以经审核的对照表做版本化迁移。

## 6. 结论
H01/G01 原测试、v1 基线、DEF-H3 修改、v2 候选及白名单均保持原样；本轮未迁移、未修改任何测试，未采用 gate-baseline v2，未修改 DEF-H3。
