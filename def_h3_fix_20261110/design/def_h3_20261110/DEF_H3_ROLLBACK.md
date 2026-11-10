# DEF-H3 回滚说明

本包没有部署到正式环境，正式系统没有需要回滚的内容。下面说明隔离分支和将来可能的部署如何回滚。

## 1. 隔离分支回滚
- 分支 `sprint/def-h3-fail-closed-20261110` 是独立 worktree（`/workspace/quant-desk-def-h3`），不影响任何其他分支。
- 放弃修复：删除这个 worktree 和分支即可（需要用户确认；本包没有执行删除）。`e04428e` 及之前的提交都不受影响。
- 只回退代码、保留测试：`git revert <修复提交>`。H3 测试会重新变红，这正是预期结果。

## 2. 将来正式部署后的回滚（需要用户批准，本包未执行）
已在临时副本中演练，见 DEF_H3_GATE_ER_ISOLATED_REHEARSAL.md 中的 S6a 和 S6b。

1. 恢复旧的 `scripts/run_builder_gated.py`。只恢复代码时，最新登记仍是新 hash，**入口会失败关闭**（全部 WAITING_DATA，不成交）。
2. 用原有脚本 `phase3j_register_gate.py` 和 `phase3k_register_er.py` 追加一条“恢复登记”（append-only，不改写历史），门禁才会重新识别旧代码。
3. 风险提示：回滚后 DEF-H3 重新出现，即“追加一行 RELEASED 就能放行”。回滚前应确认正式 HOLD 文件仍为合法的单条 HOLD 链（当前 `4a2a2ddb…`，`hold_chain_status = VALID_HOLD`）。

## 3. 不需要数据迁移
- 修复不改 HOLD 文件格式，也不改登记格式。
- 正式 HOLD 文件在新校验器下是 `VALID_HOLD`（只读兼容探测，见 `logs/01_formal_hold_readonly_compat_probe.log`），读取前后 sha256 和 mtime 不变。
- 回滚不需要改动任何数据文件。
