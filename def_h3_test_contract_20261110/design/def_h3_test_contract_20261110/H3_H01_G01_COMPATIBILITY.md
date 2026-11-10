# H01 / G01 与 DEF-H3 修复的兼容方案（A / B 两个候选，**均未采用，待用户选择**）

分支 `sprint/def-h3-test-contract-20261110`（基于 aa5a98c，仅测试改动）。时间：2026-11-10 北京时间（UTC+8）。

## 1. 冲突本身
- `tests/test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline` 与
  `tests/test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`
  要求 5 个已登记门禁文件与冻结基线 `9a4cb1d` 逐字节一致。
- DEF-H3 修复（f4b7f32，经 U-05 批准）改了其中的 `scripts/run_builder_gated.py`
  （c2594c58…6756 → d342c4ad…7e5），因此这两个测试在 aa5a98c 上失败。这是**预期冲突**，不是回归。
- 本包**没有修改、删除、跳过或 xfail** 这两个测试，两者在本分支上仍然失败（与 aa5a98c 完全一致）。

## 2. 方案 A：保留冻结测试 + 新增“经批准的精确例外”测试
文件：`tests/test_h3_contract_A_approved_exception.py`（37 项），清单 `tests/fixtures_h3_contract/A_approved_exceptions.candidate.json`（status = `CANDIDATE - NOT ADOPTED`）。
- 非例外的已登记门禁文件必须与 9a4cb1d 逐字节一致；
- 例外清单只有一项：`scripts/run_builder_gated.py`，approved_commit = aa5a98c331fa413487ef0ff0f4fef736ded00564（40 位完整），fix_commit f4b7f32…，from_sha256 c2594c58…，sha256 d342c4ad…，approval_ref U-05；
- 路径必须是显式文件，必须属于已登记门禁文件：`scripts/*`、`scripts/`、`…py*`、`../`、非门禁文件全部拒绝；
- 批准提交中的文件 sha256 == 清单 sha256 == 工作树 sha256；
- 隔离副本中的 gate_code_hash、gate_lock.file_sha256、ER hash 必须与登记链最新记录一致，且登记链整链 `chain_verify` 通过、记录数一致；
- 任何异常 → 失败关闭；只凭“登记存在”不能通过（例外文件被改后即使重新登记也失败）。
- 原 H01/G01 若将来仍保留为硬性测试，则在 A 下会**持续失败**；A 的落地需要用户决定如何对待 H01/G01（例如由用户批准把它们标记为“已被例外清单覆盖的历史冻结”）。本包不做此改动。

## 3. 方案 B：版本化 gate-baseline 契约（v2），原测试作为 v1 历史冻结证据
文件：`tests/test_h3_contract_B_gate_baseline_v2.py`（34 项），清单 `tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json`（status = `CANDIDATE - NOT ADOPTED`）。
- version = 2，previous = {version 1, commit 9a4cb1d…（完整 40 位）}，版本号必须严格 +1；
- 必须**逐个列出全部 5 个**已登记门禁文件（不多不少），以及 ER 文件 4 个，均给出 sha256；
- approved_commit aa5a98c…（完整 40 位）；批准提交中的每个文件 == 清单 == 工作树；
- 清单 gate_code_hash（d6ae7462…04be）必须等于按文件重算的值；
- 隔离副本中登记的 gate/ER 哈希必须与之一致；失败关闭；只凭登记存在不能通过；
- 测试还确认 v1→v2 只有 `run_builder_gated.py` 一个文件不同。
- H01/G01 原文件保持不动，作为 v1 冻结的历史证据；同样会继续失败，落地方式也需用户决定。

## 4. 六类情形覆盖（两方案都在 tmp 隔离副本中，用临时登记）

| 情形 | A 测试 | B 测试 | 期望 |
|---|---|---|---|
| 1 未授权代码变化 | case1（例外文件被改且重新登记：1；非例外门禁文件：4） | case1 ×7（5 个门禁 + 2 个 ER 文件，即使重新登记） | 失败 |
| 2 用户批准的精确变化 | case2 | case2 | 通过 |
| 3 变化未登记 | case3 | case3 | 失败 |
| 4 登记哈希不匹配 | case4a gate / 4b ER / 4c gate_lock file_sha | case4a / 4b | 失败 |
| 5 登记缺失或损坏 | case5 ×7（缺失、空、尾行损坏、篡改链、无 lock 等） | case5 ×6 | 失败关闭 |
| 6 回滚但未登记恢复 | case6；case6b：登记恢复后仍失败，直到例外清单修订 | case6；case6b：需要新基线版本，只登记恢复不够 | 失败 |

另有清单严格性：A 13 项、B 11 项（通配符、短 SHA、内容哈希不符、缺 approval_ref、重复路径、版本号跳号等）。

## 5. 红灯证据（H3_TEST_RED_RUN.log）
- R1 修复前入口（e04428e 的 run_builder_gated.py 覆盖）：A/B 两个“工作树符合清单”测试均失败；
- R3 对非白名单门禁文件 continuity_gate.py 做一行未授权改动：A/B 两个符合性测试均失败（其余 137 项通过）。

## 6. 尚待决定（不由本包决定）
- **D-1：选择 A 或 B（或都不选）——待用户决定。** 本包不选择、不合并 A/B。
- D-2：选定后 H01/G01 原测试的处置方式（保持失败 / 用户批准后标注为历史冻结证据）——待用户决定。
- D-3：是否在正式登记中写入相应的新登记（本包**没有**写任何正式登记）——待用户决定。
