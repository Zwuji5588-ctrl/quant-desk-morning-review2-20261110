# 对 Gate Baseline v2（GBv2）的影响（单独报告）

* 本修复只改 `src/paper/account_isolation.py`。该文件**不在** gate_registry / entry_restriction_registry 中（grep 计数 0），也不在 GBv2 参考实现、H01/G01 v2 候选或其 JSON pin 中 → **对门禁基线（v1 pin、v2 候选 pin、正式基线）无影响**；未改动 gate/ER 文件，无需生成未来版本候选。
* B 的候选状态、v1/v2 pin、正式基线、gate/ER 注册表：均未改动。
* GBv2 测试在修复后的结果（来自 DEF_W1_FULL_REGRESSION.log）：
  * tests/test_gbv2_reference_prototype.py：结果与基线逐项相同。
  * tests/test_h01_g01_v2_candidate.py：结果与基线逐项相同。
  * tests/test_wpr_wpo_synthetic_db.py：17 个中 15 个不变；**F01（硬链接不被拒绝的缺口记录）与 P2b（:memory: 主库 ATTACH 正式库期望 IsolationMigrationBlocked）由 PASSED 变为 FAILED**——这是修复带来的预期行为变化（硬链接与 ATTACH 现在都被明确拒绝为 OfficialDatabaseForbidden）。按指令**未修改**这两个测试。
  * GBv2 的 P5（拒绝前只执行 `PRAGMA database_list`）与 S1（`refuse_official_db(conn)` 是 migrate 的第一条语句）仍通过——修复刻意保持了这两个契约。
* **需要决策**：是否在 GBv2 后续版本中把 F01 改写为“硬链接被拒绝”、把 P2b 的期望改为 OfficialDatabaseForbidden（作为未来版本候选；本轮不改）。
