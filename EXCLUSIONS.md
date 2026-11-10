# EXCLUSIONS — archive/phase4-forward-sim-prep-20261110

以下内容**有意未上传**，逐项说明原因（无静默遗漏）。

| 项目 | 原因 | 替代/核验方式 |
|---|---|---|
| 来源 sprint 分支的 git 历史（所有提交对象） | 本地历史未改写，早期提交含 real_holdings/snapshot.json 与嵌套归档 | 远程为 orphan 文件快照；tip 通过 bundle list-heads + 补丁核验 |
| 原始交付包 ZIP 文件本身（phase3_6_pack_20261110.zip） | 内容已完整解压上传；避免嵌套归档/重复二进制；原件不得改动 | `verification/original_zip_sha256.txt` 记录 sha256 |
| real_holdings/（目录与 snapshot.json） | 真实账户敏感快照，安全要求禁止 | 不在任何包或导出中；bundle 对象扫描确认无 real_holdings 路径的 blob/tree 对象（仅根树条目名引用，内容对象不在 bundle 内） |
| db/desk.sqlite 及 -wal/-shm、任何 .sqlite/.db | 正式数据库，禁止上传 | 只上传 mode=ro 复核的计数与 sha256 文本 |
| 私钥/助记词/API Secret/验证码/账户凭证 | 禁止；本项目从未获取 | gitleaks + 正则扫描 0 真实命中 |
| 交付包中另一分支的阶段目录与 bundle（见 verification/post_extraction_verify.txt 的 ABSENT_ON_THIS_BRANCH 行） | 按用户要求三分支拆分 | 已上传到 `archive/phase5-phase6-deliverables-20261110` |

## 已上传但需说明的文件（经人工判断保留）

- `*/wp37_desk_readonly_detail_1.txt`（若在本分支）：正式 desk.sqlite 的 mode=ro 表行计数，含一行 `real_holdings: 5`，**只是行数，无任何持仓内容**；保留以支持正式只读复核证据。
- 扫描命中的 `助记词/私钥/密钥/验证码/密码/passphrase/api-secret/mnemonic/real_holdings` 均为：禁令文本、runbook/检查清单条目、真实交易阻断守卫中的环境变量名/HTTP 头名正则（src/live/real_trade_guard.py）、sparse-checkout 排除 real_holdings 的脚本与日志。逐条见 verification/pre_upload_sensitive_scan.txt。
- `03_security_scan/secret_scan.txt` 的路径名含 secret：是扫描报告本身，不是密钥。

## 不确定而排除的文件

无。所有候选文件都已判定为可上传或明确排除（上表）。
