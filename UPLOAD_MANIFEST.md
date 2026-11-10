# UPLOAD_MANIFEST — morning_20261110_review2_full_pack

Source ZIP: morning_20261110_review2_full_pack.zip  sha256 6ca833189008c5262d6f24e7c8c2ddce96abc314f4669f8ec99b990dee34dc5c (verified before extraction; unchanged)

Pack contents: 50 files listed in SHA256SUMS + SHA256SUMS itself = 51 files. Uploaded: 50 of 51 (49 of the 50 SHA256SUMS-listed files + SHA256SUMS). Excluded: 1.

SHA256SUMS is uploaded UNCHANGED, so `sha256sum -c SHA256SUMS` inside morning_20261110_review2_full_pack/ will report the excluded file as missing (expected: 1 missing, 49 OK).

## Excluded files

| Path | Type | Size (bytes) | sha256 (from SHA256SUMS) | Reason |
|---|---|---|---|---|
| 01_git/sprint_morning-20261110-data-gates_full.bundle | git bundle (full branch history, 100 commits) | 49279760 | 04165c5b89e3a9e702e683645d69da5668ddcd267608c681260193f76f5b2dbd | Full object history contains sensitive paths removed from the GitHub copy by the 2026-11-06 filter-repo migration: `real_holdings/snapshot.json` (real-asset snapshot) and nested archives/bundles (`reports/phase3_handoff/bundles/*.tar.gz`, `*.git.bundle`, `reports/phase3_wpn/bundles/*.git.bundle`). Content not inspected/copied. Excluded rather than rewritten (policy: uncertain/sensitive = exclude). |

## Per-file upload status

| Status | sha256 | Path |
|---|---|---|
| UPLOADED | 08191db6e1dee9b3ccac620af6269f1115ff25b806c98fd0018f2fb6a92c65fb | 01_git/HEAD_VERIFICATION.txt |
| UPLOADED | 9c0fbc2f6da1b20dbc47a8944314ff247e79c9d84b0cde6a292e632df6f3f776 | 01_git/bundle_verify.txt |
| UPLOADED | 5b4988a17fe40fd82e418195071fada64c96bee310c0d2274ce2e6365e30cd03 | 01_git/commit_chain_ba690a5..c194df0.txt |
| UPLOADED | 15bf5057721630a24330cb8b472da3bd07b439ac32ab95a7cfd3143beab6ee86 | 01_git/commit_chain_full_branch_9a4cb1d..c194df0.txt |
| UPLOADED | c6d6aa552b41e60951c0fb54d3e5eb4715f51cac28049ee8266fbb38549ca706 | 01_git/diffstat_ba690a5..c194df0.txt |
| UPLOADED | 9ff97c42628b040764d70bdf8ebd13aaa420c8bfbd0090a86dc95552ce79dccc | 01_git/numstat_ba690a5..c194df0.txt |
| UPLOADED | 82f4f47ebaa49b21647f6cf755c8c8dee34fc07865d66f84ed20c961b1a6e528 | 01_git/sprint_morning-20261110-data-gates_ba690a5..c194df0.bundle |
| EXCLUDED | 04165c5b89e3a9e702e683645d69da5668ddcd267608c681260193f76f5b2dbd | 01_git/sprint_morning-20261110-data-gates_full.bundle |
| UPLOADED | 1de4461ef478c77feff1fc88d6a5140ad45deba73431d8aa32d6b6299de6c0e7 | 01_git/worktree_status_porcelain.txt |
| UPLOADED | 05bc095ec634297f65a6b76920ee6e4f511395b01de85782a1d15518ef1da5bc | 02_patches/0001-test-morning1110-review2-test-first-P1-WAITING_DATA-.patch |
| UPLOADED | 54a83c604e11c48a2985466729330c43fc3be889190441f4a4f0e28d5f973619 | 02_patches/0002-fix-morning1110-review2-WAITING_DATA-propagation-sco.patch |
| UPLOADED | 7ed4392add8f20f96257f4aded3b5f0af459049f590942051ca0d21c6bccca0f | 02_patches/0003-test-morning1110-review2-close-mutation-survivors-R1.patch |
| UPLOADED | ec7a90eb66f2352d04e9fb3056c1209612623c99ad3cf8bb32cddc14469515b6 | 02_patches/0004-docs-morning1110-review2-3-second-review-reports-zh-.patch |
| UPLOADED | d905c29acc9a48ad296443db8cce11e552b28068254dbbcabedb740832266de8 | 03_reports/MORNING_20261110_SECOND_REVIEW_FIX_REPORT.md |
| UPLOADED | 8155d5ae85d2a4a5e881d8b44e4c782a6fcb285dadc3c1f433d2d8f445d49154 | 03_reports/MORNING_20261110_SECOND_REVIEW_REMAINING_RISKS.md |
| UPLOADED | eed8afa03201423541c846584483a545758895ab9d792f27f3b65c8b11955ce4 | 03_reports/MORNING_20261110_SECOND_REVIEW_TEST_EVIDENCE.md |
| UPLOADED | f03a53ccf83c55685214e56db5fc03d1f5e8d426a404ff7b8bde5841a71f4877 | 04_test_logs_original/dsr_hold_guard_tests.txt |
| UPLOADED | e05d2c16ce43322723dbbe994b3969385a614774b35e072786d84c578954fe20 | 04_test_logs_original/final_formal_state_verification_review2.txt |
| UPLOADED | 7fdcebad0defdb4c0b0d753d13f49105258e4cd51e50811d4fc7276b1c6d1a96 | 04_test_logs_original/full_suite_run.txt |
| UPLOADED | 04d11b3f06c3fb630d29446072b19b6c2af7da26e97e09373cd186353677cf0d | 04_test_logs_original/mutation_round1.txt |
| UPLOADED | e7407529666e48a140aa013535c8b052fc452d95aa9532904b897621bd6f8aba | 04_test_logs_original/mutation_round2.txt |
| UPLOADED | 0784ef701184ba448ef7e8e6a7571212dd99423a219ffe25db8c37850e73687b | 04_test_logs_original/real_brief_replay.json |
| UPLOADED | ce94b4094edb378df713d043b8d421e9b09e27acc1528ca0130c1901109cc4ac | 04_test_logs_original/review2_new_tests_verbose.txt |
| UPLOADED | 2887bf4326dba0cf8bc7107a86780ecb1b5f899c8cd2c0b5928154e8b7c92aab | 04_test_logs_original/review2_test_first_red_run.txt |
| UPLOADED | a496cc6f6259ebae7fdca3eca3a9cb4bdcde44b9e446dcf8af69128c67da4f5a | 04_test_logs_original/waiting_data_propagation_tests.txt |
| UPLOADED | 232ccb2e161fc3cee75d2f24c25952e846d5d704417ed8c0363633e15f133819 | 05_test_logs_rerun/MUTATION_26_PER_MUTANT_SUMMARY.md |
| UPLOADED | db4aeae8ad1534d936e9e9d4420b444ed74c70f9cef3c7a32a21b8b433608c71 | 05_test_logs_rerun/RERUN_dsr_hold_guard_7.txt |
| UPLOADED | ab370f52b519fb42b5398184ce1f8544e84d989b5c94f4bf5e184a09ffeebb75 | 05_test_logs_rerun/RERUN_full_suite_325.txt |
| UPLOADED | 92db7a9ffde20bbefa86b24232a42b0af65d7c590a4c75f82cf6dff10fe25c44 | 05_test_logs_rerun/RERUN_mutation_26.txt |
| UPLOADED | d302096aa0634289d2223e154ecfbaf65f0c3dcf90c6cfb89f47da560d1744a5 | 05_test_logs_rerun/RERUN_waiting_data_30.txt |
| UPLOADED | 36a826b12b2e9ded2571c58e1f1be9b700a1ffc4ac335e271c910d11ec8cf87c | 05_test_logs_rerun/run_logged.sh |
| UPLOADED | d8115ffed3cce6e9b311d81f7f3ebe38cc6889a7a91cd597098fc43895022702 | 06_red_green/GREEN_reproduction_43fcf5f_review2_tests.txt |
| UPLOADED | f9be6e872638b92a7f5b2e2285121a1f47923ad2d52b417ebfd8d1000e0e3ce1 | 06_red_green/GREEN_rerun_tip_c194df0_new_tests_31.txt |
| UPLOADED | 172942597584da10b9e77daceb9a3695928325152fc00b2e3e170e938d005182 | 06_red_green/RED_reproduction_ced8829_review2_tests.txt |
| UPLOADED | 7f20a0e04d2782cc0436baca3f99ca25c3461860a59b7f1b3a3ceeeab87c5c56 | 07_formal_recheck/FORMAL_READONLY_RECHECK.txt |
| UPLOADED | 3325330272056528bad43f72bd468c1401d5297a5c015e2c4c15925380370415 | 07_formal_recheck/formal_baseline_sha256.txt |
| UPLOADED | f9d61ad92e509d9eb9bd909dc75eeea82db73858af96c12ba093d1badfdfd02d | 07_formal_recheck/formal_git_status_midtask.txt |
| UPLOADED | 4f998ac1643f2110629f09d85346772f99a4acb2a2491811bed99bf076be2123 | 07_formal_recheck/formal_ledgers_sha256.txt |
| UPLOADED | e4b21d7f6c06a9e620e0918beb371e5c1e0b38a249c621e64d0060a56001cfc8 | 07_formal_recheck/formal_ledgers_sha256_supplement_midtask.txt |
| UPLOADED | e14276f2b0fc7c1bd8bfbf2d88faae51da850031aa0c4d4610188856a4224e45 | 08_instructions/INSTRUCTION_2_20261110.txt |
| UPLOADED | 1823ed9ac249d13927f0848482019250dd722f156a6ab486aa1e6142f9427dde | 08_instructions/INSTRUCTION_3_20261110.txt |
| UPLOADED | bfcf6f1146697614daa7a41f5b2e14efbf351cf4db0e6f2a73058a882e585670 | 08_instructions/INSTRUCTION_3_20261110.txt.sha256 |
| UPLOADED | 40df446d07822f082697e4708f5609c113cdeb26f1a27d7f305519ec4eea3e90 | 09_test_sources/morning1110_review2_brief_replay.py |
| UPLOADED | 58dc0d9f3403a656898d75da1d4808cd1fd4be895c53d9b83531d5b7d3c48dbe | 09_test_sources/morning1110_review2_mutation.py |
| UPLOADED | ea6a54ee0a2a8b08d81c8082f3cc2faaeb772ae8ccefc765341d5d917a14b945 | 09_test_sources/test_morning1110_data_gates.py |
| UPLOADED | 471543e9a950fa07c0abd9a92bb71d7f814ae0988b5397bdf408b3f3d3cef9b6 | 09_test_sources/test_morning1110_review2.py |
| UPLOADED | 1648617fdcbb2b3c903a2332d7e3b2ed4060de6cb2a32094daa6240ffedfd6ed | 09_test_sources/test_morning1110_review2_mutation_gaps.py |
| UPLOADED | b6fa8d26036648bea08939f34dc6a8f61d00494e4fcd6098262276be5fe6774c | FILE_LIST.txt |
| UPLOADED | 85d10aa1f5d7bfee813129291522d5527681f2bf4cc5ae815715b81ae3342984 | LOG_PROVENANCE.md |
| UPLOADED | a75ee49d4b54c793486f536677f921d301e07057a91369a5f5ba20f895d8894b | README.md |
| UPLOADED | (n/a — the checksum list itself) | SHA256SUMS |

## Notes

- Incremental bundle `01_git/sprint_morning-20261110-data-gates_ba690a5..c194df0.bundle` is UPLOADED. It is a thin v2 bundle: 1 head `refs/heads/sprint/morning-20261110-data-gates` = `c194df06db9febd04367423198268ed0d2e8270a`, 1 prerequisite `ba690a5abe7ffdfbe2c5bcef43d024a94a942e0e`, 56 packed objects (4 commits, 23 blobs, 29 trees). All 56 objects were confirmed to be exactly the objects of `git rev-list --objects ba690a5..c194df0`; their paths are limited to reports/morning_20261110/*, scripts/*, src/jobs/*, src/paper/*, tests/* (no real_holdings, snapshot, sqlite/db, tar, nested bundle, .env or key paths). `git bundle verify` needs a repository that already contains the prerequisite ba690a5 (that history is NOT included in this upload because the full bundle was excluded).
- Security scan before upload (2026-11-09 PST): gitleaks 8.30.1 (`dir` over all extracted pack files; `git` over ba690a5..c194df0; `git` over the full-bundle history for information) — 0 findings, redacted mode. Custom regex scan (private keys, AWS/GitHub/OpenAI/Slack/Google key formats, api key/secret, password, token, mnemonic/seed, bearer/authorization, real_holdings/snapshot.json/holdings, account numbers, Chinese terms 身份证/助记词/私钥/密码/验证码/手机号/银行卡, e-mail addresses) over all text files and all 23 incremental-bundle blobs — 1 hit, false positive (`@pytest.fixture` matched the e-mail pattern). Path scan of full-bundle history found `real_holdings/snapshot.json` and nested tar/bundle archives → full bundle excluded.
- Account values appearing in 07_formal_recheck are the simulated paper accounts (10000.0 starting balance), not real accounts.
- Upload layout: the pack directory `morning_20261110_review2_full_pack/` keeps its original internal structure; this manifest and the upload report live at the repository root, outside the pack, so no pack file was edited.
