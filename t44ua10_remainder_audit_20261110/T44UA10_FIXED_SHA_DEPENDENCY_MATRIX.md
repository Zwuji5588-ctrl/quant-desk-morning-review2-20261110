# T44UA10 固定 SHA 依赖矩阵（只读；没有修改任何 SHA 引用；不含持仓数值）

方法：只读扫描 (a) 共享仓库 315f229 全部跟踪文本文件；(b) 正式 master 7c3e4b7 全部跟踪文本文件；(c) 正式工作树中的 20 个冻结文件、3 个登记文件（hold/gate/ER）、32 个账本文件（只读普通文件；正式 db/ 目录与任何 SQLite 文件跳过、从未打开）。
匹配规则：7–40 位十六进制词元，且是共享仓库全部 205 个提交（rev-list --all --reflog）中**唯一**提交的前缀才计入（64 位 sha256 不会被误计）。
逐条明细：`T44UA10_FIXED_SHA_REFERENCES.tsv`（4659 行：来源、类别、路径、行号、词元长度、旧提交、试运行中的新提交；不含行内容）。

## 1. 汇总
| 来源 | 类别 | 引用次数 | 文件数 | 不同提交数 | 其中 40 位完整 SHA |
|---|---|---|---|---|---|
| 315f229 | code | 13 | 3 | 4 | 7 |
| 315f229 | doc/log | 2993 | 397 | 204 | 893 |
| 315f229 | fixture | 7 | 3 | 4 | 6 |
| 315f229 | other(json/data) | 244 | 80 | 74 | 172 |
| 315f229 | registry/ledger | 487 | 38 | 21 | 482 |
| 315f229 | test | 38 | 10 | 8 | 11 |
| 7c3e4b7 | doc/log | 118 | 23 | 50 | 19 |
| 7c3e4b7 | other(json/data) | 123 | 44 | 34 | 97 |
| 7c3e4b7 | registry/ledger | 367 | 26 | 20 | 362 |
| formal-worktree:formal-20-modified | registry/ledger | 238 | 1 | 10 | 238 |
| formal-worktree:formal-ledger | registry/ledger | 31 | 26 | 3 | 31 |

### 测试 / fixture / 代码中的固定 SHA（315f229，逐文件）

| 文件 | 类别 | 引用的旧提交（完整/缩写） | 试运行中的新 SHA |
|---|---|---|---|
| scripts/phase3_formal_recheck_readonly.sh | code | 3a079d7(7), 7c3e4b7(40), c194df0(40) | 40fdba3, 852db61, b35f34c |
| scripts/phase3_independent_restore.sh | code | 3a079d7(40), c194df0(7), c194df0(40) | 852db61, b35f34c |
| scripts/phase3m_crypto_tests.py | code | 55d2885(40) | b8ff337 |
| tests/_legacy_closed_bars_9a4cb1d.py | test | 9a4cb1d(7) | 71cd134 |
| tests/fixtures_h3_contract/A_approved_exceptions.candidate.json | fixture | 9a4cb1d(40), aa5a98c(40), f4b7f32(40) | 40248dc, 71cd134, c713677 |
| tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json | fixture | 9a4cb1d(40), aa5a98c(40) | 71cd134, c713677 |
| tests/fixtures_morning1110/post_run_operator_record_c72ed7.json | fixture | 7c3e4b7(7), 7c3e4b7(40) | 40fdba3 |
| tests/gbv2_support.py | test | 9a4cb1d(40), aa5a98c(40), e04428e(40) | 07dd58a, 71cd134, c713677 |
| tests/test_gbv2_reference_prototype.py | test | 9a4cb1d(7), aa5a98c(7), f4b7f32(7) | 40248dc, 71cd134, c713677 |
| tests/test_h01_g01_v2_candidate.py | test | 61b014b(40), 9a4cb1d(7), aa5a98c(7), aa5a98c(12), aa5a98c(40) | 1419aa6, 71cd134, c713677 |
| tests/test_h3_contract_A_approved_exception.py | test | 9a4cb1d(7), aa5a98c(7), aa5a98c(40), e04428e(40) | 07dd58a, 71cd134, c713677 |
| tests/test_h3_contract_B_gate_baseline_v2.py | test | 9a4cb1d(7), aa5a98c(7), aa5a98c(40), e04428e(40) | 07dd58a, 71cd134, c713677 |
| tests/test_morning1110_data_gates.py | test | 9a4cb1d(7) | 71cd134 |
| tests/test_morning1110_review2.py | test | 9a4cb1d(7) | 71cd134 |
| tests/test_morning1110_review3.py | test | 81e4be5(7), c194df0(8), c194df0(40) | 4e05dca, 852db61 |
| tests/test_phase3_acceptance_defects.py | test | 3a079d7(7) | b35f34c |

### 正式工作树（非 DB 文件）中的提交引用

| 文件 | 来源清单 | 引用次数 | 不同提交 |
|---|---|---|---|
| reports/experiment_registry.jsonl | formal-20-modified | 238 | 1ade662, 1e931c3, 342930a, 66644ea, 79aa017, 7c3e4b7, b3ec1b5, b474562, f5d8b3c, fd6c61f |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtA_v1/chain.jsonl | formal-ledger | 1 | 79aa017 |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtA_v1/manifest.json | formal-ledger | 1 | 79aa017 |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtB_v1/chain.jsonl | formal-ledger | 1 | 79aa017 |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtB_v1/manifest.json | formal-ledger | 1 | 79aa017 |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtC_v1/chain.jsonl | formal-ledger | 1 | 79aa017 |
| reports/phase3c/challengers/fwd_us_mr_z_20_1.5_NVDA_filtC_v1/manifest.json | formal-ledger | 1 | 79aa017 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtA_risk1_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtA_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtB_risk1_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtB_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtC_risk1_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_filtC_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_risk1_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_mr_z_20_1.5_NVDA_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_trend_sma_20_50_SPY_risk1_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/provenance/fwd_us_trend_sma_20_50_SPY_v1.jsonl | formal-ledger | 1 | 7509f44 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtA_risk1_v1/chain.jsonl | formal-ledger | 2 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtA_risk1_v1/manifest.json | formal-ledger | 1 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtB_risk1_v1/chain.jsonl | formal-ledger | 2 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtB_risk1_v1/manifest.json | formal-ledger | 1 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtC_risk1_v1/chain.jsonl | formal-ledger | 2 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_filtC_risk1_v1/manifest.json | formal-ledger | 1 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_risk1_v1/chain.jsonl | formal-ledger | 2 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_mr_z_20_1.5_NVDA_risk1_v1/manifest.json | formal-ledger | 1 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_trend_sma_20_50_SPY_risk1_v1/chain.jsonl | formal-ledger | 2 | 1e931c3 |
| reports/phase3d/risk1/fwd_us_trend_sma_20_50_SPY_risk1_v1/manifest.json | formal-ledger | 1 | 1e931c3 |

## 2. 重点
- **测试（10 个文件，38 处）与 fixture（3 个文件，7 处）**：写死历史 SHA，重写后会失败或失去意义。最关键：H01/G01（9a4cb1d）、test_h01_g01_v2_candidate.py 与 test_h3_contract_A/B（aa5a98c、9a4cb1d 完整 SHA）、test_morning1110_review3.py（p1f13 版本化基线）、_legacy_closed_bars_9a4cb1d.py、test_phase3_acceptance_defects.py。
- **代码（3 个文件，13 处）**：scripts/phase3_formal_recheck_readonly.sh、scripts/phase3_independent_restore.sh（恢复流程按提交 SHA 校验 bundle）、scripts/phase3m_crypto_tests.py。
- **gate / ER / HOLD 登记：0 处提交 SHA**（只用内容哈希）→ 不受重写影响。
- **正式冻结文件 reports/experiment_registry.jsonl：238 处完整 SHA（10 个提交，含正式 HEAD 7c3e4b7）**；26 个正式账本文件 31 处。不得修改；重写后只能靠对照表解释。
- **文档/日志：315f229 中 397 个文件 2993 处**——各轮报告、MANIFEST、SHA256SUMS 的来源记录。
- 未映射引用：0e4b693、42994b4（reflog-only）各被引用 2 次。
- 本轮没有修改任何 SHA 引用。
