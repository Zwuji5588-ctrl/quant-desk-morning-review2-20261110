# T44UA10 Git 历史重写完整性审计（只读；只复核 t44ua9 独立镜像；未再运行 filter-repo；不含持仓数值）

对象：原共享仓库 /workspace/quant-desk/.git（只读 rev-list / ls-tree / show）与 t44ua9 独立镜像 /workspace/t44ua9/history_mirror/quant-desk-mirror.git（filter-repo 已于 t44ua9 运行；本轮只读其 commit-map / ref-map 与对象）。

## 1. 完整旧 SHA → 新 SHA 对照表

- 完整表：`T44UA10_COMMIT_MAP_FULL.tsv`（202 行，受 SHA256SUMS 保护）。列：old_sha、new_sha（均为 40 位）、提交时间（UTC）、树中变化路径数、被删除路径数、提交信息是否被改写、作为哪些 ref 的 tip。
- 202/202 个提交全部换 SHA（根提交 55d2885 即改变，之后全部级联）。作者/提交者/时间戳 202/202 不变。
- 每个提交树的变化路径数分布：0 个路径 1 个提交（只因父提交变化而换 SHA）；5 个路径 43；6 个 1；7 个 4；8 个 1；9 个 1；12 个 12；13 个 136；14 个 3。
- 树内容变化只发生在以下路径（按受影响提交数）：README.md 200、RULES.md 200、real_holdings/snapshot.json 200（删除）、reports/PHASE1_STATUS.json 200、src/common/db.py 191、docs/ARCHITECTURE.md 153、wpE2E 副本 db.py 152、6 个 bundle/tarball 140–158（删除）、design/def_w1_ca1_ca3_20261110/14_…md 11、design/def_w1_ca13_wrapup_20261110/tools/redact_holdings.py 1（删除）。**其他任何路径（包括全部 gate / ER 文件、测试、ledger、登记文件）在 202 个提交中内容均未改变。**
- **发现：提交信息被改写 8 个**（05ff22b、4fc8781、6f69ce2、734cadd、7d9fb0b、b816720、d0a0f09、f5d8b3c）。filter-repo 默认把提交信息中的旧缩写 SHA 替换为新 SHA（例如 “stop at 7c3e4b7” → “stop at 40fdba3”）。这与“不得修改任何 SHA 引用”的要求冲突：若将来正式重写，应使用 `--preserve-commit-hashes` 保持提交信息原样，并以对照表说明。另有 2 个日期子串（20261104、20261105）被 filter-repo 误认为缩写 SHA，原样保留。

## 2. 31 个 ref 的指向变化与树差异（重写前 → 重写后）

| ref | 旧 tip | 新 tip | tip 树中变化路径数 |
|---|---|---|---|
| master | 7c3e4b7 | 40fdba3 | 12 |
| sprint/def-h3-fail-closed-20261110 | aa5a98c | c713677 | 13 |
| sprint/def-h3-test-contract-20261110 | 61b014b | 1419aa6 | 13 |
| sprint/def-w1-ca1-ca3-remediation-20261110 | 6b60384 | b950732 | 14 |
| sprint/def-w1-ca13-wrapup-20261110 | 8ff85d2 | e5de5c3 | 13 |
| sprint/def-w1-hardlink-protection-20261110 | 544b8bf | ddf6b62 | 13 |
| sprint/def-w1-r2-caller-audit-20261110 | a4887d2 | 450da81 | 13 |
| sprint/def-w1-r2-hardening-20261110 | 50950c4 | 8a44a4c | 13 |
| sprint/gate-baseline-v2-prep-20261110 | 5c8b7eb | 9bcbc22 | 13 |
| sprint/morning-20261110-data-gates | c194df0 | 852db61 | 13 |
| sprint/morning-20261110-phase3-acceptance | 3b715fe | 3cdf587 | 13 |
| sprint/morning-20261110-review3-hardening | 3a079d7 | b35f34c | 13 |
| sprint/phase4-forward-sim-prep | 6ca4125 | 272b5ff | 13 |
| sprint/phase5-strategy-review | 2d4c19d | 9146bfb | 13 |
| sprint/phase6-live-readiness | 14b86f6 | e986b6e | 13 |
| sprint/remediation-design-20261110 | e04428e | 07dd58a | 13 |
| sprint/t44ua9-scrub-scripts-20261110 | dfc3ebe | 9bc3f90 | 0 |
| sprint/wpF-I | 650930c | aea07e9 | 12 |
| sprint/wpJ-hardening | f882104 | 78b4304 | 12 |
| sprint/wpK-idempotency | f16c7a8 | 2653718 | 12 |
| sprint/wpL-audit | 734cadd | a7238a8 | 12 |
| sprint/wpM-idempotency-hardening | 05ff22b | 4deff88 | 12 |
| sprint/wpN-final-audit | df2ea7c | f54683b | 13 |
| sprint/wpO-account-isolation | e2a2732 | 7c25ffa | 13 |
| sprint/wpP-partial-fills | e28c0bf | 143e0df | 13 |
| sprint/wpR-multiacct-partial-stress | 1d8242b | 15129fa | 13 |
| sprint/wpS-builder-run-guard | 78c8831 | 6c549b4 | 13 |
| sprint/wpT-builder-result-propagation | 01039e3 | 1ffd724 | 13 |
| sprint/wpU-builder-crash-recovery | f56d92e | 7192bce | 13 |
| sprint/wpV-us-data-quality | 9a4cb1d | 71cd134 | 13 |
| wpB/iss0009-0010-tests | c923bc6 | 1711884 | 7 |

31/31 个 ref 全部改变。t44ua9 分支 tip（dfc3ebe）树内容 0 变化（已清理），只因祖先改变而换 SHA。

## 3. 未映射提交清单

| 提交 | 位置 | 说明 |
|---|---|---|
| 0e4b693e89b554cd246368ca65e30104ed0f091d | 只在 reflog（不在任何分支） | 2026-11-10 11:28:45 UTC+8 “test(morning1110-review3): test-first … (red)”，被后续提交取代；在 315f229 的跟踪文档中被引用 2 次 |
| 42994b47c2399725ad141b21f32340c8d369a4b2 | 只在 reflog | 2026-11-10 07:58:42 UTC+8 “test(morning1110): test-first data-gate cases (red …)”；被文档引用 2 次 |
| 315f22935ce7435f5bd99fbeb2ee064925efbbf0 | sprint/t44ua9-scrub-scripts-20261110 与本轮 sprint/t44ua10-remainder-audit-20261110 的 tip | 在镜像制作（t44ua9）之后创建，镜像中不存在；内容为文档，无敏感命中 |
| 本轮 t44ua10 报告提交 | sprint/t44ua10-remainder-audit-20261110 | 本轮新增，同上 |

其他本地 git 目录与 bundle（三.7）：
- 11 个敏感恢复/审计 git 目录：全部提交都在共享仓库且都在 202 映射内（0 个未映射）。
- 本地全部 git bundle（含 15 个敏感压缩包中的 bundle 与干净 bundle）：所有 heads 都在 202 映射内（0 个未映射）；bundle 只携带共享仓库已有的对象。
- 不在映射中的提交只存在于**孤立归档/上传仓库**：各轮 upload/tree（各 1–2 个孤立提交）、phase3_6/github_upload（push_repo 8、fresh_round1/2）、morning_20261110_github_upload/repo 2、remediation_design/work/archive_clone 8、/tmp/verify* 克隆，以及 github_migration 的 clean_upload_candidate / restore_test（98 个提交，是 2026-11-06 另一次重写产生的干净历史，对应远端 Zwuji5588-ctrl/quant-desk）。这些全部扫描为 0 敏感（t44ua9），它们本来就不是共享仓库历史，重写不影响它们。

## 4. 未映射 ref 清单

- refs/heads/sprint/t44ua10-remainder-audit-20261110（本轮新建，指向 315f229 → 之后指向本轮报告提交）。
- refs/heads/sprint/t44ua9-scrub-scripts-20261110：镜像中映射的是旧 tip dfc3ebe → 9bc3f90；该 ref 现已前进到 315f229（未映射）。
- 共享仓库没有 tag、没有 refs/remotes、没有 stash（for-each-ref 只有 refs/heads）。filter-repo 在镜像中另写了 refs/replace（旧→新），不在共享仓库。

## 5. 工作树与共享 .git 的关联（32 个）

| 工作树 | HEAD | 分支 |
|---|---|---|
| /workspace/quant-desk | 7c3e4b7 | master |
| /workspace/e2e_copy_20261106T005855 | 5eed9ee | DETACHED |
| /workspace/quant-desk-ca | a4887d2 | sprint/def-w1-r2-caller-audit-20261110 |
| /workspace/quant-desk-ca13 | 6b60384 | sprint/def-w1-ca1-ca3-remediation-20261110 |
| /workspace/quant-desk-def-h3 | aa5a98c | sprint/def-h3-fail-closed-20261110 |
| /workspace/quant-desk-gbv2 | 5c8b7eb | sprint/gate-baseline-v2-prep-20261110 |
| /workspace/quant-desk-h3-contract | 61b014b | sprint/def-h3-test-contract-20261110 |
| /workspace/quant-desk-morning1110 | c194df0 | sprint/morning-20261110-data-gates |
| /workspace/quant-desk-phase3 | 3b715fe | sprint/morning-20261110-phase3-acceptance |
| /workspace/quant-desk-phase4 | 6ca4125 | sprint/phase4-forward-sim-prep |
| /workspace/quant-desk-phase5 | 2d4c19d | sprint/phase5-strategy-review |
| /workspace/quant-desk-phase6 | 14b86f6 | sprint/phase6-live-readiness |
| /workspace/quant-desk-remediation-design | e04428e | sprint/remediation-design-20261110 |
| /workspace/quant-desk-review3 | 3a079d7 | sprint/morning-20261110-review3-hardening |
| /workspace/quant-desk-ua10 | 315f229 | sprint/t44ua10-remainder-audit-20261110 |
| /workspace/quant-desk-ua9 | 315f229 | sprint/t44ua9-scrub-scripts-20261110 |
| /workspace/quant-desk-w1 | 544b8bf | sprint/def-w1-hardlink-protection-20261110 |
| /workspace/quant-desk-w1r2 | 50950c4 | sprint/def-w1-r2-hardening-20261110 |
| /workspace/quant-desk-wpf | 650930c | sprint/wpF-I |
| /workspace/quant-desk-wpj | f882104 | sprint/wpJ-hardening |
| /workspace/quant-desk-wpk | 734cadd | sprint/wpL-audit |
| /workspace/quant-desk-wpm | 05ff22b | sprint/wpM-idempotency-hardening |
| /workspace/quant-desk-wpn | df2ea7c | sprint/wpN-final-audit |
| /workspace/quant-desk-wpo | e2a2732 | sprint/wpO-account-isolation |
| /workspace/quant-desk-wpp | e28c0bf | sprint/wpP-partial-fills |
| /workspace/quant-desk-wpr | 1d8242b | sprint/wpR-multiacct-partial-stress |
| /workspace/quant-desk-wps | 78c8831 | sprint/wpS-builder-run-guard |
| /workspace/quant-desk-wpt | 01039e3 | sprint/wpT-builder-result-propagation |
| /workspace/quant-desk-wpu | f56d92e | sprint/wpU-builder-crash-recovery |
| /workspace/quant-desk-wpv | 9a4cb1d | sprint/wpV-us-data-quality |
| /workspace/quant-desk-wrap | 8ff85d2 | sprint/def-w1-ca13-wrapup-20261110 |
| /workspace/wpB_copy_20261106T005346 | c923bc6 | wpB/iss0009-0010-tests |

- 30 个绑定分支 + 1 个游离 HEAD（/workspace/e2e_copy_20261106T005855 @ 5eed9ee，在映射内 → 新 SHA 见对照表）+ 正式工作树。
- 分支 sprint/wpK-idempotency 没有对应工作树（/workspace/quant-desk-wpk 检出的是 sprint/wpL-audit）。
- 若将来替换共享仓库：每个工作树的 HEAD、index、未提交内容（e2e_copy 35 项、wpB_copy 38 项、wpo 3 项、wpf/wpj/wpk/wpn 各 1 项）都要逐个处理；正式工作树有 20 个冻结的已修改文件，不能被 checkout 覆盖。

## 6. gate / ER / HOLD 影响清单

- 正式 hold_registry.jsonl（1 条）、gate_registry.jsonl、entry_restriction_registry.jsonl（5 条）**不含任何提交 SHA**（字段为 gate_code_hash、file_sha256、prev_hash、hash 等内容哈希）。
- 重写不改变任何 gate / ER 文件内容（见第 1 节）→ gate_code_hash、ER 哈希、file_sha256、HOLD 链 hash **均不受重写影响**。
- 受影响的是“按提交 SHA 指向基线”的内容：gate-baseline v2 候选的固定锚点 v1 = 9a4cb1d…（→ 71cd134…）、v2 = aa5a98c…（→ c713677…），以及 H01/G01 的 `git show 9a4cb1d:`。
- 正式工作树中 reports/experiment_registry.jsonl（属于 20 个冻结文件）含 238 处完整提交 SHA（10 个不同提交，包括 7c3e4b7）；26 个账本文件（chain.jsonl / manifest.json / provenance）含 31 处。重写后这些登记会指向不存在的提交，但按约束**不得修改**，只能以对照表解释。

## 7. H01/G01 v1/v2 迁移依赖清单

- H01、G01：`git show 9a4cb1d:<5 个文件>`（缩写 SHA，写死在测试中）。
- tests/test_h01_g01_v2_candidate.py：比对 aa5a98c（完整 SHA）中的原测试字节；B_gate_baseline_v2.candidate.json：previous.commit = 9a4cb1d（完整）、approved_commit = aa5a98c（完整）；A_approved_exceptions.candidate.json、test_h3_contract_A/B、gbv2_support.py、reference/gate_baseline_v2/gbv2_reference.py 固定这两个锚点。
- 重写后上述全部失效，除非同时提供“旧 SHA → 新 SHA”的已审核对照，并通过版本化迁移更新（本轮不做）。详见 FIXED_SHA_DEPENDENCY_MATRIX 与 H01_G01_PRESERVATION。

## 8. 可能导致审计证据断链的项目

1. 各轮设计文档、日志、SHA256SUMS、MANIFEST 中的提交 SHA（315f229 跟踪文件中 2993 处 / 397 个文件）。
2. 远端私有归档仓库各分支 MANIFEST 中记录的“来源 tip”（如 8ff85d2、315f229、6b60384 等）——远端归档本身不应改写。
3. 正式 experiment_registry.jsonl 与 26 个账本中的 269 处提交引用（冻结，不能改）。
4. 8 个提交信息被 filter-repo 自动改写（第 1 节）——会让提交信息与旧文档对不上；建议 `--preserve-commit-hashes`。
5. 2 个 reflog-only 提交与 315f229 之后的提交不在映射内；工作树游离 HEAD 需要单独映射。
6. bundle（15 个敏感压缩包中的 bundle、用户附件中的 bundle）里的提交仍是旧 SHA；重写后它们只能用旧对象恢复，与新历史不再相连。
7. 用户附件与本地旧副本不会随重写消失，敏感数据仍存在于这些副本中。
8. GitHub：远端 quant-desk 可达历史已干净；GitHub 缓存中的旧对象是否可访问未验证（需 GitHub Support）。
