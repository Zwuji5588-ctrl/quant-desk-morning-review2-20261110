# 证据索引：提交、分支、文件路径、SHA256（Phase 3-6 并行启动，工作流 B/C/D）

- 生成时间(UTC)：2026-11-10T04:27:56Z；基点：3a079d763d615437fdaaafcdf9956a1feaa3f8ef（三个分支相同）
- 总计划：`/workspace/phase3_6/PHASE3_6_MASTER_PLAN.md` SHA256 `6aa7c70bf56580c27e973f8f9dd39c8a2d78a4a59e3a949676b64fa0baf5f09f`
- 任务书副本：`/workspace/phase3_6/INSTRUCTION_PHASE3_6_20261110.txt` SHA256 `b8986ae86c175ae070c656559bdb2cc4043bb7fb73f50773e63a3e20fe9b1182`
- 不同分支的测试结果分开记录，不混算。

## 分支 `sprint/phase4-forward-sim-prep`（worktree `/workspace/quant-desk-phase4`）

- tip：`6ca412546f2981203323d6e367927a91dc122859`；工作区：干净

### 提交

| 提交 | 说明 |
|---|---|
| `2a653d4d623d77b211b3bbbe56b9d81b51aef686` | test(phase4/P4-B6): synthetic stress — account isolation, idempotent replay, event integrity, crash recovery, counter-proofs (temp DBs only); P4-F2 gap as strict xfail |
| `18618417287c666464e7f06ac983f908ff245eb3` | docs(phase4/P4-B1): forward-simulation RUNBOOK draft (US/crypto independent, five timestamps per symbol) |
| `ff0c4c652314affb6ecf8f4f6733279ce676dc72` | docs(phase4/P4-B2): event & ledger field spec with measured schema gap analysis |
| `f6a8437065cdfe109c1673bd4854b92544a3a588` | docs(phase4/P4-B3): daily data-integrity checks and dual-source verification design |
| `7ae233d22fa5e1768806c4811e7f97d79a647952` | docs(phase4/P4-B4): exception handling matrix (E01-E25) with test evidence pointers |
| `924f791276c8e29cb2f5111f2c8875c319dc0972` | docs(phase4/P4-B5): daily/weekly forward-sim report templates |
| `4b01d8acc3b48f9cb6cba1d6c669e3d1521d452f` | docs(phase4/P4-B7): entry criteria and Phase-3-dependent blocker list |
| `6ca412546f2981203323d6e367927a91dc122859` | docs(phase4): phase report (findings P4-F1..F3, verdicts) |

### 新增/修改文件 SHA256（相对 3a079d7）

| 状态 | 文件 | SHA256 |
|---|---|---|
| A | `reports/phase4/P4_B1_RUNBOOK.md` | `e4fd54e867ebb1a8aad6a16dcf8969b07480efa2220e1f8f587c69c7c84c5f87` |
| A | `reports/phase4/P4_B2_EVENT_LEDGER_SPEC.md` | `7da281745051a9979a8bf0a1cef6a62b6c768a406fa202e9f6395379f42fc397` |
| A | `reports/phase4/P4_B3_DATA_INTEGRITY.md` | `19605ebd8accaebe976cb29e2aabd25cdfe1d4bd91518af0e40041e9e49c49dd` |
| A | `reports/phase4/P4_B4_EXCEPTION_MATRIX.md` | `8cfe2cb5ad7dc35519604d76c791abd0e3e1f0fd1c0237500c73420f08c5640f` |
| A | `reports/phase4/P4_B5_REPORT_TEMPLATES.md` | `1dab1c50bfc9e3559fcfaab9bdd0cfb52ca6d5b8b1916faf7046553852e31b99` |
| A | `reports/phase4/P4_B7_ENTRY_CRITERIA_BLOCKERS.md` | `18de43108416a002b3a03c1f01354221e7ced4424d135e56448855d547f72813` |
| A | `reports/phase4/P4_PHASE_REPORT.md` | `4bbfd71fc392e1443e971788214f5143b677afa305db64dbd39a2c1b64216cfc` |
| A | `reports/phase4/logs/P4_B6_synthetic_stress_pytest.log` | `261138d99bb9565c1b229f8ffa79f8d7bc17c701fbdfdf09a49c6535696d4606` |
| A | `reports/phase4/logs/P4_full_suite_pytest.log` | `f11dd45d1c0ce10f35039bd9c930c5c95332f915bdba8cae1da4ad31131eb8cf` |
| A | `tests/test_phase4_synthetic_stress.py` | `659231747bc720cbae9a47c13d5b23bf3372d3777c1068cd0b4446b374b6d2b4` |

## 分支 `sprint/phase5-strategy-review`（worktree `/workspace/quant-desk-phase5`）

- tip：`2d4c19d5dd8895a3173df8a23b713db695516e1f`；工作区：干净

### 提交

| 提交 | 说明 |
|---|---|
| `90ba6adb9b69beced5fdaf574d01862a68b076c8` | feat(phase5): read-only offline review + report renderer (snapshot 20261104, formal data copied to temp, no network, $0) |
| `8d37b0dfa56af44bc40eced0e893ceaaff0468d6` | docs(phase5/P5-C1): data quality issue list (coverage, dual-source, revisions, unclosed bars) |
| `0e6c62a73037223ae4563087bc55de53b0db7ba3` | docs(phase5/P5-C2): 49-variant evidence table incl. buy-and-hold lag flags (no rows dropped) |
| `545da3ab1df4619dea1f877cba2e359f75847b5a` | docs(phase5/P5-C3): independent approximate reproduction of 49 variants on snapshot 20261104 |
| `10990a8447cd4866b6fc7e421220db66ed73b2e9` | docs(phase5/P5-C4): single-strategy and all-variants equal-weight portfolio risk (descriptive, no post-hoc subset) |
| `d1ac5404ed9b5cfdb205a838eda1280705e135de` | docs(phase5/P5-C5): cost sensitivity 0x-5x and breakeven cost multiples |
| `6a4653d6ab018349c31b7d0a452fb20c0d340c1f` | docs+test(phase5/P5-C6): evidence grades under pre-declared rules (DSR 0.95 unchanged, no pass) + invariant tests |
| `56a383cfee1fef14d919f232e68b8fbdc4809fad` | docs(phase5/P5-C7): pre-registered follow-up hypotheses (registered, not run) |
| `2d4c19d5dd8895a3173df8a23b713db695516e1f` | docs(phase5): phase report + full-suite log |

### 新增/修改文件 SHA256（相对 3a079d7）

| 状态 | 文件 | SHA256 |
|---|---|---|
| A | `reports/phase5/P5_C1_DATA_QUALITY_ISSUES.md` | `7054452d34b9faeb31cbc88771c532709981492a92d4268f89d3861ae503f096` |
| A | `reports/phase5/P5_C2_EVIDENCE_TABLE.md` | `be3b7c766cf997ec61e49e2de5bf1ed7de27183ac6bbb7218d94e28f6e8a12d4` |
| A | `reports/phase5/P5_C3_REPRODUCTION.md` | `bf8607417de2c9012c1230b86f1b9cd9e8a4144dfd27a90ad1349504cd28424d` |
| A | `reports/phase5/P5_C4_RISK_REPORT.md` | `2d6199bf6ac82bc72a827d9ad257f4a56dec20aa28efe57c264150255ed29384` |
| A | `reports/phase5/P5_C5_COST_SENSITIVITY.md` | `cfdaa94e16d42f2771aec3a9bdcdaad28c8952bf339d5278ffb854b09d8a9b93` |
| A | `reports/phase5/P5_C6_EVIDENCE_GRADES.md` | `630a8cab07e5af9960106c2efa34e5eb592a491f1e45aa590431c5389100f885` |
| A | `reports/phase5/P5_C7_PREREGISTERED_HYPOTHESES.md` | `770af872344932424b42d5f9d279ace2f9abfbe7e2c0635970d57f4507ac9054` |
| A | `reports/phase5/P5_PHASE_REPORT.md` | `23db55cce475b15d8ec635199d313cb632323957a9285375b234455b09301272` |
| A | `reports/phase5/data/C1_data_quality.json` | `1604a1fff9a9181752610b9c0c25ad8e4a9cdfb9e61a1a688f9e3552f25202e3` |
| A | `reports/phase5/data/C2_evidence_table.csv` | `4f8c2c25ac78e330c59fa964c22940fc0877e6bcf6ab9bd1a68011a380315afe` |
| A | `reports/phase5/data/C2_evidence_table.json` | `eef22c58f91935f0170565d80af2251addfd02b3974d5d701af9a6489caeb499` |
| A | `reports/phase5/data/C3_reproduction.json` | `0c0cc6a32174d18f87e6d011bb8bed18421c00c9248bd28f3924d09b538d3ae8` |
| A | `reports/phase5/data/C4_corr_crypto.csv` | `d099b549ee66b6136437ff95c9ef0cf3f8bab80b86f0cfc0755b385c047853d7` |
| A | `reports/phase5/data/C4_corr_us.csv` | `20e8ecbdfb4d1c3221de19075883dbbd20dd22567ff533106733a372346c718f` |
| A | `reports/phase5/data/C4_risk.json` | `eb42c41f237db43ae6a684ff7972e7f411cde485b85d921389f8838e434ca941` |
| A | `reports/phase5/data/C5_cost_sensitivity.json` | `0f0b2e0e601647f59b9a3a10b3a5800994038881c14d374298fa44eaf688cf2e` |
| A | `reports/phase5/data/RUN_MANIFEST.json` | `78503acf5cd3c8cead8f10f041088a05c5825a877b2d83d95b840af893e6bb0f` |
| A | `reports/phase5/logs/P5_full_suite_pytest.log` | `b6b3f7e6a1550b37ed970668f3f269887027857b1582c226fdb19ff36b94c1fb` |
| A | `reports/phase5/logs/P5_invariants_pytest.log` | `068439d088864fe56bffef69d20d0b050fc0c37133176824444cf8ab6afee49c` |
| A | `reports/phase5/logs/P5_render_reports.log` | `4486a3338e4a24987a1c5532a1503a80630f3046da0f4bd261dfeec20eba28c9` |
| A | `reports/phase5/logs/P5_run_strategy_review.log` | `1ce19ffb36ff737228d9f30f10df680a55ad58d11724d9bf3b87e167216b379d` |
| A | `scripts/phase5_render_reports.py` | `e89d7325aa0af7bd66aa603656242d2ccbfa3e3a72adfed72cbee326ed12fe1f` |
| A | `scripts/phase5_strategy_review.py` | `8f989f5bc561a9edf1452442095e27e4637545956c8e355da19c54d7cad2bd58` |
| A | `tests/test_phase5_review_invariants.py` | `a1b5334851b2a7c07bfaf93b12d57de2004c7c6cc4901eb8802c8e4f004be411` |

## 分支 `sprint/phase6-live-readiness`（worktree `/workspace/quant-desk-phase6`）

- tip：`14b86f61a379ce206af84d82b2e2f6b445cbd230`；工作区：干净

### 提交

| 提交 | 说明 |
|---|---|
| `a2c0fee95d6f717d94c7bab8c2cd3e9c911751e1` | feat(phase6/P6-D5): real-trade guard — default deny, no allow path, four conditions recorded separately, HTTP public-GET allowlist, env secret-name check, static scan; isolated tests + counter-proof |
| `b9bee770151ce4a91bf4bf2baed1a9bfc408653d` | docs(phase6/P6-D1): live-readiness RUNBOOK draft (account/product checks, fund isolation, cost/FX template, staged entry L0-L5) |
| `cefa3fc92e13cfcc9df3702e6c2583b8c9199e03` | docs(phase6/P6-D2): risk control matrix (live values pending user approval) |
| `a8acaba2fd1cee1de6dbeaa473d821f54bf003a1` | docs(phase6/P6-D3): account & least-privilege permission checklist (Agentic Wallet demo/read-only) |
| `f676129d7bcda3b23f5cb82b74d241f50fbc2bb2` | docs(phase6/P6-D4): emergency stop & recovery manual |
| `bfc564ad67589ecdadcd156444790788efea3b68` | docs(phase6/P6-D6): audit log, authorization, change control and recovery |
| `b89c6234b0b2164b8e68c7c4ffdb3ff524ca4c59` | docs(phase6/P6-D7): pre-launch independent acceptance checklist with unmet conditions |
| `14b86f61a379ce206af84d82b2e2f6b445cbd230` | docs(phase6): phase report + full-suite log |

### 新增/修改文件 SHA256（相对 3a079d7）

| 状态 | 文件 | SHA256 |
|---|---|---|
| A | `reports/phase6/P6_D1_LIVE_READINESS_RUNBOOK.md` | `936ace8c9cf9a4c6c1a4920e0570cc04152dee946b48f4eb11f45d68a2a31c2a` |
| A | `reports/phase6/P6_D2_RISK_CONTROL_MATRIX.md` | `8b60433cfde8df3c3b23791d0c6bdb4d9e361c90cce37e25f8827b225a8fb72b` |
| A | `reports/phase6/P6_D3_ACCOUNT_PERMISSION_CHECKLIST.md` | `a3685a3d36a2da33965c94667471379ffa24d7ddf42b3ca7065365b299f89b09` |
| A | `reports/phase6/P6_D4_EMERGENCY_STOP_RECOVERY.md` | `63be573a6e562789cd64fc1263cbeac2ad1f017482dc651322101baf69a007b2` |
| A | `reports/phase6/P6_D6_AUDIT_CHANGE_CONTROL.md` | `581d98c1271d872d7820eaac6eb324fdd172aa14156c1325f208a3d9b1492daf` |
| A | `reports/phase6/P6_D7_PRELAUNCH_ACCEPTANCE.md` | `9830821a7b3654aa55d2e7e3ea62ddd6900ff73b312f55f6ccbd8dcb3663e2a9` |
| A | `reports/phase6/P6_PHASE_REPORT.md` | `7dcca9f51f868ce0708953d97b030efc19aff77bcd12b6a3f2ab2dc33b5c050c` |
| A | `reports/phase6/live_gate_conditions.json` | `9ac1301a26fbcb238e6086414e571b4b3cee7c636cda69c734d543acc479e56c` |
| A | `reports/phase6/logs/P6_D5_guard_pytest.log` | `3e2891bf40caeadda485096bb544658cd5b7c4d7300c98f40b20585b8cdf2d90` |
| A | `reports/phase6/logs/P6_full_suite_pytest.log` | `cc673b27d56c73738d24c33a074c943fbeb0d895889c77fc50275d7e6f8f440d` |
| A | `src/live/__init__.py` | `b311e29316fe63cffd9b00351e0fccdfc8d8ca584d3e8f0325b79c9c2cfbe777` |
| A | `src/live/real_trade_guard.py` | `fce65bafeb5f60a576ef79959862c3da3d85f8515b2cfce5888fd39f3d245c41` |
| A | `tests/test_phase6_real_trade_guard.py` | `fb94f72d6ac12bc7a945e8b4ba6b923808a0a2c082a398073946d73c131019db` |

