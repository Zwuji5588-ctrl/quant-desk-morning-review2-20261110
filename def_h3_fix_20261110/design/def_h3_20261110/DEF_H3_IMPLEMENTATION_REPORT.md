# DEF-H3 隔离修复实施报告（U-05 已批准）

- 指令：`/workspace/def_h3/INSTRUCTION_DEF_H3_20261110.txt`，sha256 `e5426c244c2c2aaddbf7fb86b17b733b5bbc754623db0a70f957ee845005f188`。已全文阅读，逐节执行。
- 分支：`sprint/def-h3-fail-closed-20261110`。用独立 worktree `/workspace/quant-desk-def-h3` 建立，起点是整改设计 tip `e04428e2d32291d75948f265b075e90bd8793770`。
- 时间：2026-11-10 13:41 起（北京时间，UTC+8）。日志内时间均为 UTC。
- 最终状态：H3 隔离修复完成；正式系统仍是 HOLD。没有合并，没有 RELEASE，没有运行正式 Builder。

## 1. 只读基线核对（第二节）

结果见 `logs/00_baseline_readonly_check.log`。

- e04428e、3b715fe、7c3e4b7 三个提交都存在，提交说明与预期一致。
- e04428e 与 3b715fe 在 `src/`、`scripts/`、`tests/`、`config/` 下差异文件数为 0。
- 行号表 `SOURCE_FILE_AND_LINE_MAP.md` 第 42–44 行与源码一致：
  - 3b715fe：`_latest` 在第 33 行，`hold_state` 在第 41 行；`hs = hold_state()` 在第 140 行；`LG.issue(scope="full")` 在第 153 行。
  - 7c3e4b7（正式）：对应位置为第 33、41、105、118 行。
- 正式代码 `run_builder_gated.py` 的 sha256 为 `2ef2fdea…089c`；3b715fe 版本为 `c2594c58…6756`。两者 `hold_state` 实现相同，但文件整体不同（正式版少 50 行）。
- 正式工作区：HEAD 7c3e4b7（master），20 个已跟踪修改文件。开工前做了 sha256 快照（`/workspace/def_h3/work/formal_modified_sha_before.txt`）。没有对它们做 clean、stash、reset 或 restore。
- 新 worktree 创建后 `git status` 干净；没有遇到停止条件。

## 2. 缺陷与修复

**缺陷**：`hold_state()` 只解析最后一条 `type=hold` 记录，不校验哈希链。在合法 HOLD 后追加一行未链接的 RELEASED，入口就判为 RELEASED。

**修改范围**：只改 `scripts/run_builder_gated.py`，新增 54 行、改动 4 行。

1. 新增 `hold_chain_status(path) -> (verdict, detail)`，从创世记录开始整链校验，只用于诊断。规则：
   - 文件必须是 UTF-8，以 `\n` 结尾；
   - 按 `\n` 切分的行数必须等于 `splitlines()` 的行数，用来防止 `\r` 等分隔符让正式校验器多数出记录；
   - 不允许空行、首尾有空白的行、不完整的尾行；
   - 每条记录的字段集合必须恰好是 `type/state/by/seq/ts_utc/prev_hash/hash`，可选 `note`；
   - `type == "hold"`，`state` 只能是 HOLD 或 RELEASED；
   - `seq` 等于所在位置；`prev_hash` 等于前一条的 hash（创世为 64 个 0）；`hash` 等于 `failstop._sha(去掉 hash 的记录)`；
   - 然后再调用正式的 `failstop.chain_verify`，要求 `ok is True`，且记录数、tip hash 与内存校验完全一致（两次读取之间文件被替换会被发现）；
   - 任何异常都返回 `INVALID:error`。
   - 结论只有三种：`VALID_HOLD`、`VALID_RELEASED_UNCONFIRMED`、`INVALID:<原因>`。
2. `hold_state()`：签名不变（无参数，返回 str）。现在**永远返回 "HOLD"**。它会调用 `hold_chain_status` 并把结论存进模块变量 `LAST_HOLD_CHAIN`，只用于日志；结论无论是什么，都不会让返回值变成 RELEASED。
   - 完整重算、形式合法的 RELEASED 链（`VALID_RELEASED_UNCONFIRMED`）也是 HOLD。原因：本机哈希链不能证明用户授权，而离线检查点（DEF-H1/H2）还没有实施。
   - 本包**没有实现**任何检查点或放行路径，也没有预留“检查点通过即放行”的开关。
3. `gated()` 新增一行日志：`OPERATOR_HOLD … hold_chain=<结论> <详情>`，写入运行日志。`continuity_gate.json` 的字段不变。

**明确未改动的部分**：

- `LG.issue(scope="full")` 的 verify 条件原样保留，仍包含 `hold_state() == "RELEASED"`，修复后它恒为假，等于第二道闸。
- 没有新增任何命令行参数或环境变量。
- `_latest` 原样保留，ER 登记仍在使用它。
- `classify_blocked_result`、`main()` 返回值、QD_* 拒绝逻辑、path isolation 都没有改。

**接口兼容性**：调用者只有本文件的 `gated()` 和 `phase3k_register_er.py`（`--hold` 时调用 `G.hold_state() != "HOLD"`）。两者都兼容，不需要改接口，没有触发停止条件。

**关于“阻断时不调用 Builder”的解释**：入口结构是 `main()` → `BP.main()`（Builder 外壳：取数、写运行目录）→ 被包装的 `gated()`。HOLD 时：

- 锁定的账本执行器（`shadow_runner.run_all_gated` 原函数，负责信号、订单、成交）调用 0 次；
- `LP.unlock` 调用 0 次，`LG.issue(full)` 调用 0 次，不产生订单或成交；
- 所有版本记为 WAITING_DATA。

这与修复前的 HOLD 行为完全一致（例如正式记录里的 11-09 运行 id 36 就是这样）。`BP.main()` 外壳本身仍会运行。若要求外壳也不运行，需要改变 `main()` 的行为和运行目录产物，属于接口变化，本包按指令**没有扩大范围**，列为待决事项。

## 3. 代码与登记文件的 hash 对照

| 对象 | 修复前（3b715fe / e04428e） | 修复后（4fc8781） |
|---|---|---|
| `scripts/run_builder_gated.py` sha256 | `c2594c584d079fb4185395393a80514fd1fbdb05b7bc1c138eb4022e1fbd6756` | `d342c4ad0184d54b737cbba150b755502d56339adfa16184cec74fa79f0047e5` |
| gate_code_hash（GATE_FILES） | `3527f37be5b81b38a1a0e7f9e32ea93fbbf27e483cd62bfb2182f1f76d8faf29` | `d6ae746257c1742c0a0137f67d219cc1f2ac7465319c40a9da416cabcdd704be` |
| er_code_hash（ER_FILES + .pth） | `59564a9067a87cd312aa58466a9ddb001d94264d2b29ee788548b53b514b27c8` | `f75143fbecd2189072681a19a490c5fd45c6d99070dac5d9b5946775d27e11e4` |
| 正式 gate_registry 最新 gate_lock | `523e1694…fc42`（对应正式 7c3e4b7 代码，**未修改**） | 未修改 |
| 正式 ER 登记最新 lock | `9b6e08ce…13bf3`（**未修改**） | 未修改 |

- 上表的 gate 和 ER hash 只在临时副本中计算和登记（`logs/30_gate_er_rehearsal.log`）。
- er_code_hash 包含正式 venv 中 `.pth` 文件的字节：只读读取，没有修改。
- 正式 4 个登记文件演练前后的 sha256 完全相同：
  - gate `2f3fcf5c…40f1`
  - ER `fe9bb521…47b0`
  - HOLD `4a2a2ddb…7c19`
  - schedule `0302b3c7…15ee2`
- 注意：修复基于 3b715fe 代码线，与正式 7c3e4b7 的 `run_builder_gated.py` 不是同一个文件。将来如要部署到正式环境，需要移植到正式代码线，并做正式登记；这需要用户另行批准，本包没有做。

## 4. 测试结果概要（详见 DEF_H3_BASELINE_COMPARISON.md）

| 运行 | 提交 | 结果 | 退出码 |
|---|---|---|---|
| 红灯（最终测试文件 + 未修复入口） | 4fc8781 + 覆盖 e04428e 的入口文件 | 67 failed / 16 passed | 1 |
| 红灯（第一版测试） | 40a293b | 59 failed / 16 passed | 1 |
| 绿灯（最终） | 4fc8781 | 83 passed | 0 |
| 全量 pytest 基线 | e04428e | 393 passed, 3 xfailed, 2 deselected | 0 |
| 全量 pytest 修复后 | 4fc8781 | 474 passed, **2 failed**, 3 xfailed, 2 deselected | 1 |
| 闸门 / HOLD / DSR 子集 基线 → 修复后 | e04428e → 4fc8781 | 222 passed → 220 passed + **2 failed**（同样两项） | 0 → 1 |
| 变异测试第 2 轮 | 4fc8781 | 24 个变异全部杀死 | 0 |
| 原始 H3 复现 | 修复后 | h1/h2/h3 入口断言失败，即缺陷不再复现 | 1（预期） |
| 原始 H3 复现 | 基线 | 4 passed，缺陷存在 | 0 |
| 独立全新重建 | 4fc8781 | H3 83 passed；复现同上；合法重算 RELEASED 仍为 HOLD | 0 |

两项失败都是**已知冲突**，没有修改它们，需要用户裁决：

- `test_morning1110_data_gates.py::test_h01_registered_gate_files_unchanged_from_baseline`
- `test_morning1110_review2.py::test_g01_registered_gate_files_unchanged_from_baseline`

这两项要求 `run_builder_gated.py` 与 9a4cb1d 字节完全相同，任何 H3 修复都必然让它们失败。

## 5. 安全边界声明

- 只修改了隔离分支中的 `scripts/run_builder_gated.py`，并新增 H3 测试和 `design/def_h3_20261110/`。
- 以下全部没有修改：正式工作区、正式 HOLD、gate_registry、entry_restriction_registry、schedule_registry、账本、SQLite、pending 订单、模拟账户。
- 没有运行正式 Builder 或任何例行任务；没有合并；没有写入 RELEASED（只在临时副本的合成链中写过测试用 RELEASED）。
- 没有连接真实交易接口，没有下单、转账或付费，费用 $0；没有读取或索要任何密钥。
- 没有改动其他缺陷的代码（B1/B2/B3、H1/H2、A2/A3、R3-2、P4、P5、P6）。
  - 副作用说明：由于入口恒为 HOLD，原 H1（尾部截断回退）和 H2（整份重新生成）在 **Builder 入口层面**也不再能放行。但 H1/H2 本身（无外部锚点）没有修复，brief_facts 等其他读取方行为不变。
- 有两个原有测试按停止条件**没有运行**：`test_wpr_official_path_refused` 和 `test_wpo_official_db_refused`。它们以 mode=ro 打开正式 desk.sqlite，而指令禁止测试访问正式数据库。基线和修复后使用完全相同的 deselect，两项都与 H3 代码无关。
- 原有的 phase3j/phase3k 脚本式闸门测试（`phase3j_gate_tests.py`、`phase3k_tests.py`、`e2e_sim.py`、`phase3k_rerun_3j.py`）同样**没有运行**：它们通过 `phase3f_run_tests.fresh()` 复制正式 `/workspace/quant-desk/db/desk.sqlite`，并在正式工作区做探测，属于停止条件中“测试需要访问正式数据库”。冲突的静态分析见 DEF_H3_BASELINE_COMPARISON.md 第 4 节。

## 6. 已知限制

1. 同一权限域问题仍然存在：box 用户有 NOPASSWD sudo，可以直接改回入口代码并重新登记。本修复防的是“改 HOLD 文件”这类攻击，防不了“改代码再改登记”；这属于 H1/H2 和 P6 的范围。
2. 由于恒为 HOLD，在 H1/H2 离线检查点实施并验收之前，**没有任何合法的放行途径**。这是本包有意的设计，见 USER 决策 U-06。
3. 现有“放行后应产生成交”的正向对照测试在新语义下必然失败（未运行，见上），需要用户决定如何处理。
4. HOLD 时 `BP.main()` 外壳仍运行，即取数和写运行目录，行为与修复前相同。
5. 修复基于 3b715fe 代码线，没有移植到正式 7c3e4b7。

## 7. 变更文件清单

见 `DEF_H3_CHANGED_FILES.md`。

## 8. 必答问题

| 问题 | 回答 | 依据 |
|---|---|---|
| 未链接 RELEASED 是否被阻断？ | **是**。结论 INVALID:fields，入口 HOLD；执行器 0 次，full 写窗口 0 次 | 测试 3、19、20；红灯中修复前为 RELEASED |
| 完整重算哈希的 RELEASED 是否仍被阻断？ | **是**。结论 VALID_RELEASED_UNCONFIRMED，入口仍 HOLD；有检查点文件（缺失、不匹配、损坏、甚至“匹配”）时也一样 | 测试 15/15b/16/17/18/18b、19、20；独立重建第 3 步 |
| HOLD 链损坏是否失败关闭？ | **是**。以下 14 类全部为 INVALID 并 HOLD：hash、prev、seq、删除、重排、复制、空、缺失、尾部不完整、中间损坏、未知状态、空行、`\r`、字段，以及校验器异常 | 测试 4–14 和 x_*、fault_* |
| Builder 是否在阻断时完全不执行？ | 锁定的账本执行器（信号、订单、成交）**0 次**；无 unlock；无 full 写窗口；无订单或成交文件。`BP.main()` 外壳（取数、写 WAITING_DATA 记录）仍运行，与修复前 HOLD 行为相同；是否也要禁止它是待决事项 | 测试 20/20c/20d |
| LG.issue 是否无法旁路？ | **是**。HOLD 时 full 窗口不会被请求；即使首次判定被伪造为 RELEASED，`LG.issue(full)` 的 verify 也会重新调用 `hold_state()` 并拒绝 | 测试 19/19b；变异 M24 被杀死 |
| gate_lock / ER 是否只在临时副本中演练？ | **是**。只在 `mktemp` 目录中进行，结束后删除，没有复制回正式目录 | `logs/30_gate_er_rehearsal.log` |
| 正式登记文件是否完全未修改？ | **是**。4 个登记文件演练前后 sha256 相同；结束时再次核对也相同 | `logs/30`、`logs/70` |
| 正式 HOLD、账本、pending 订单、账户是否完全未修改？ | **是**。HOLD `4a2a2ddb…`（1 条 HOLD，RELEASED 0 条）；32 个账本加补充账本 OK；pending 8 笔；两个账户各 10000；orders 0、positions 0；desk.sqlite `ce27d1df…`；db 目录列表前后一致；20 个修改文件的 sha256 前后一致 | `logs/70`、`logs/71` |
| 正式 Builder 是否完全未运行？ | **是**。builder_paper 最新记录仍是 id 36（2026-11-09T22:42:41Z） | `logs/70` |
| 是否有任何费用？ | **没有，$0**。只从 PyPI 免费安装了 ruff、pyflakes、bandit，装在 `/tmp` 下的独立 venv，正式 .venv 未动 | — |
| 是否存在未解决的测试差异？ | **有 2 项**：test_h01 和 test_g01（登记闸门文件冻结守卫，PASSED → FAILED）。另有正向放行对照测试在新语义下必然失败（未运行），以及 2 项访问正式数据库的测试未运行。详见基线比较报告 | DEF_H3_BASELINE_COMPARISON.md |
