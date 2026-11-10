# H01 / G01 迁移到版本化契约的计划（建议，**未执行**）

## 1. 现状（本分支未改动）
- `tests/test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline`
- `tests/test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`
两者与 aa5a98c 字节一致、未跳过、未 xfail、未弱化；在 v2 代码上**仍然失败**（FULL_REGRESSION.log 中的 2 个失败）。测试 `test_v2c_original_test_untouched_and_still_a_strict_byte_freeze` 会在它们被改动、加 skip/xfail 或去掉 9a4cb1d 对比时变红。

## 2. 替代测试候选（`tests/test_h01_g01_v2_candidate.py`，30 项，全部通过）
| 指令第四节要求 | 测试 |
|---|---|
| v1 历史基线检查仍保留 | `test_h01_v2c_v1_historical_baseline_still_checked`（对 git 对象 9a4cb1d，而不是工作树） |
| v2 检查所有 gate 和 ER 文件 | `test_h01_v2c_branch_tree_matches_v2_for_all_gate_and_er_files`（被测分支 7 个文件复制进沙箱，经原型核验） |
| v1→v2 只有 run_builder_gated.py 变化 | `test_g01_v2c_v1_to_v2_only_run_builder_gated_changed` |
| 未批准文件变化失败 | `test_g01_v2c_unapproved_file_change_fails` ×7 |
| v2 文件被修改后即使重新登记也失败 | `test_g01_v2c_v2_file_modified_fails_even_if_reregistered` ×7 |
| 缺完整批准 SHA 失败 | `test_h01_v2c_missing_full_approved_sha_fails` ×4 |
| 错误 gate_code_hash / ER hash 失败 | `test_h01_v2c_wrong_gate_code_hash_fails`、`test_h01_v2c_wrong_er_hash_fails` |
| 错误版本号、跳号、重复版本失败 | `test_g01_v2c_version_errors_fail` ×3 |
| 退回 v1 必须生成新版本 | `test_g01_v2c_return_to_v1_requires_new_version_not_registry_revert` |
| 不能把原 H01/G01 改成恒通过 | `test_v2c_original_test_untouched_and_still_a_strict_byte_freeze` ×2 |
| B 清单未被改为 ADOPTED | `test_g01_v2c_candidate_manifest_unchanged_and_not_adopted` |

## 3. 迁移建议（每步需用户批准；本包不修改原测试）
1. 用户采用 B 后，先把正式基线登记（v1、v2）按集成设计写入（单独批准）。
2. 把 v2c 测试从“沙箱 + 合成登记”切换为“正式基线登记只读核验”（仍然不写）。
3. 原 H01/G01 的处置，二选一（用户决定）：
   - (a) 保留为**历史证据**：改为断言“9a4cb1d 中 5 个文件的 sha256 == 基线 v1 记录”（针对 git 对象，不针对工作树），从而在 v2 下通过且不削弱 v1 证据；需要修改原测试文件——须用户批准；
   - (b) 保持原样不动，但从默认回归集中移出到“历史冻结”集合；同样须用户批准。
   本包推荐 (a)，因为它保留了 v1 的逐字节证据，同时把“工作树必须等于什么”交给版本化契约。
4. 任何选择都不得改成恒通过、不得 skip/xfail 掩盖。
5. 迁移完成后的验收：v2c 全部通过；对 7 个文件的任意未批准改动、对登记的任意篡改，都至少有 1 项测试失败（可复用本包变异脚本）。
