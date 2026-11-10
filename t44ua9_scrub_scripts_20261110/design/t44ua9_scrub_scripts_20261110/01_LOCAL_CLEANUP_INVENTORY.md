# 01 本地清理：清单与结果（t44ua9 第三节 步骤1/步骤2）

检测方法见 08_DETECTOR_METHOD.md。所有输出只含路径、规则号、行数，**不含任何数值**。

## 步骤1 只读清单（删除前）
- 全盘文件扫描（/workspace、/tmp、/home/box；跳过 .git、正式 db 目录、*.sqlite*/-wal/-shm 与正式库 inode）：
  `logs/inventory_fs_scan_final.txt` — 扫描 115316 个文件，命中 359 个（另 17174 个与行情价格巧合的弱数值被抑制、只计数）。
  命中按顶层目录分布：约 31 个 git 工作树各 7 个（RULES.md、README.md、docs/ARCHITECTURE.md、real_holdings/snapshot.json、
  reports/PHASE1_STATUS.json、src/common/db.py、wpE2E 证据副本 db.py）；旧恢复/审计目录（final_archive_verification 28、
  final_restore_* 17、restore_probe_* 10、wpp_checkpoint_seal、wpf_runtime、third_special_*、second_audit_*、e2e_copy_*、
  wpB/wpC 副本）；/tmp 下（wpn_restore_* 23、qd_dbg_*、mut、ca_probe、pytest-of-box、qd_wpf_*、handoff_probe_*、
  wp_clean_scan_out.txt）；t44ua7/t44ua8 临时文件；用户附件 39b03c22….zip。
  t44ua9 工作树 /workspace/quant-desk-ua9 **无命中**。
- 压缩包深度扫描（tar/gz/zip/bundle，按 sha 去重 41 个，`logs/compressed_deep_scan.txt`）：
  - 含敏感内容 15 个：工作树中仍被追踪的 6 个 handoff/wpn bundle/tarball（见 03）、/workspace/wpp_checkpoint_seal、
    wpo_incremental_seal（2）、final_archive_verification、github_migration/original_unrewritten_all_refs…bundle、
    handoff_download…supplement_7c3e4b7.bundle、morning_20261110_review2_full_pack/…data-gates_full.bundle、
    /tmp/qd_final_backup_*/…bundle、用户附件 39b03c22….zip。
  - 干净 22 个：包括 t44ua6 / t44ua8 交付 ZIP（91960d56…）、def_w1 / def_w1_r2 / def_h3_test_contract / morning / phase3 / wpv / github_migration 打包 ZIP、gitleaks 下载包。
  - **未能完整扫描 4 个**（嵌套成员的 gzip 流被截断，EOFError；外层 gzip -t 通过）：
    second_audit_*/src_copy/…/quant-desk_final_20261106T010247.tar.gz、handoff_download_*/phase3_handoff_full_*.tar.gz、
    handoff_download_*/quant-desk_ALL_HANDOFF_*.tar.gz、/tmp/qd_final_backup_*/handoff_docs_*.tar.gz —— 视为可能含敏感内容。
- 其他 git 目录历史扫描（33 个，`logs/other_git_history_summary.txt`）：22 个干净（各轮 upload/tree、github_migration/clean_upload_candidate
  98 个提交、phase3_6 上传仓库等）；11 个整段历史含敏感内容（/tmp/wpn_restore_* ×2、final_archive_verification/restore ×4、
  final_restore_*/from_bundle、remediation_design/work/src_repo、restore_probe_* ×2、wpp_checkpoint_seal/restore_*/repo）。

## 步骤2 已删除（删除前记录路径 + sha256，`logs/deletion_list.txt`）
| 路径 | sha256 | 理由 |
|---|---|---|
| /workspace/t44ua7/def_w1_ca1_ca3_remediation_pack_20261110.zip | 39b03c229047370f168cba6283cee38a333062cb82125f5362b58befc388e715 | 已作废的旧 ZIP（远端分支已于 t44ua8 删除；被 t44ua8 ZIP 取代） |
| /workspace/t44ua7/upload/tree（含 .git，149 个文件，HEAD 3764bc2） | 文件清单 sha 7c33f2b9…（`logs/deleted_t44ua7_upload_tree_manifest.txt`） | 临时上传目录，对应的远端分支已删除 |
| /workspace/t44ua8/work/fix_src_draft.patch | 86dfda47c4b1ffa165f0302c8cadbd61906b1d517e185bd52d2346038f92c414 | 可再生的临时补丁 |
| /workspace/t44ua8/tools/redact_holdings.py | a2eccd74ff98f91673798727e360922e2b70c21695b3c52edf0c237c19612de0 | 内嵌数值的临时工具 |
| /workspace/t44ua8/tools/holdings_scan.sh | c0bf904bf40d64edd8e2e5afc6aaf913b1a4a56d685601bdf57e91eac8b1ee0a | 内嵌数值的临时工具 |

删除后复扫 /workspace/t44ua7、/workspace/t44ua8、/workspace/t44ua9、/workspace/quant-desk-ua9（`logs/post_deletion_rescan.txt`）：
2074 个文件，仅剩 1 个命中：/workspace/t44ua8/logs/red_on_6b60384_code.log（有歧义，保留，见下）。
/tmp/*.py 临时脚本（ca13_*、ua9_simblock*、wrap_*）扫描干净，未删除。

## 保留并列出（未删除）
- **用户附件目录**（只读、由应用管理，只报告）：/home/box/sand-data/agents/4E02ED53-…/attachments/ —
  39b03c22….zip（含敏感内容）、5ec4fa6e….bundle、9170640a….gz、be1305e0….gz（与已删除的追踪 bundle/tarball 同 sha，含敏感内容）；
  另有 13 个 .part* 分卷与 2 个 .docx **未扫描**（分卷无法单独解包）。
- 正式工作树 /workspace/quant-desk 及其 20 个已修改文件：未动。
- 其他约 30 个 git 工作树（均共享 /workspace/quant-desk/.git）：各含被追踪的 7 个敏感文件，属于各自分支，未动。
- 旧恢复/审计目录、/tmp 探针与 pytest 临时目录、上表 11 个敏感 git 目录、15 个敏感压缩包与 4 个未能完整扫描的压缩包：
  其中许多是历次交接/封存的证据，是否作废有歧义，按指令保留并列出，等待审核决定。
- /workspace/t44ua8/logs/red_on_6b60384_code.log：t44ua8 红灯证据日志（1 行命中），有歧义，保留。
- /home/box/.cursor 终端/agent-tools 文本文件：属于运行环境，保留。
