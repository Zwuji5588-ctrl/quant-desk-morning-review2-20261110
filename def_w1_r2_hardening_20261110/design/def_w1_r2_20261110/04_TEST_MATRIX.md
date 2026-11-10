# DEF-W1 完整测试矩阵（最终全量）
| 集合 | 数量 | 结果 |
|---|---|---|
| DEF-W1 原 48 项（test_def_w1_hardlink_protection.py） | 48 | 48 PASSED（未删除/削弱；E4 增加 `os.rmdir(official.parent)`，见下） |
| R2 新增（test_def_w1_r2_hardening.py：A1–A4、B1–B3、C1–C8、D1–D7、E1–E4、N1–N7、S1） | 34 | 34 PASSED |
| 快照元数据（SNAP1–SNAP7） | 7 | 7 PASSED |
| GBv2 wpr_wpo_synthetic（含 F01-new、P2b） | 17 | 17 PASSED |
| path_isolation（含重设计的 sanitize） | 10 | 10 PASSED |
| **合计 DEF-W1 相关** | **116** | **116 PASSED** |

## E4 修改披露（`w1_E4_modification.diff`）
W1 E4（“未安装”时允许迁移）原先只删除正式文件；在 R2 规则“文件缺失而目录存在 = 不确定 → 拒绝”下，“未安装”定义为文件和目录都不存在，因此 E4 增加 `os.rmdir(official.parent)`。断言未放宽（仍要求迁移成功）。这是对既有测试前提的修改，特此披露。
