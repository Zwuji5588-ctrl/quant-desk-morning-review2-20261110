# Gate Baseline v2 —— 测试矩阵（全部在 tmp 沙箱 + 合成登记）

文件：`tests/test_gbv2_reference_prototype.py`（129 项）、`tests/test_h01_g01_v2_candidate.py`（30 项，见 H01_G01_V2_MIGRATION_PLAN.md）。辅助：`tests/gbv2_support.py`。

| 指令第三节要求 | 测试（项数） | 期望 |
|---|---|---|
| 1 v1 固定 9a4cb1d | C02 (1)、R05 (1)、P02 (1) | 非 9a4cb1d / 缺失 → E_PINNED |
| 2 v2 对应 aa5a98c | C01 (5：短/大写/None/空/不存在)、C03 (1：内容相同但提交为 f4b7f32)、C04 (1)、P02 | E_COMMIT / E_PINNED |
| 3 五个 gate 文件逐一 SHA256 | F01 (7，含 ER)、F02 (7)、W01 | E_TREE / E_FILE_SHA |
| 4 四个 ER 文件逐一 SHA256 | F01、F02、W01 er_*、H05 | 同上 / E_ER_REG |
| 5 v1→v2 只允许 run_builder_gated.py | P03 (1)、T01 (1)、T02 (4) | E_TRANSITION / E_WHITELIST |
| 6 完整提交 SHA | C01、C03 | E_COMMIT / E_PINNED |
| 6 文件路径白名单 | W01 (9：通配符、目录、..、绝对路径、多、少、ER 少/多、files/er_files 不一致) | E_WHITELIST |
| 6 每个文件 SHA256 | F01、F02 | |
| 6 gate_code_hash | H01、H02、H03 | E_GATE_HASH / E_GATE_REG |
| 6 ER hash | H04、H05、H06（.pth）、H07 | E_ER_REG |
| 6 gate_registry / ER 登记整条链 | K01 × gate_reg / er_reg（各 10 种损坏） | E_CHAIN / E_FAIL_CLOSED |
| 6 基线登记整条链 | K01 × baseline（10 种） | E_CHAIN |
| 6 登记最新记录 | H08（只看最新；最新错则失败） | |
| 6 版本号严格递增 | V01 重复、V02 跳号、V03 不从 1 开始、V04 非 int (4)、V05 递减 | E_VERSION |
| 6 previous commit 对应上一版本 | V06 (6：commit/version/record_hash 错、缺失、多键、v1 带 previous) | E_PREVIOUS |
| 7 缺失/损坏/未知字段策略 | K01（缺失、空、尾行无换行、空行、坏 JSON、篡改、乱序、seq 跳号重算、非对象、只断链重算）；U01 (10：三类记录多/少字段、未知 type、未知 schema)；H10 .pth 缺失 | 失败关闭 |
| 8 不因登记存在而通过 | H09（登记完整但针对 v1 代码）、F01/g01_v2c（改动后重新登记仍失败）、R02 | |
| 9 回滚必须产生新版本 | R01（v3 rollback 在沙箱通过）、R02 只重新登记、R03 就地改 v2、R04 改 v2 并重算整链、R05 截掉 v2、R06 重新声明 v1、R07 (6) 回滚记录严格性、R08 v1 内容标成 upgrade | 仅 R01 通过 |
| 10 只在临时目录 | Z01 (5：各参数指向正式路径)、Z02（非临时目录） | E_PATH |
| 11 与生产分离 / 不声称已集成 | Z03（生产代码不引用）、Z04（无 RELEASED）、P02（B 清单仍是 CANDIDATE） | |
| 状态不得 ADOPTED | S01 (5) | E_STATUS |

合计 129 项全部通过（GREEN_RUN.log）；17 个原型变异全部被杀死（RED_RUN.log）。

唯一的“通过”组合：P01（v2 代码 + v1/v2 基线 + 匹配登记）、R01（沙箱中 v3 回滚记录）、H08 中间状态、g01_v2c 回滚；这些都只是合成登记上的核验结果，**不是放行路径，不涉及 HOLD**。
