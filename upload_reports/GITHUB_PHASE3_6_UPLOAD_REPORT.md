# GITHUB_PHASE3_6_UPLOAD_REPORT

仓库：Zwuji5588-ctrl/quant-desk-morning-review2-20261110（私有；推送前后 gh api：private=true，visibility=private）
执行：2026-11-10 约 12:45–13:00（Asia/Shanghai，UTC+8），gh CLI，账号 Zwuji5588-ctrl。
性质：**仅归档**。不是修复、验收或上线授权。未修改代码与测试结果；未合并任何分支；未解除 HOLD；未启动正式 Builder 或前瞻模拟；无真实交易；未推送 quant-desk 仓库；正式 HEAD 7c3e4b7 未动；$0。

## 1. 三个新远程分支（orphan，只含文件）

| 归档分支 | 第 1 个提交（内容） | 来源分支 → 来源 tip |
|---|---|---|
| archive/phase3-acceptance-20261110 | 432cf7d9cedce1baba5741f9155cb83dd12f8a7b | sprint/morning-20261110-phase3-acceptance → 3b715fe7f9f3c1939c38b0c9a75fef2151188fd9 |
| archive/phase4-forward-sim-prep-20261110 | 44373f2b302e06047d8c6d8450691bca3cfdb9fc | sprint/phase4-forward-sim-prep → 6ca412546f2981203323d6e367927a91dc122859 |
| archive/phase5-phase6-deliverables-20261110 | 6dbd931036438a38d9aac35b7506949c9b8a60b7 | sprint/phase5-strategy-review → 2d4c19d5dd8895a3173df8a23b713db695516e1f；sprint/phase6-live-readiness → 14b86f61a379ce206af84d82b2e2f6b445cbd230 |

第 2 个提交（每个分支）加入 upload_reports/ 并更正 MANIFEST 时区标注，最终 tip 见本地版本本报告末尾与回报。
既有分支 archive/morning-review2-20261110 保持 02eded9308f6cd4cadded4f1eb4458885f4fa5cb（默认分支，未删除、未覆盖）。

## 2. 布局
- 每个分支根目录：MANIFEST.md（映射与核验方法）、EXCLUSIONS.md、FILE_LIST.txt、ARCHIVE_SHA256SUMS、verification/、plans/phase3-phase6/（总计划，三个分支都有）、upload_reports/。
- phase3：phase3_pack/（ZIP 完整解压，原结构）+ source_branch_export/。
- phase4：phase3_6_pack_20261110/（phase4 + 共享）+ source_branch_export_phase4/。
- phase5/6：phase3_6_pack_20261110/（phase5、phase6 + 共享）+ phase5/source_branch_export/ 与 phase6/source_branch_export/ 分开，各自独立 bundle，历史不混合。

## 3. 安全扫描
- 上传前：stage 目录 gitleaks dir（3 个分支均 no leaks found）；路径扫描（real_holdings、sqlite/db、wal/shm、pem/key、id_rsa、.env、snapshot.json、zip、credential/secret 等）0 个真实敏感文件，唯一命中为扫描报告文件名 03_security_scan/secret_scan.txt；正则（私钥头、ghp_/gho_/github_pat_/sk-/AKIA/xox、api secret、password=、mnemonic、助记词、私钥、密钥、验证码、密码、口令、真实持仓、身份证、银行卡、real_holdings）命中全部人工判定为禁令文本、runbook/检查清单、阻断守卫中的环境变量/请求头名、排除 real_holdings 的 sparse-checkout 脚本与日志；以及 wp37 只读表行计数“real_holdings: 5”（只有数字）。
- bundle 对象扫描：8 个 bundle（包内 4 个 + 本次重新导出 4 个）对象清单（rev-list --objects 3a079d7..tip）中无 real_holdings/sqlite/zip/bundle/密钥路径的 blob；全部 blob 内容 gitleaks no leaks found。根树对象中有 real_holdings 条目名引用，但其 tree/blob 对象不在 bundle 内。
- 上传后：fresh clone 三个分支重跑同一组扫描，结果与上传前一致（no leaks found）。

## 4. 核验结果（round1，fresh clone）
- phase3：212 文件；ARCHIVE_SHA256SUMS 211/211 OK；包内 SHA256SUMS 101/101 OK。
- phase4：80 文件；79/79 OK；包内 36 OK，62 条按阶段在 phase5-phase6 分支。
- phase5/6：167 文件；166/166 OK；包内 76 OK，22 条在 phase4 分支。
- phase3_6 包 98 条原始条目：每条至少在一个分支上核验 OK（共享部分 00_plan、01、03、02_git/bundle_verify.txt 两个分支各一份，故 36 + 76 > 98）。
- HEAD = ls-remote；工作树干净；来源 tip 出现在 MANIFEST、提交说明与 bundle list-heads。

## 5. 排除（原因见各分支 EXCLUSIONS.md）
来源 sprint 分支 git 历史；原 ZIP 本体（已解压，sha256 记录）；real_holdings/；desk.sqlite 及 WAL/SHM；任何凭证。无“不确定而排除”的文件。

## 6. 未解决事项
- bundle 是 thin pack，需要基点 3a079d7 才能 unbundle；仓库内不含基点历史（安全原因），因此 GitHub 上只能核对 list-heads 与补丁，完整重放需本地含 3a079d7 的仓库。
- 第 1 版 MANIFEST 时区标注错误（UTC 时间标成 Asia/Shanghai），已在第 2 个提交更正；第 1 个提交保留原样（不改写历史）。
- 提交作者邮箱为 Zwuji5588-ctrl@users.noreply.github.com，与既有分支的 281553763+…noreply 形式不同（均为 GitHub noreply，不含真实邮箱）。
