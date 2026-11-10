# Gate Baseline v2 —— 正式集成接口与迁移步骤（设计，**未实施**）

- 指令：`INSTRUCTION_GATE_BASELINE_V2_PREP_20261110.txt`（sha256 1f955add…043d0），已全文阅读。
- 分支：`sprint/gate-baseline-v2-prep-20261110`（自 61b014b），worktree `/workspace/quant-desk-gbv2`。时间：2026-11-10 北京时间（UTC+8）。
- 状态：方案 B 仍为 **CANDIDATE**；本文件只是设计。**没有写任何正式登记，没有修改正式闸门，没有合并。**

> 本工作包完成不代表 B 已正式采用，不代表 H3 已部署，不代表第三阶段验收通过。

## 1. 目标
用“版本化 gate-baseline 登记”取代 H01/G01 的“与 9a4cb1d 逐字节一致”硬冻结：任何门禁/ER 代码变化都必须以**新版本记录**的形式出现，带完整批准提交 SHA、逐文件 SHA256、批准引用；工作树、gate_registry、entry_restriction_registry 三者必须与**最新版本**一致；任何不一致失败关闭。

## 2. 数据模型（新增一个登记文件，未来位置建议 `reports/gate_baseline/gate_baseline_registry.jsonl`，**本轮未创建**）
每行一条 hash 链记录（与 failstop 相同的链格式：seq / ts_utc / prev_hash / hash），字段**恰好**为：

| 字段 | 规则 |
|---|---|
| type | 恒为 `gate_baseline`；其他类型 → 拒绝 |
| schema | 恒为 `gate_baseline/v1-reference`（正式实现时另定，必须显式） |
| version | 纯 int；序列必须是 1,2,3,…（不重复、不跳号、不递减） |
| status | 本阶段只接受 `CANDIDATE`；`ADOPTED` 需用户单独批准后由正式实现定义 |
| commit | 40 位小写完整 SHA；该提交中 9 个（去重 7 个）文件内容的 sha256 必须与记录一致 |
| previous | v1 为 null；vN 为 `{version: N-1, commit: v(N-1).commit, record_hash: v(N-1).hash}`，键恰好这三个 |
| reason | `initial_frozen_baseline`（仅 v1）/ `upgrade` / `rollback` |
| rollback_to_version | 仅 reason=rollback 时为 int，且 ≤ N-2；文件必须与目标版本完全相同 |
| approved_changes | 显式路径列表，必须**恰好等于**相对上一版本的实际变化；v1 为空 |
| approval_ref | 非空 |
| files | 恰好 5 个已登记 gate 文件 → sha256 |
| er_files | 恰好 4 个 ER 文件 → sha256（与 files 重叠部分必须相等） |
| gate_code_hash | 必须等于按 files 重算（公式同 run_builder_gated.gate_code_hash） |

固定锚点（PINNED）：v1 = 9a4cb1db8b84df4bbb8f5a5bdd171b50e64e44c7，v2 = aa5a98c331fa413487ef0ff0f4fef736ded00564；登记中必须包含这两个版本。
固定转移：v1→v2 只允许 `scripts/run_builder_gated.py` 变化。

## 3. 核验流程（参考原型 `reference/gate_baseline_v2/gbv2_reference.py` 已实现，仅在 tmp 运行）
1. 路径：全部输入必须在临时目录，且不在 /workspace/quant-desk 内（原型限制；正式实现会改为正式路径 + 只读打开）。
2. 基线登记整链严格校验（存在、非空、换行结尾、无空行、JSON 对象、seq 连续、prev_hash 链接、hash 重算）。
3. 字段/类型/schema 严格；未知字段、缺失字段、未知类型 → 拒绝。
4. 版本序列 1..N；固定版本存在且提交匹配；previous 精确指向上一版本记录（含 record_hash）。
5. 每个版本：完整 SHA、白名单、提交内容 sha256 == 记录、gate_code_hash 重算、approved_changes == 实际变化、固定转移、回滚规则（内容等于更早版本必须声明为 rollback 并指向该版本）。
6. 工作树 7 个文件 == 最新版本；工作树 gate_code_hash == 最新版本。
7. gate_registry 整链严格 + 字段严格（布局同 phase3j_register_gate.py）+ 最新 gate_lock 的 gate_code_hash 与 file_sha256 == 工作树 == 最新版本。
8. entry_restriction_registry 整链严格 + 字段严格（布局同 phase3k_register_er.py）+ 最新记录 er_code_hash == ER hash(工作树 + .pth)、file_sha256（ER 文件 + .pth 路径键）== 工作树/.pth/最新版本、gate_code_hash == 最新版本。
9. 任何异常 → 失败关闭；“登记存在”从不单独构成通过条件。

## 4. 回滚
回滚到旧代码 = 追加新版本（例：v3，reason=rollback，rollback_to_version=1，commit 指向含 v1 内容的提交，approved_changes = 实际变化），然后按新代码重新登记 gate/ER。以下均失败：只改回代码并重新登记（无新版本）；就地修改 v2；修改 v2 后重算整条链（v2 固定提交内容不符）；截掉 v2（固定版本缺失）；重新声明 version 1；把 v1 内容标成 upgrade。

## 5. 正式集成接口（建议，需用户批准后另立工作包）
- `scripts/gate_baseline_check.py`（新）：只读核验，退出码 0/非 0；`run_builder_gated.py` 在 HOLD 检查之后、写窗口之前调用（失败 → 所有版本 WAITING_DATA，fail closed）。**本轮不实施**（会改正式闸门）。
- `scripts/gate_baseline_register.py`（新）：仅追加；需要显式 `--approval-ref` 与完整 SHA；拒绝 status=ADOPTED 以外的升级路径直至用户批准。**本轮不实施**（会写正式登记）。
- H01/G01 迁移见 `H01_G01_V2_MIGRATION_PLAN.md`。

## 6. 迁移步骤（每步需用户单独批准）
1. 用户决定是否采用 B（D-1）；2. 评审 schema 与固定锚点；3. 在隔离副本里实现生产版核验器与登记脚本（含测试）；4. 由用户批准写入 v1、v2 两条正式基线记录（v2 指向 aa5a98c）；5. 在正式 gate/ER 登记中按 v2 代码重新登记（需 H3 正式部署批准）；6. 闸门接入核验；7. H01/G01 按迁移计划处理；8. 全量回归。

## 7. 已知限制 / 开放问题
- 与 DEF-H1/H2 同类：hash 链无外部锚点。固定 v1/v2 提供了部分锚点（截掉 v2 或改写 v1/v2 可被发现），但 **v3 及以后版本的截尾/整链重写**仍无法仅靠本地文件发现 → 需要外部锚点（与 H1/H2 一并设计）。
- 正式 gate_registry / ER 登记中历史记录的实际类型与字段集合**未读取、未核验**（NOT_VERIFIED）；参考原型对所有记录采用严格字段集，正式落地前需确认历史记录是否全部符合，否则需要显式的“历史 schema 版本”策略（仍须失败关闭）。
- 正式 ER 登记中 .pth 路径键为正式 venv 路径；原型用合成 .pth 路径键。
