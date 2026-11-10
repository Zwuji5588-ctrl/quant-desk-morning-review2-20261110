# 安全扫描与 gitleaks

工具：`tools/w1_security_scan.sh`（gitleaks 8.30.1 目录扫描 + 可选 git 提交范围扫描、敏感路径、内容正则、按文件头识别 SQLite、保护代码中的开关/网络模块检查）。
* 上传前：对上传树（含本目录、src/paper/account_isolation.py、新测试）扫描，输出 `upload_checks/pre_upload_scan.txt`（在归档分支中）；另对 `git 5c8b7eb..tip` 提交范围做 gitleaks。
* 上传后：对全新 clone 再扫描一次（结果见本地 post_upload_verify.txt，并在最终报告中给出）。
* 期望：gitleaks 无泄露；无 .sqlite/.db/-wal/-shm；无 SQLite 文件头；保护代码中开关读取 0 处、网络/子进程模块 0 处。
本目录在提交前的扫描结果：gitleaks dir / git range 均 “no leaks found”；敏感路径无命中；无 SQLite 文件；account_isolation.py 中 os.environ/getenv/argv/force/bypass/allow_official 0 处，网络/子进程模块 0 处。
