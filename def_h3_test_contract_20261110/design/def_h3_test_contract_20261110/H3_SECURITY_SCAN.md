# 安全扫描（DEF-H3 测试契约工作包）

工具：gitleaks 8.30.1（/tmp/gitleaks/gitleaks）；扫描脚本 `tools/h3_security_scan.sh`（gitleaks 目录 + 可选 git 范围 + 敏感路径 + 内容正则 + SQLite 文件头 + 入口代码检查）。时间：2026-11-10 约 16:11 北京时间（UTC+8）。

## 1. 本地 worktree（logs/30_security_scan_worktree.txt）
- gitleaks dir：no leaks found（exit 0）；gitleaks git `aa5a98c..HEAD`（本包新增提交）：no leaks found（exit 0）。
- 内容正则（令牌/私钥/密钥赋值/助记词）：无命中。SQLite 文件头：无 SQLite 文件（正式 DB 不在 worktree 中）。
- 敏感路径命中均为仓库中**早已存在**的跟踪文件（行情快照 CSV、证据快照 JSON、`real_holdings/snapshot.json`，后者自 55d2885 起即在仓库中）。本包未新增、未修改它们，且**不上传**它们。
- 入口 `scripts/run_builder_gated.py`：绕过开关/argv 0 处；网络/子进程模块 0 处；`hold_state` 返回 RELEASED 0 处。

## 2. 待上传文件集（预扫描，logs/31_security_scan_upload_stage.txt）
范围：3 个新测试文件 + 辅助模块 + 2 个候选清单 + 本目录全部交付物 + 指令原文。
- gitleaks dir：no leaks found；敏感路径：无命中；内容正则：无命中；SQLite：无。
- `real_holdings` 字样只出现在扫描脚本与扫描日志的说明性文本中。

## 3. 上传后扫描
推送后从全新克隆再扫描一次（gitleaks dir + git、路径、正则、SQLite），结果见上传树中的 `upload_checks/`（不在本目录，以免自引用）。

## 4. 新增测试的数据安全性
- 不读取正式登记/HOLD/DB/.pth；只用 `git show` 读取提交中的代码文件（git 对象只读，GIT_DIR 只读使用）。
- 所有可写夹具在 pytest `tmp_path` 中，并断言其不在 `/workspace/quant-desk` 之下。
- 不含真实密钥、令牌、账户信息；候选清单只含代码文件 sha256 与提交 SHA。
