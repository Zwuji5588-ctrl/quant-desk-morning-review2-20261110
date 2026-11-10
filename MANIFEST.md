# 归档：Gate Baseline v2 集成准备与合成 DB 补测，供 ChatGPT 独立审阅

- 本分支 `archive/gate-baseline-v2-prep-20261110` 是**孤儿提交**（无父提交、与其他分支无共同祖先）；只上传扫描过的文件快照，本地历史未推送。
- 本地来源：分支 `sprint/gate-baseline-v2-prep-20261110`，tip `5c8b7eb7ffa89933491b78105b99556603f33c1e`，基于 H3 测试契约 tip `61b014be78166d23f6c4680a7d81c37a5d40cde8`（DEF-H3 修复 aa5a98c 之上）；两者与各自归档（88d2618、1e25f78）已核对一致且未被改动。
- 本地提交：1ddbef7 测试先行（骨架原型，红）→ 88276e7 参考原型 → 045bbf6 Z02 修正 → 07dadae 杀死存活变异 → 3e60f49 交付物 → 5c8b7eb SHA256SUMS。
- **无生产代码改动**：scripts/、src/ 与 61b014b、aa5a98c 均无差异；原有 35 个 tests/ 文件逐字节一致；旧脚本未改。
- 本地 zip 包：`/workspace/gate_baseline_v2_prep/gate_baseline_v2_prep_pack_20261110.zip`，sha256 `8e0ec32584a6be61ff63744f25bd0b77bf7664bb1b7a519176fc24fdf0711321`（zip 不上传）。

## 内容
- `instruction/`：指令原文及 sha256（1f955add…043d0）。
- `gate_baseline_v2_prep_20261110/`：与本地 tip 对应路径逐字节相同：
  - `reference/gate_baseline_v2/`：参考原型（REFERENCE ONLY，CANDIDATE，仅 tmp + 合成登记）；
  - `tests/test_gbv2_reference_prototype.py`（129）、`tests/test_h01_g01_v2_candidate.py`（30）、`tests/test_wpr_wpo_synthetic_db.py`（17）、`tests/gbv2_support.py`；
  - `design/gate_baseline_v2_prep_20261110/`：10 个必需交付物 + SUMMARY、RED/GREEN 日志、wpr/wpo 合成证据、正式前后检查、工具、包内 SHA256SUMS。
- `upload_checks/`：上传前扫描、扫描脚本、本地包 sha。
- `ARCHIVE_SHA256SUMS`：全部文件 sha256（不含其自身）。

## 不含
任何 .sqlite / WAL / SHM / 数据库（合成库由代码在测试时生成）、real_holdings、快照、凭证、正式登记文件。

## 状态
B 仍为候选（CANDIDATE），**未采用、未正式登记、未合并、未修改正式闸门**。本工作包完成不代表 B 已正式采用，不代表 H3 已部署，不代表第三阶段验收通过。
