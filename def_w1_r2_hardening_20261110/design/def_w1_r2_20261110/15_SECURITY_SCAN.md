# 安全扫描
- 工作树交付目录 + git 范围 544b8bf..HEAD：`logs/40_security_scan_worktree.log` —— gitleaks dir/git 均 no leaks；无 SQLite 文件；内容正则无命中；敏感路径命中仅 `07_SNAPSHOT_OFFICIAL_CALLERS.md`（文件名含 snapshot，说明文档）；real_holdings 仅出现在扫描脚本与扫描日志本身。
- 上传树上传前 / fresh clone 上传后扫描：见 `upload_checks/pre_upload_scan.txt`（归档内）与 `16_ARCHIVE_AND_FRESH_CLONE_VERIFY.md`。
- 保护代码检查：account_isolation.py 无 os.environ / getenv / argv / force / bypass / allow_official；无网络/子进程模块。
