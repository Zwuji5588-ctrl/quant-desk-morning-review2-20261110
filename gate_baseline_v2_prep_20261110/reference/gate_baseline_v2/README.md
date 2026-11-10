# Gate Baseline v2 —— 参考集成原型（REFERENCE ONLY，非生产代码）

* 这里的代码**不是**生产实现，也**不是**正式登记集成；生产代码（scripts/、src/）没有任何改动，也不会导入本目录。
* 只允许在临时目录 + 合成登记文件上运行：`verify_gate_baseline()` 会拒绝任何不在系统临时目录下的路径，也拒绝 `/workspace/quant-desk` 下的路径。
* 方案 B 仍是 **CANDIDATE**：原型只接受 status == "CANDIDATE"，遇到 "ADOPTED" 等其他状态一律失败关闭。
* 设计见 `design/gate_baseline_v2_prep_20261110/GATE_BASELINE_V2_INTEGRATION_DESIGN.md`，实现说明见 `GATE_BASELINE_V2_REFERENCE_IMPLEMENTATION.md`。
