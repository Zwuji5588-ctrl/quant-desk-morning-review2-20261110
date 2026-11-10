# 安全扫描（Gate Baseline v2 集成准备工作包）

工具：gitleaks 8.30.1；`tools/gbv2_security_scan.sh`（gitleaks 目录 + git 范围 + 敏感路径 + 内容正则 + SQLite 文件头 + 入口代码检查）。时间：2026-11-10 约 16:45 北京时间（UTC+8）。

## 1. 本地 worktree（logs/30_security_scan_worktree.txt）
- gitleaks dir：no leaks found（exit 0）；gitleaks git `61b014b..HEAD`（本包全部提交）：no leaks found（exit 0）。
- 内容正则：无命中。SQLite 文件头：**无 SQLite 文件**（合成库只在 pytest tmp 中生成，未提交）。
- 敏感路径命中只有仓库中早已存在的跟踪文件（行情快照 CSV、证据快照 JSON、`real_holdings/snapshot.json`）；本包未新增/修改它们，也**不上传**。
- 入口 `scripts/run_builder_gated.py`（未改动）：绕过开关 0、网络/子进程模块 0、`hold_state` 返回 RELEASED 0。
- `logs/20_invariants.txt`：本包新增文件名中无 .sqlite/.db/-wal/-shm；新增文件中无 SQLite 文件头。

## 2. 待上传文件集预扫描（logs/31_security_scan_upload_stage.txt）
范围：`reference/gate_baseline_v2/`、4 个新测试/辅助文件、本目录、指令原文。gitleaks：no leaks；敏感路径：无命中；正则：无命中；SQLite：无。

## 3. 上传前（上传树）与上传后（全新克隆）扫描
见归档分支 `upload_checks/pre_upload_scan.txt` 与本地 `/workspace/gate_baseline_v2_prep/upload/post_upload_verify.txt`（不放在本目录，避免自引用）。

## 4. 数据安全设计
- 合成 SQLite 由代码在 `tmp_path` 中生成；autouse 守卫拦截任何解析到 `/workspace/quant-desk/` 的 `sqlite3.connect`。
- 参考原型拒绝任何不在系统临时目录或位于正式工作区的路径。
- 不读取正式登记、HOLD、DB、.pth；读取提交内容只用只读 `git show`。
