# 02 Git 历史敏感数据分布报告（不打印数值）

## 共享仓库 /workspace/quant-desk/.git（rev-list --all --reflog，dfc3ebe 之后，`logs/history_scan_shared_repo_post_dfc3ebe.json`）
- 提交 204 个，其中 **202 个**含敏感内容；仅 t44ua9 分支的 60ff339、dfc3ebe 两个提交干净。
- 唯一 blob 2024 个，敏感 blob 22 个（文本检测）；历史中无 DB 类路径。
- 另：6 个被追踪的 bundle/tarball（二进制，文本扫描看不到）经深度扫描确认含敏感内容，见 03。
- 31 个 ref（refs-only 计数 202 个提交；另有 2 个只在 reflog / 游离工作树 HEAD 中的提交，不在镜像中）。

按路径（含该敏感内容的提交数）：
| 路径 | 提交数 |
|---|---|
| README.md | 202 |
| RULES.md | 202 |
| real_holdings/snapshot.json | 202 |
| reports/PHASE1_STATUS.json | 202 |
| src/common/db.py | 193 |
| docs/ARCHITECTURE.md | 155 |
| reports/phase3_handoff/wpE2E_evidence/synth_crypto_collect/src/common/db.py | 154 |
| design/def_w1_ca1_ca3_20261110/14_ARCHIVE_AND_FRESH_CLONE_VERIFY.md | 11 |
| design/def_w1_ca13_wrapup_20261110/tools/redact_holdings.py（仅 491fe35） | 1 |

按分支（受影响分支 = 全部 31 个 ref；新 t44ua9 分支 tip 干净，但其祖先历史 172/174 个提交仍含敏感内容）：
| ref | tip | 可达提交 | 含敏感内容的可达提交 | tip 中敏感路径数 |
|---|---|---|---|---|
| master | 7c3e4b7 | 51 | 51 | 7 |
| sprint/def-h3-fail-closed-20261110 | aa5a98c | 120 | 120 | 7 |
| sprint/def-h3-test-contract-20261110 | 61b014b | 124 | 124 | 7 |
| sprint/def-w1-ca1-ca3-remediation-20261110 | 6b60384 | 162 | 162 | 8 |
| sprint/def-w1-ca13-wrapup-20261110 | 8ff85d2 | 169 | 169 | 7 |
| sprint/def-w1-hardlink-protection-20261110 | 544b8bf | 138 | 138 | 7 |
| sprint/def-w1-r2-caller-audit-20261110 | a4887d2 | 155 | 155 | 7 |
| sprint/def-w1-r2-hardening-20261110 | 50950c4 | 149 | 149 | 7 |
| sprint/gate-baseline-v2-prep-20261110 | 5c8b7eb | 130 | 130 | 7 |
| sprint/morning-20261110-data-gates | c194df0 | 100 | 100 | 7 |
| sprint/morning-20261110-phase3-acceptance | 3b715fe | 113 | 113 | 7 |
| sprint/morning-20261110-review3-hardening | 3a079d7 | 105 | 105 | 7 |
| sprint/phase4-forward-sim-prep | 6ca4125 | 113 | 113 | 7 |
| sprint/phase5-strategy-review | 2d4c19d | 114 | 114 | 7 |
| sprint/phase6-live-readiness | 14b86f6 | 113 | 113 | 7 |
| sprint/remediation-design-20261110 | e04428e | 115 | 115 | 7 |
| sprint/t44ua9-scrub-scripts-20261110 | dfc3ebe | 174 | 172 | 0 |
| sprint/wpF-I | 650930c | 54 | 54 | 7 |
| sprint/wpJ-hardening | f882104 | 55 | 55 | 7 |
| sprint/wpK-idempotency | f16c7a8 | 57 | 57 | 7 |
| sprint/wpL-audit | 734cadd | 58 | 58 | 7 |
| sprint/wpM-idempotency-hardening | 05ff22b | 58 | 58 | 7 |
| sprint/wpN-final-audit | df2ea7c | 64 | 64 | 7 |
| sprint/wpO-account-isolation | e2a2732 | 66 | 66 | 7 |
| sprint/wpP-partial-fills | e28c0bf | 68 | 68 | 7 |
| sprint/wpR-multiacct-partial-stress | 1d8242b | 71 | 71 | 7 |
| sprint/wpS-builder-run-guard | 78c8831 | 75 | 75 | 7 |
| sprint/wpT-builder-result-propagation | 01039e3 | 80 | 80 | 7 |
| sprint/wpU-builder-crash-recovery | f56d92e | 85 | 85 | 7 |
| sprint/wpV-us-data-quality | 9a4cb1d | 91 | 91 | 7 |
| wpB/iss0009-0010-tests | c923bc6 | 44 | 44 | 5 |

## 远端归档仓库 Zwuji5588-ctrl/quant-desk-morning-review2-20261110
- 历史扫描：16 个提交，0 个敏感（`logs/remote_archive_repo_history_scan.json`）。
- 其中 5 个增量 bundle（phase3-acceptance、phase4、phase5-phase6 ×2、morning-review2）按“bundle 携带对象”深度扫描：全部干净（`logs/remote_bundles_deep_scan.txt`）。

## 远端 Zwuji5588-ctrl/quant-desk（私有，最后推送 2026-11-06 17:02:59 UTC+8）
- `git ls-remote` 的 17 个 ref 全部存在于本地 /workspace/github_migration/clean_upload_candidate/quant-desk-clean.git，
  该仓库 98 个提交扫描 0 个敏感 → 远端**可达**历史按本检测器为干净。GitHub 侧不可达对象/旧 SHA 是否已被清除：**未验证**（需 GitHub Support）。
