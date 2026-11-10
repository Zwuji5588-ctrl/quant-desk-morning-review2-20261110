# 安全扫描

- 工作树（/workspace/quant-desk-wrap，2026-11-10 20:08 UTC+8）：gitleaks dir 无泄漏；gitleaks git 6b60384..HEAD 无泄漏；
  敏感路径命中的只是行情 CSV 快照与已有报告（仓库原有，不进入归档）；内容正则无命中；
  account_isolation.py 无开关 / 网络读取（logs/50_security_scan_worktree.log）。
- 持仓数值扫描：本目录 0 处（遮盖记录见 02_SCRUB_REPORT.md）；整个工作树中的剩余位置见 02。
- 上传树（上传前）与新 clone（上传后）的扫描结果、逐文件 SHA256 比对：见归档根目录 `upload_checks/`（在本目录 SHA256SUMS 生成之后进行，所以不在本目录中）。
