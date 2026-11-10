# DEF-H3 安全扫描

## 1. 本地分支扫描（上传前）

原始输出见 `logs/80_security_scan_local.log`，由 `tools/h3_security_scan.sh` 生成。时间 2026-11-10T05:57:04Z，即北京时间 13:57。

扫描对象：commit 05beded 中的 `design/def_h3_20261110/`、`tests/test_def_h3_hold_chain_fail_closed.py`、`scripts/run_builder_gated.py`，用 git archive 导出到临时目录扫描。

| 检查 | 结果 |
|---|---|
| gitleaks 8.30.1 目录扫描 | no leaks found（exit 0） |
| gitleaks git 扫描，提交范围 `e04428e..HEAD`（本包全部提交） | no leaks found（exit 0） |
| 敏感路径（sqlite / db / wal / shm / real_holdings / snapshot / .env / pem / key / credential / secret） | 无命中 |
| 内容正则（GitHub、AWS 令牌，私钥头，api_key、secret、password、mnemonic 赋值） | 无命中 |
| SQLite 文件（按文件头判断） | 无 |
| `real_holdings` 字样 | 只出现在扫描脚本自己的路径正则里 |
| 入口代码：绕过开关或 argv | 0 处 |
| 入口代码：网络或子进程模块 | 0 处 |
| `hold_state()` 中 `return "RELEASED"` | 0 处 |

结论：没有发现疑似真实凭证或敏感资产信息，没有触发停止条件。

## 2. 代码安全审查要点

- 新代码不写任何文件（`hold_chain_status` 只调用 `read_bytes`，以及只读的 `failstop.chain_verify`），不访问网络，不启动子进程。
- 没有新增命令行参数或环境变量；`hold_state()` 没有参数。
- 异常一律映射为 `INVALID:error` 加 HOLD，不会把解析失败解释为 RELEASED。
- bandit 1.9.4 对修复后的 `run_builder_gated.py`：0 个问题（`logs/60_static_check.log`）。

## 3. 上传前后扫描

上传到私有仓库孤儿分支时，在上传树和全新 clone 上各再扫描一次，结果记录在归档分支的 `upload_checks/` 中，并写入本地 `/workspace/def_h3/upload/` 下的上传后核验日志。
