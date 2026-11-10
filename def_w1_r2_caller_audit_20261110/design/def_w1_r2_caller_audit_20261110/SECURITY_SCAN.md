# 安全扫描
- 交付目录 + git 范围 dc00bb1..HEAD：`logs/50_security_scan_worktree.log` —— gitleaks dir / git 均无泄漏；敏感路径无命中；内容正则无命中；无 SQLite 文件。
- 上传前扫描：归档内 `upload_checks/pre_upload_scan.txt`；上传后 fresh clone 扫描：`15_ARCHIVE_AND_FRESH_CLONE_VERIFY.md` / `logs/60_post_upload_verify.txt`（上传后加入本地分支）。
