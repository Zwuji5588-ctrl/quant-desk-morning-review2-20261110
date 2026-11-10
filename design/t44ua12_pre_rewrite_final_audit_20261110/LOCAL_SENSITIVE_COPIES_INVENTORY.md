# LOCAL_SENSITIVE_COPIES_INVENTORY — 本机敏感副本清单（t44ua12 第二节；只读盘点，未删除、移动或覆盖任何对象）

时间：2026-11-10 22:12–22:30（UTC+8）。

## 状态标记和扫描方法
状态标记：
- **VERIFIED**：本轮实际测量。
- **NOT VERIFIED**：本轮无法独立确认。
- **BLOCKED**：被禁止事项或权限挡住。

“建议”只是建议，本轮**没有执行**任何删除。

扫描方法：
- 文本类用 t44ua9 holdings_detector（只输出路径和规则编号），以及本轮的 tools/blob_scan.py。blob_scan.py 在内存中扫描 git blob，不写文件，不输出数值。
- **阳性对照**：在共享仓库的 41 个候选 blob 中检出 20 个敏感，证明扫描器能检出（VERIFIED）。
- 注意：/dev/fd 管道方式会被检测器跳过，本轮发现并弃用了这种方式，改为内存扫描。
- 压缩包结论沿用 t44ua9 的深度扫描（logs/compressed_deep_scan.txt）。本轮只重新计算 sha256 并定位副本。

## A. iso_reflog.git
| 项 | 内容 | 状态 |
|---|---|---|
| 路径 / 类型 | /workspace/t45ua1/iso_reflog.git，裸仓库；没有 alternates，没有 remote，2 个 ref（r_0e4b693、r_42994b4） | VERIFIED |
| 哈希 | 102 个可达提交；pack 内容 sha256 前缀 cd71798472833e8c；48M | VERIFIED |
| 敏感内容类型 | 全部 1400 个 blob 中 19 个敏感（规则 J/S/W/T；涉及 real_holdings/snapshot.json、RULES/README/ARCHITECTURE、PHASE1_STATUS、db.py×2）。另有 8 个已跟踪的 bundle/tarball blob | VERIFIED |
| 唯一证据？ | 否。全部对象都来自共享仓库；两个提交的树与 3f9b466 / 31325b8 完全相同（见 HISTORY_REWRITE_FINAL_AUDIT §2） | VERIFIED |
| 被引用？ | 只被 t44ua11 的 2 份报告以路径文本提到；没有脚本引用 | VERIFIED |
| 恢复证据？ | 是，属于 t44ua11 reflog 审计的复核载体 | — |
| 建议 | 正式重写和证据封存完成后删除 | 建议 |
| 删除前置条件 | (1) 正式重写完成，并且离线证据 bundle 已建立并核验；(2) 审阅确认 reflog-only 结论；(3) 用户明确授权 | — |

## B. 对照镜像（含旧 SHA 映射文件）
| 路径 | refs / 提交 | 全部 blob 扫描 | 已跟踪包 blob | 旧提交对象 | filter-repo 目录 | 状态 |
|---|---|---|---|---|---|---|
| /workspace/t45ua1/ab/mirror_A.git（默认参数） | 33 / 204 | 2066 个，敏感 0 | 0/8 | 不存在（例如 7c3e4b7 absent） | commit-map（sha256 4e378588…）、ref-map（2349f598…） | VERIFIED |
| /workspace/t45ua1/ab/mirror_B.git（--preserve-commit-hashes） | 33 / 204 | 2066 个，敏感 0 | 0/8 | 不存在 | commit-map（0d14a3c4…）、ref-map（b23eb0ac…） | VERIFIED |
| 另：/workspace/t44ua9/history_mirror/quant-desk-mirror.git | 31 / 202 | 2014 个，敏感 0 | 0/8 | 不存在 | 有 | VERIFIED |
| 另：本轮新建 /workspace/t45ua2/mirror/mirror_C_preserve.git | 34 / 205 | 2077 个，敏感 0 | 0/8 | 0/205 | 有 | VERIFIED |

- 敏感内容类型：对象本身干净。filter-repo 映射文件含旧 SHA，只是标识符，没有内容。
- 唯一证据：否，映射可以由共享仓库重新生成（t44ua11 与本轮结果 204/204 一致）。
- 被引用：t44ua9 镜像被 /workspace/t45ua0/tools/sha_deps.py 引用。
- 建议：正式重写后，A 组镜像删除（防止误用）；B/C 组以正式重写的实际 commit-map 取代后删除。
- 删除前置条件：正式重写的 commit-map 已经归档，并且用户授权。

## C. 15 个敏感压缩包（t44ua9 口径）
逐个副本路径见 tables/PKG15_COPY_LOCATIONS.tsv。本轮按 sha256 全盘定位了 /workspace、/tmp 和附件目录（VERIFIED）。

| # | 文件 | 类型 | sha256 | t44ua9 原路径 | 本机同 sha 副本数（分布） | 历史中被跟踪 |
|---|---|---|---|---|---|---|
| 1 | `quant-desk_sprint_wpm_wpn_20261106.git.bundle` | bundle | 1ddcf7bb8acb12ef… | 已不存在（w1 工作树已于 t44ua11 删除） | 10（工作树4、恢复目录3、封存/交接1、/tmp2） | 是（历史中被跟踪） |
| 2 | `quant-desk_final_20261106T010305.git.bundle` | bundle | 5ec4fa6e9b5e0e79… | 已不存在（w1 工作树已于 t44ua11 删除） | 22（工作树9、恢复目录5、封存/交接5、/tmp2、附件1） | 是（历史中被跟踪） |
| 3 | `quant-desk_wpA_20261105T165242.git.bundle` | bundle | ff1ca6e915c2d4da… | 已不存在（w1 工作树已于 t44ua11 删除） | 22（工作树10、恢复目录8、封存/交接2、/tmp2） | 是（历史中被跟踪） |
| 4 | `quant-desk_final_20261106T010305.tar.gz` | tar | be1305e0a2c1d547… | 已不存在（w1 工作树已于 t44ua11 删除） | 21（工作树8、恢复目录5、封存/交接4、/tmp3、附件1） | 是（历史中被跟踪） |
| 5 | `handoff_docs_20261106T010305.tar.gz` | tar | 9170640ab0bfd180… | 已不存在（w1 工作树已于 t44ua11 删除） | 20（工作树8、恢复目录5、封存/交接4、/tmp2、附件1） | 是（历史中被跟踪） |
| 6 | `quant-desk_wpA_20261105T165242.tar.gz` | tar | b617cbf16a25b312… | 已不存在（w1 工作树已于 t44ua11 删除） | 22（工作树10、恢复目录8、封存/交接2、/tmp2） | 是（历史中被跟踪） |
| 7 | `quant-desk_sprint_wpp_e28c0bf_20261106T070432Z.git.bundle` | bundle | 2d534a0f06b7f4b3… | 存在 | 2（封存/交接2） | 否 |
| 8 | `quant-desk_sprint_wpn_df2ea7c_20261106.git.bundle` | bundle | beb42291f3974c33… | 存在 | 2（封存/交接1、工作树1） | 否 |
| 9 | `sprint_morning-20261110-data-gates_full.bundle` | bundle | 04165c5b89e3a9e7… | 存在 | 2（封存/交接2） | 否 |
| 10 | `original_unrewritten_all_refs_20261106T085300Z.git.bundle` | bundle | a4fd20413465c647… | 存在 | 1（封存/交接1） | 否 |
| 11 | `quant-desk_wpo_incremental_20261106T064016Z.tar.gz` | tar | 88dc2c7392b118e8… | 存在 | 2（封存/交接2） | 否 |
| 12 | `quant-desk_sprint_wpo_e2a2732_20261106T064016Z.git.bundle` | bundle | ff11c1ecf766e88b… | 存在 | 3（封存/交接3） | 否 |
| 13 | `quant-desk_supplement_7c3e4b7.git.bundle` | bundle | 2bfb6f31fc80afb7… | 存在 | 2（封存/交接2） | 否 |
| 14 | `quant-desk_final_20261106T010256.git.bundle` | bundle | d2841c390ebd4a37… | 存在 | 1（/tmp1） | 否 |
| 15 | `39b03c229047370f168cba6283cee38a333062cb82125f5362b58befc388e715.zip` | zip | 39b03c229047370f… | 存在 | 1（附件1） | 否 |

敏感内容类型（沿用 t44ua9 深度扫描）：
- bundle：携带含 real_holdings/snapshot.json 等 7 个敏感路径的 blob；
- tarball：含 RULES/README/db.py/PHASE1_STATUS/snapshot 等命中（规则 J/S/W/T）；
- 附件 39b03c22….zip：6 行命中。

**本轮补充发现（VERIFIED）**：
- 第二轮完整包 morning_20261110_review2_full_pack.zip（6ca83318…）以及用户附件中的 3 个分卷（.part0/.part1/.part2，拼接后 sha 等于 6ca83318…）**内嵌**敏感的 data-gates_full.bundle（04165c5b…）。
- 检测器对 zip 报告 0 命中，原因是不展开 zip 内的 bundle，所以这些都应视为**敏感副本**。

唯一证据、引用、恢复与建议：
- **唯一证据**：bundle 中的 git 内容在共享仓库都有（t44ua10：0 个未映射提交）。但文件本身是各轮交接/封存的 sha 证据，历次报告引用了它们的 sha，所以每个 sha 至少要保留 1 份离线副本。
- **是否被引用**：都被历次报告/MANIFEST 以 sha 或路径引用；前 6 个还被仓库跟踪（在 12 个工作树中作为跟踪文件存在）。
- **恢复证据**：是（交接/封存/恢复演练）。
- **建议**：每个 sha 只保留 1 份，放在离线、访问受控的证据库。工作树、恢复目录、/tmp 与 drive_upload 中的重复副本，在正式重写后删除。
- **删除前置条件**：(1) 证据库副本 sha 核验通过；(2) 正式重写完成，工作树切换到新历史；(3) 用户逐项授权。
- 附件目录由应用管理，本轮未修改，是否处理由用户决定（BLOCKED：本轮禁止修改）。

另外 4 个无法完整扫描的 tarball（qd_final_backup handoff_docs、handoff_download phase3_handoff_full / ALL_HANDOFF、second_audit src_copy final_010247）：内容结论为 **NOT VERIFIED**，按敏感对待，保留。

## D. 11 个恢复类 Git 目录（全部 VERIFIED：HEAD / refs / 提交数 / 未映射提交 / status）
| 路径 | HEAD / 分支 | refs | 提交 | 未映射提交（相对 202） | 未提交改动 | alternates | 大小 |
|---|---|---|---|---|---|---|---|
| `/tmp/wpn_restore_20261106T061034/from_primary_bundle` | 7f3bc39d1731 / master | 5 | 51 | 0 | 0 | no | 94M |
| `/tmp/wpn_restore_20261106T061034/from_supplement_only` | 7c3e4b7f86b3 / master | 2 | 51 | 0 | 0 | no | 105M |
| `/workspace/final_archive_verification/restore/from_official_only` | 7f3bc39d1731 / master | 4 | 49 | 0 | 0 | no | 49M |
| `/workspace/final_archive_verification/restore/from_supplement_only` | 7c3e4b7f86b3 / master | 2 | 51 | 0 | 0 | no | 105M |
| `/workspace/final_archive_verification/restore/from_supplement_plus_new` | df2ea7c34801 / sprint/wpN-final-audit | 4 | 64 | 0 | 0 | no | 112M |
| `/workspace/final_archive_verification/restore/tmp_clone` | df2ea7c34801 / sprint/wpN-restored | 10 | 64 | 0 | 0 | no | 132M |
| `/workspace/final_restore_20261106T014850/from_bundle` | 7f3bc39d1731 / master | 4 | 49 | 0 | 0 | no | 49M |
| `/workspace/remediation_design/work/src_repo` | HEAD 未指向（master 不存在） / HEAD | 5 | 138 | 0 | 0 | no | 48M |
| `/workspace/restore_probe_20261105T165242/git_from_bundle` | 08eb792e8d29 / master | 3 | 43 | 0 | 0 | no | 15M |
| `/workspace/restore_probe_20261105T165242/quant-desk` | 08eb792e8d29 / master | 1 | 43 | 0 | 78 | no | 47M |
| `/workspace/wpp_checkpoint_seal/restore_20261106T070432Z/repo` | e28c0bf65e3e / sprint/wpP-partial-fills | 6 | 68 | 0 | 0 | no | 131M |

- 敏感内容类型：全部历史都含 7 个敏感路径（t44ua9 历史扫描）；工作树中还有被跟踪的敏感包副本（见 C）。
- 唯一证据：git 提交 0 个未映射，所以不是唯一证据。但 /workspace/restore_probe_20261105T165242/quant-desk 有 17 个已修改文件和 61 个未跟踪文件（data/metadata 等运行期数据），**是否唯一 NOT VERIFIED**，按“可能唯一”处理。
- 被引用：
  - remediation_design/work/src_repo 被仓库跟踪脚本 design/remediation_20261110/repro/archive_source_crosscheck.sh 和 /workspace/remediation_design/work/xcheck.sh 等 7 个脚本引用，属于活跃的复现依赖；
  - final_restore_* 被 /tmp/write_independent_handoff.py 引用；
  - 其余只出现在历史报告文本中。
- 恢复证据：是，各轮独立恢复演练的结果。
- 建议：
  - 先把各目录的恢复结论（HEAD / tree 匹配记录）写入证据库，然后删除；
  - restore_probe/quant-desk 的未提交内容先导出补丁并扫描后再决定；
  - src_repo 要等复现脚本改为指向新历史以后才能处理。
- 删除前置条件：导出与扫描完成、引用脚本已改指向、用户授权。

## E. 12 个旧工作树中的跟踪敏感文件
扫描范围：7 个已知敏感路径，用检测器逐文件检查（VERIFIED）。

| 工作树 | HEAD | 分支 | 7 个路径中跟踪的数目 | 扫描 / 命中文件 | 跟踪的 bundle/tarball | 未提交改动 |
|---|---|---|---|---|---|---|
| `/workspace/quant-desk` | 7c3e4b7f86b3 | master | 7 | 7/7 | 5 | 97 |
| `/workspace/e2e_copy_20261106T005855` | 5eed9eeed856 | HEAD | 5 | 6/6 | 2 | 35 |
| `/workspace/quant-desk-morning1110` | c194df06db9f | sprint/morning-20261110-data-gates | 7 | 7/7 | 6 | 0 |
| `/workspace/quant-desk-review3` | 3a079d763d61 | sprint/morning-20261110-review3-hardening | 7 | 7/7 | 6 | 0 |
| `/workspace/quant-desk-ua9` | 315f22935ce7 | sprint/t44ua9-scrub-scripts-20261110 | 6 | 6/0 | 0 | 0 |
| `/workspace/quant-desk-ua10` | 3d4b4de089ed | sprint/t44ua10-remainder-audit-20261110 | 6 | 6/0 | 0 | 0 |
| `/workspace/quant-desk-wpf` | 650930cffa3d | sprint/wpF-I | 7 | 7/7 | 5 | 1 |
| `/workspace/quant-desk-wpj` | f882104fd406 | sprint/wpJ-hardening | 7 | 7/7 | 5 | 1 |
| `/workspace/quant-desk-wpk` | 734caddb81f9 | sprint/wpL-audit | 7 | 7/7 | 5 | 1 |
| `/workspace/quant-desk-wpn` | df2ea7c34801 | sprint/wpN-final-audit | 7 | 7/7 | 6 | 1 |
| `/workspace/quant-desk-wpo` | e2a2732bdd98 | sprint/wpO-account-isolation | 7 | 7/7 | 6 | 3 |
| `/workspace/wpB_copy_20261106T005346` | c923bc67af03 | wpB/iss0009-0010-tests | 5 | 5/5 | 2 | 38 |

说明与建议：
- ua9 与 ua10 是清理后的版本，命中 0；它们跟踪了 6 个路径，snapshot.json 已删除。
- 正式工作树 /workspace/quant-desk 属于正式环境，**不得改动**，它的处理只能随正式重写和单独批准进行。
- 唯一证据：跟踪文件与共享仓库对象相同，不唯一。但 e2e_copy（35）、wpB_copy（38）、wpo（3）、wpf/wpj/wpk/wpn（各 1）有未提交改动，可能唯一（t44ua10 C 类）。
- 被引用：review3 / morning1110 被脚本引用（见 t44ua11）。
- 建议：正式重写后，按 commit-map 在新历史中重新检出；未提交改动先导出补丁并扫描后保存在证据库；旧工作树之后删除。
- 删除前置条件：补丁导出与扫描完成、引用脚本已改指向、用户授权。

## F. 其他发现（不在指令列出的 5 类中，只记录）
以下目录含敏感包副本或敏感文件，t44ua9 已列出，本轮按 sha 再次确认，都**未动**：
- /tmp/ca_probe、/tmp/mut；
- /workspace/second_audit_20261106T211700/src_copy、/workspace/third_special_20261106T052500/src_copy；
- /workspace/handoff_download_20261106T181100（含 drive_upload/）；
- /workspace/final_archive_verification/evidence；
- /workspace/wpp_checkpoint_seal/redownload、/workspace/wpo_incremental_seal/{redownload,staging}；
- /workspace/morning_20261110_github_upload/extract（含 full bundle 副本，没有上传 GitHub，见 REVIEW3_MORNING1110_EVIDENCE_STATUS）。

/workspace/t45ua1/manifests 中有敏感文件的 sha256（不是内容）。/workspace/t45ua1/preserved_ignored_logs 在 t44ua9 已扫描为干净。

## 结论
- 本轮 0 删除、0 移动、0 覆盖（VERIFIED：只运行了只读命令和新建的独立镜像）。
- 所有删除建议都需要满足前置条件并获得用户明确授权。
