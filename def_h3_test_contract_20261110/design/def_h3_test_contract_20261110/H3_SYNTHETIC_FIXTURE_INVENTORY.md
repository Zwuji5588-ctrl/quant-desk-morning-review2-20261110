# 合成夹具清单（全部为合成数据，不含正式数据/登记/DB）

## 1. 提交在仓库中的夹具与辅助文件
| 文件 | sha256 | 用途 |
|---|---|---|
| `tests/fixtures_h3_contract/A_approved_exceptions.candidate.json` | `86446b8173ea197bdfb25bb6623473673be8e9ce1e4aba86f57d36dfb19bc804` | 方案 A 候选例外清单（CANDIDATE - NOT ADOPTED） |
| `tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json` | `dbbd0bbea2d24f6657e5fee0546d91bba9075af12c1816bc682aa04dd7732854` | 方案 B 候选 gate-baseline v2（CANDIDATE - NOT ADOPTED） |
| `tests/h3_contract_support.py` | `2707a39498cc1b17dd03d2bfecb62b5646862ad1866bcbccc3b78974d17c203c` | 共享辅助模块（不被收集为测试）：独立哈希公式、Iso 隔离副本、严格链读取 |

## 2. 运行时在 pytest `tmp_path` 中生成（测试结束即丢弃）
| 夹具 | 生成者 | 内容 |
|---|---|---|
| `iso_root/`（隔离门禁副本） | `h3_contract_support.Iso` | 5 个门禁文件 + ER 文件，来自工作树或指定提交（`git show`，只读） |
| 合成 `.pth` | `Iso` | 固定字节 `SYNTHETIC_PTH_BYTES`；ER hash 中的 `.pth` 用它代替正式 venv 路径（monkeypatch `PTH`） |
| 临时 `gate_registry.jsonl` / `entry_restriction_registry.jsonl` | `Iso.register_gate/register_er/register_both` | 用 `failstop.chain_append` 按登记脚本字段格式写入；用于情形 2–6 |
| 损坏/缺失登记变体 | case5 测试 | 删除、清空、尾行截断、中间行篡改、无 lock 记录 |
| 合成 `hold_registry.jsonl` | `SCEN[...]`（8 个场景） | 见 H3_PHASE3J_3K_TEST_RECONTRACT.md |
| `older_chain.jsonl` | 场景 4b | 另一条更早的链，用于重放 |
| `offline_checkpoint.json` / `hold_checkpoint.json` / `checkpoint.json` | 场景 5 | 模拟“与链尾完全匹配”的检查点（signed_by 标注 SYNTHETIC） |
| `fresh_copy/reports/phase3k`, `phase3d` | `_harness` | 全新空目录；断言其不在 `/workspace/quant-desk` 之下 |
| `run/`（orders.jsonl、fills.jsonl、continuity_gate.json） | `_Run` + `Sink` | 订单/成交事件汇；阻断时必须不存在 |
| 假模块 | `_harness` | qd_ledger_guard、ledger_perms、builder_paper、paper.*、continuity_gate、common.path_isolation（只在 sys.modules 中 monkeypatch） |

## 3. 未使用 / 未创建
- 没有复制、打开或读取正式 `db/desk.sqlite`（含只读）；没有创建任何合成 SQLite DB。
- 可选的“手工合成 DB 覆盖 wpr/wpo 两个正式库拒绝测试”**未实现**（指令为可选项）；这两个测试仍被 deselect、未运行。
- 没有读写正式 HOLD / gate / ER 登记（门禁测试只用 `git show` 读取提交中的代码文件）。
