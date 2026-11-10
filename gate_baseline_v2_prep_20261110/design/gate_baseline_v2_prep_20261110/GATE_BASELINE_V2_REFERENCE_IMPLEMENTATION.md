# Gate Baseline v2 —— 参考实现说明（REFERENCE ONLY）

| 项目 | 值 |
|---|---|
| 文件 | `reference/gate_baseline_v2/gbv2_reference.py`（sha256 98f76bbb494126a5d6b67cee63d7ba9b1712f5469f5e43eaf62b151d2f2cda73）、`reference/gate_baseline_v2/README.md` |
| 位置 | 仓库顶层 `reference/`，与 `scripts/`、`src/` 分开；生产代码不导入它（测试 Z03 用 `git grep` 核实） |
| 入口 | `verify_gate_baseline(*, root, baseline_registry, gate_registry, er_registry, pth, git_show) -> list[str]`（空 = 通过） |
| 运行范围 | 只接受系统临时目录下的路径，拒绝 /workspace/quant-desk（E_PATH，测试 Z01/Z02） |
| B 状态 | 只接受 status == "CANDIDATE"；"ADOPTED" 等一律 E_STATUS（测试 S01） |
| 对正式环境的作用 | 无：不写正式登记、不改正式闸门、不读正式 HOLD/DB |
| RELEASED | 源码中不含 RELEASED / hold_registry（测试 Z04） |

## 1. 依赖与独立性
- 只依赖标准库；hash 链校验**独立实现**（与 `paper.failstop._sha` 公式相同），并比 `failstop.chain_verify` 更严格：额外要求 seq 从 0 连续、换行结尾、无空行、每行为 JSON 对象（测试 K01 的 `seq_gap_rehashed` 证明 failstop 本身会接受该篡改，原型拒绝）。
- 读提交内容通过注入的 `git_show(commit, path)`（测试中为只读 `git show`）。
- 测试侧记录构造器在 `tests/gbv2_support.py`，与原型分离（避免“自己生成自己核验”）；gate/ER 合成登记照抄正式登记脚本的字段布局，值为合成。

## 2. 错误码
E_PATH 路径不在临时目录或位于正式工作区；E_CHAIN 链损坏；E_SCHEMA 未知/缺失字段、未知类型/schema/reason、approval_ref 缺失；E_STATUS 非 CANDIDATE；E_VERSION 版本序列；E_COMMIT 非完整 SHA 或提交不可读；E_PINNED 固定版本 v1/v2 不符或缺失；E_PREVIOUS previous 不精确；E_WHITELIST 白名单/显式路径；E_FILE_SHA 记录 sha 与提交内容不符或格式错；E_GATE_HASH 记录 gate_code_hash 与重算不符；E_TRANSITION approved_changes 与实际变化不符、无变化的新版本、v1→v2 越权变化；E_ROLLBACK 回滚规则；E_TREE 工作树与最新版本不符；E_GATE_REG / E_ER_REG 最新登记记录不符；E_FAIL_CLOSED 其他异常。
结构性错误（E_PATH、E_CHAIN、E_SCHEMA 的结构部分、E_VERSION）立即中止并只返回该错误；语义错误累积返回。

## 3. 未知字段策略（显式）
基线、gate_lock、entry_restriction_lock 三类记录都采用**精确字段集**；多一个或少一个字段、未知 type、未知 schema → 拒绝（失败关闭）。这是有意的“默认拒绝”，正式落地前需要确认正式登记中的历史记录形态（见集成设计第 7 节）。

## 4. 红/绿证据
- RED-0：测试先行提交 1ddbef7 中原型是“登记存在即通过”的朴素骨架 → 144 失败 / 28 通过（28 = 16 项 wpr/wpo + 12 项不依赖原型判定的项）。
- 绿灯（07dadae）：176/176 通过。
- 变异（RED-M01…M17，每个关闭原型中的一项检查）：17/17 被至少 1 项测试杀死；见 RED_RUN.log。
- 中途调整（如实记录）：
  1. 88276e7：`test_g01_v2c_v2_file_modified_fails_even_if_reregistered` 原先要求“没有 E_GATE_REG/E_ER_REG”，但原型同时把登记与最新基线比对，因此重新登记后也会报 E_GATE_REG；改为只断言 E_TREE（核心原因）。
  2. 045bbf6：Z02 原先用被测代码所在目录作为“非临时路径”，在 /tmp 归档副本中不成立，改用固定的非临时路径。
  3. 07dadae：第一轮变异有 3 个存活（M01 只断链、M17 显式路径、W02 别名解析），新增/收紧断言后全部杀死。
