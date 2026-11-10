# REVIEW3_MORNING1110_EVIDENCE_STATUS（t44ua12 第三节；两者只作为证据，未删除、覆盖或合并）

本轮对两者都**没有**重跑测试（只读轮次，避免运行 pytest）。所以所有测试结果都是“包内或仓库内记录”：记录本身的完整性已核验（VERIFIED），但测试结论没有独立复现（NOT VERIFIED）。

## 1. review3 —— sprint/morning-20261110-review3-hardening
| 项 | 结果 | 状态 |
|---|---|---|
| tip | 3a079d763d615437fdaaafcdf9956a1feaa3f8ef，与指令一致。工作树 /workspace/quant-desk-review3 的 HEAD 相同，status 为 0 行 | VERIFIED |
| 提交（c194df0..3a079d7，共 5 个） | 3f9b466 test-first（红）→ a927cea fix P0/P1 → b703d39 mutation runner → 14f573a 关闭变异幸存者 → 3a079d7 docs 与证据。共 36 个文件，+3985/−72 | VERIFIED |
| 文件树 | tree 9e994d0a37ae8c640299953dd2f59ccc84d44c92 | VERIFIED |
| 是否合入正式历史 | 3a079d7 **不是** master 7c3e4b7 的祖先，c194df0 也不是。共有 18 个分支包含它，都是后续 sprint 分支（phase3-acceptance、def-*、gbv2 等） | VERIFIED |
| 敏感内容 | tip 树中 7 个已知敏感路径全部命中（检测器 7/7），另跟踪了 6 个敏感 bundle/tarball。它的全部祖先都在 202 映射中，将来正式重写时会被清洗 | VERIFIED |
| review3 包 | morning_20261110_review3_pack.zip，sha b6592225…，与用户附件 b6592225….zip 同 sha（MATCH）。55 个成员，testzip 正常，包内 SHA256SUMS 54/54 OK。检测器 0 命中。包内增量 bundle 的 head 是 3a079d7（git bundle list-heads） | VERIFIED |
| 包内测试记录 | 红灯 review3_test_first_red_run：31 failed / 11 passed。GREEN a927cea：44 passed。GREEN tip 14f573a：48 passed。仓库内 reports/morning_20261110/evidence/review3/ 也有同类记录 | 记录 VERIFIED；结论 **NOT VERIFIED（本轮未重跑）** |
| 后续缺陷引用 | 第三阶段验收（sprint/morning-20261110-phase3-acceptance，reports/phase3/PHASE3_ACCEPTANCE_REPORT.md，读自 315f229）对被审计 tip 3a079d7 的总体结论是 **FAIL**：P1-T（DEF-T1）和 P1-F（DEF-F1..F3）存在 fail-open 缺陷；P0-B 为 WEAK（DEF-B1/B2 为 BLOCKED）。缺陷测试在 tests/test_phase3_acceptance_defects.py 中，以 3a079d7 为基线。固定 SHA 表中引用 3a079d7 的有：doc/log 122 处、test 2 处、code 2 处（scripts/phase3_formal_recheck_readonly.sh、phase3_independent_restore.sh）、other 2 处 | VERIFIED（报告文本）；缺陷本身 NOT VERIFIED（未重跑） |
| 处置 | **保留为独立历史审计证据。不得标记为正式验收通过（第三阶段验收已判 FAIL），不得直接并入正式历史。** 工作树被脚本引用（t44ua11），本轮未动 | — |

## 2. morning1110 —— 第一轮与第二轮证据严格区分
分支 sprint/morning-20261110-data-gates 的 tip 是 c194df06db9febd04367423198268ed0d2e8270a。工作树 /workspace/quant-desk-morning1110 的 HEAD 相同，status 为 0 行。它不在 master 中（VERIFIED）。

| 包 | 本机路径 | sha256 | 附件中同 sha | 内容 / 对应提交 | 完整性 | 敏感扫描 | 状态 |
|---|---|---|---|---|---|---|---|
| **第一轮** morning_20261110_pack.zip | /workspace/morning_20261110_pack/ | db5e7aca38973a1f856e789ebe3261a8b71e94f6bd5198bc8dd7de3d73f15339 | MATCH | 31 个成员，5 个补丁，tip 为 **ba690a5**（第一轮，**不是最终版**）。只有 1 个测试记录 test_first_red_run.txt | testzip 正常，SHA256SUMS 30/30 | 检测器 0 命中 | VERIFIED |
| **第二轮** morning_20261110_review2_pack.zip | /workspace/morning_20261110_review2_pack/ | 19c9d6dfb1e8d98e290241ce59d6e6a187249de6f2d94b55aa609a2698ff6c97 | MATCH | 25 个成员。GIT_TIP 为 c194df0，base_this_round 为 ba690a5，base_branch 为 9a4cb1d。含 3 份第二轮报告、新测试、补丁和红灯记录 | testzip 正常，SHA256SUMS 24/24 | 检测器 0 命中 | VERIFIED |
| **第二轮完整包** morning_20261110_review2_full_pack.zip | /workspace/morning_20261110_review2_full_pack/ | 6ca833189008c5262d6f24e7c8c2ddce96abc314f4669f8ec99b990dee34dc5c | 分卷 .part0 / .part1 / .part2（399c0014… / 5f2ad622… / d48fbb47…）与本机 parts/ 逐个同 sha，按顺序拼接后的 sha 等于 6ca83318…（MATCH）。PARTS_SHA256SUMS 也同 sha（8c5dfc28…） | 51 个成员，分为 01_git … 09_test_sources。HEAD_VERIFICATION 显示 c194df0，match 为 YES | testzip 正常，SHA256SUMS 50/50 | 文本 0 命中，但**内嵌** data-gates_full.bundle（04165c5b…），该 bundle 敏感（t44ua9：100 个提交，携带 snapshot 等敏感 blob）。所以**整个包按敏感对待** | VERIFIED |

第二轮完整包中的测试记录（包内记录 VERIFIED；结论 **NOT VERIFIED，本轮未重跑**）：
- 原始全量 325 passed；重跑全量 RERUN_full_suite_325 为 325 passed。
- waiting_data 30 passed；dsr_hold_guard 7 passed。
- 变异 RERUN_mutation_26：26 个变异体中杀死 25 个，存活 1 个（R02，包内记录称其为等价变异体）。
- 红灯 RED_reproduction_ced8829：16 failed / 2 passed / 10 errors。
- 绿灯 GREEN_rerun_tip_c194df0：31 passed。

远端：私有仓库分支 archive/morning-review2-20261110，tip 为 02eded9。本轮做了新的 clone 并核验（VERIFIED）：
- 远端包目录与本机完整包 zip 的成员 **50/50 逐字节一致**；
- 只缺 data-gates_full.bundle，这是当时有意排除的，排除原因写在 UPLOAD_MANIFEST.md；
- 远端 SHA256SUMS 49 OK，1 个文件缺失（就是这个 bundle）；
- 检测器 0 命中，gitleaks 无泄漏。

**区分结论：**
- 第一轮包（db5e7aca…，tip ba690a5）**不能**代替第二轮证据。
- 第二轮证据以 19c9d6df…（精简包）和 6ca83318…（完整包，也就是附件中的 3 个分卷）为准，两者都已独立核验 sha 与包内校验。
- 完整包中唯一的敏感对象是内嵌的完整分支 bundle，它的 git 内容在共享仓库中都有，会随正式重写一起清洗。完整包本身作为离线证据保留，**不得上传**。

处置：两者都**不删除、不覆盖、不合并**。morning1110 工作树被 review2_full_pack/rerun_all.sh 引用，本轮未动。
