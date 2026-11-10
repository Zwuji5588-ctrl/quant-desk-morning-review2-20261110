# DEF-H3 变更文件清单（相对 e04428e）

## 生产代码（隔离分支，未部署）
- `scripts/run_builder_gated.py`：新增 `hold_chain_status`；`hold_state` 恒为 HOLD；`gated()` 增加 1 行日志。

## 测试（新增）
- `tests/test_def_h3_hold_chain_fail_closed.py`

## 设计、证据与工具（`design/def_h3_20261110/`）
- 交付物：
  - DEF_H3_IMPLEMENTATION_REPORT.md
  - DEF_H3_TEST_MATRIX.md
  - DEF_H3_RED_RUN.log
  - DEF_H3_GREEN_RUN.log
  - DEF_H3_FULL_REGRESSION.log
  - DEF_H3_GATE_ER_ISOLATED_REHEARSAL.md
  - DEF_H3_BASELINE_COMPARISON.md
  - DEF_H3_ROLLBACK.md
  - DEF_H3_SECURITY_SCAN.md
  - DEF_H3_CHANGED_FILES.md
  - SHA256SUMS
- `tools/`：
  - h3_mutation_test.py
  - h3_gate_er_rehearsal.sh
  - h3_gate_er_check.py
  - h3_independent_rebuild.sh
  - h3_compare_runs.py
  - h3_security_scan.sh
- `logs/`：原始日志
  - 00 基线核对
  - 01 正式 HOLD 只读兼容探测
  - 02、03 第一版红灯、绿灯
  - 10、11 全量基线，第一版全量
  - 12 闸门子集
  - 13 逐项比较
  - 20、21 变异测试
  - 30 登记演练
  - 40、41 原始复现
  - 50 独立重建
  - 60 静态检查
  - 70、71 正式只读复核
  - 80 安全扫描
  - formal_db_dir_before.txt

## 没有改动
- 除新增 H3 测试文件外，`src/`、`config/`、`tests/` 下没有任何文件改动。
- `scripts/` 下只改了 `run_builder_gated.py` 这一个文件。
- `design/remediation_20261110/` 没有改动。
