# 第三阶段缺陷整改设计（PHASE3_DEFECT_REMEDIATION）

> 本轮只做设计。没有修改任何生产代码，没有运行任何正式任务，正式库、账本、HOLD、pending 订单和账户都没有改动。
> 基线：设计分支 `sprint/remediation-design-20261110` 从 3b715fe 分出。行号见 `SOURCE_FILE_AND_LINE_MAP.md`。
> 复现证据：`evidence/R01_phase3_repro_on_3b715fe_final.txt`（20/20 复现当前行为）、`evidence/R02_hold_entry_repro_on_formal_7c3e4b7.txt`（正式代码 11/11 复现）、`evidence/E01_scheduler_behavior_readonly.txt`（调度器只读证据）。
> 复现测试在 `repro/test_repro_phase3_current_behavior.py`。它们断言的是**当前**行为：修复落地后应当变红，变红时应改写为正向测试，不能删除。

---

## DEF-B1 brief_lookup 不传播一致性状态

**当前行为**
- `brief_lookup.py` 只核对文件 sha256（3b715fe:scripts/brief_lookup.py:14-17）。registry 记录里 `consistency.status` 为 INCONSISTENT 或 NOT_VERIFIED 时，仍返回 `"status":"通过"`、exit 0。`--path-only` 也照样打印路径、exit 0。
- 不校验 registry 的哈希链：把 INCONSISTENT 手改成 CONSISTENT（不重算 hash）仍然“通过”。
- registry 某行 JSON 损坏时进程崩溃（Traceback，exit 1，stdout 为空）。这算失败关闭，但不是结构化结果。
- 旧记录（正式 registry 现有 2 条，由 7c3e4b7 的旧 save_brief 写入）**没有 consistency 字段**，目前一律“通过”。
- 同一 run 有多个版本时取最后一条；即使较早的版本是 CONSISTENT，也不会回退去用它（这一点符合目标）。

**复现证据**：R01 中 `test_cur_b1_*` 7 项全部 PASS；R02 在正式 7c3e4b7 代码上同样 PASS（brief_lookup 是同一个 blob 5ab8621d）。

**根本原因**：brief_lookup 写于 Phase 3i，比 review2 的一致性字段早，“通过”的定义只有 sha 一致。registry 虽然是哈希链，读取方从来不调用 `chain_verify`。

**建议修改**（设计，未实施）
1. 判定按以下顺序，任一步不满足即失败关闭：
   1. registry 存在且可读；
   2. `failstop.chain_verify` 通过，且 records 等于非空行数；
   3. 找到记录；
   4. 记录字段完整（path、sha256、run_id、data_date、consistency.status）；
   5. 文件存在且 sha256 一致；
   6. `consistency.status == "CONSISTENT"`；
   7. 文件头没有 ⚠️ 一致性横幅（文件与 registry 相互印证）。
2. 输出的 `verdict` 只取 `CONSISTENT`、`NOT_VERIFIED`、`INCONSISTENT`、`REGISTRY_ERROR`、`NOT_FOUND` 之一。另外保留旧的中文 `status` 字段：只有 CONSISTENT 对应“通过”，其余都是“尚未验证”，兼容旧读者。
3. 退出码有两个方案，**需要用户选择**（U-01）：
   - 方案 A（推荐，兼容现有调用者）：保持二值，0 只表示 CONSISTENT，其余一律 1，细节放在 JSON 的 `verdict` 中。e2e_sim、phase3i 测试、例程代理目前都只区分 0 和非 0，不需要改。
   - 方案 B：细分为 0 / 1（NOT_VERIFIED、NOT_FOUND）/ 3（INCONSISTENT）/ 4（REGISTRY_ERROR）。信息更多，但凡是判断 `== 1` 的调用者都要改。
4. `--path-only`：只有 CONSISTENT 时才在 stdout 打印路径。其余情况 stdout 为空，JSON 写到 stderr，exit 非 0。这样路径不会被管道下游误用。
5. 历史读取：JSON 里始终给出 `abs_path` 和 `all_versions`（含每个版本的 verdict），人工仍然可以打开旧晨报。只是“验证成功”不再给没有 consistency 的旧记录。旧记录的 verdict 为 `NOT_VERIFIED`，reason 写 `legacy_record_without_consistency`。
6. 不新增任何“强制通过”开关。

**不可接受的修改方式**
- 给 `--path-only` 加“忽略一致性”参数；
- 把缺少 consistency 字段当作 CONSISTENT；
- registry 损坏时回退去按文件名猜路径；
- 最新版本 INCONSISTENT 时静默改用较早的 CONSISTENT 版本；
- 用 try/except 吞掉异常后返回 exit 0；
- 删除或改弱 phase3i 的旧断言、x01 测试。

**正向测试**
- CONSISTENT 且 sha 一致、链有效 → exit 0，verdict=CONSISTENT；`--path-only` 打印路径；
- 多版本时最新为 CONSISTENT → 返回最新版本。

**负向测试**
- INCONSISTENT 或 NOT_VERIFIED（含 `--path-only`）→ exit 非 0，stdout 不含路径；
- 旧记录无 consistency → NOT_VERIFIED；
- sha 不一致 → NOT_VERIFIED；
- 文件缺失 → NOT_VERIFIED；
- 未知 run → NOT_FOUND；
- 最新版本 INCONSISTENT、较早版本 CONSISTENT → INCONSISTENT；
- 文件头带 ⚠️ 横幅但 registry 写 CONSISTENT → INCONSISTENT。

**故障注入**
- registry 缺失、为空、某行 JSON 损坏、改字段不重算 hash、删中间行、改 prev_hash、截断最后一行 → 都是 REGISTRY_ERROR 或 NOT_VERIFIED，exit 非 0，不打 Traceback；
- 截断最后一行在没有外部锚点时检不出，结论同 DEF-H1，要写进局限说明；
- 晨报文件不可读（权限 000）→ NOT_VERIFIED。

**回归测试**
- `scripts/phase3i_brief_tests.py` 全部保留。其中“sha 一致 → exit 0”这一条的夹具要补上 consistency=CONSISTENT。这属于夹具更新，要在报告中逐条说明，并需批准（U-02）。
- `scripts/e2e_sim.py` 的 brief_lookup → verify_first_run 链；
- x01 由 strict xfail 改为正常的正向测试（只增强，不删除）；
- 全量 `pytest tests`。

**迁移风险**
- 正式 registry 的 2 条旧记录会从“通过”变为“尚未验证”。如果例程代理把 exit 1 当作失败并重试，可能触发 DEF-B2 所说的 `_v2` 问题。所以 B1 必须与 B2 的调度器约定一起上线，或者先由用户确认例程如何处理 exit 1。
- 需要知道仓库外有哪些调用者（例程提示词）。见 B2 的证据缺口。

**回滚方法**：brief_lookup 是单文件、只读工具。回滚就是恢复原 blob 5ab8621d（`git checkout <old> -- scripts/brief_lookup.py`），不涉及数据迁移。

**是否需要用户批准**：**需要**（U-01 CLI 契约；U-02 旧记录判定变化与夹具更新）。

---

## DEF-B2 晨报退出码与调度器

**当前行为**
- `save_brief.py` 无论 consistency 是什么状态都 `return 0`（3b715fe:scripts/save_brief.py:82）。
- 重复运行不覆盖原文件，但会生成 `_v2`、`_v3`（复现：`test_cur_b2_save_brief_exit0_on_not_verified_and_retry_makes_v2`）。
- `morning_brief.main()` 返回 None，`__main__` 不传退出码。
- 3b715fe 已把非 CONSISTENT 记为 job_runs.status='error'；正式 7c3e4b7 一律记 'ok'。

**调度器行为证据**（只读，`evidence/E01_scheduler_behavior_readonly.txt`；正式库用 `mode=ro&immutable=1` 打开，前后 sha256 都是 ce27d1df…，db 目录无变化）

| 观察 | 结论 |
|---|---|
| job_runs 共 38 行，status 全部为 'ok'，没有任何 'error' | **从未观察到例程遇到失败时的行为**，重试策略 NOT VERIFIED |
| morning_brief 作业只在 11-03 运行过 3 次（id 3、5、10），之后没有再运行 | 11-05 以后的晨报不是由 morning_brief 作业生成的 |
| brief_registry 只有 2 条（11-06、11-10），都是 version 1，都没有 consistency 字段 | 这两份晨报是例程代理调用正式（旧）save_brief 保存的；没有出现 `_v2` |
| `post_run_operator_record.json` 写有 routine="Builder + 模拟交易（北京时间06:30）"、command、exit_code=0 | 例程是 Grok Bot 代理例程，会记录退出码；退出码非 0 时怎么处理没有证据 |
| 同一作业 30 分钟内重复启动：collectors id1→2（35 秒），morning_brief id3→5（12 分钟），都在 11-03 搭建当天 | 分不清是重试还是手动运行，不能作为重试证据 |
| 本机例程定义目录 `automations/` 为空；routine 会话 id 不可得，SearchTranscripts 读不到 | 例程提示词在仓库之外，本轮读不到 |
| job_runs 的读取方（routine_gap_audit:85,119-122；builder_result 存储约定 9-12）只认 'ok' / 'error' | 新增 status 取值会被这些读取方当成“非错误” |

**结论**：**没有调度器行为证据**。按指令第二节，本轮**不提出修改正式脚本的执行方案**，只给出待证据补齐后才能实施的设计，以及取证步骤。

**根本原因**：退出码只表示“进程是否崩溃”，不表示“晨报是否可信”；保存操作没有幂等键，重试一次就新增一个版本。

**建议设计**（实施前提：完成第 0 步取证并经用户批准）
- **第 0 步（取证）**：请用户提供晨报例程和 Builder 例程的提示词或设置，或者批准在测试副本中做一次 dry-run 观察。需要确认四件事：例程看不看退出码；非 0 时是否重试、重试几次；是否以 stdout JSON 判断成功；是否会改参数再运行。
- **结果分类**：
  - `SUCCESS`：已保存且 CONSISTENT；
  - `SAVED_NOT_VERIFIED`：已保存，NOT_VERIFIED；
  - `SAVED_INCONSISTENT`：已保存，INCONSISTENT；
  - `SYSTEM_ERROR`：未保存或保存不完整；
  - `USAGE_ERROR`：参数错误，未保存。
- **退出码**（草案，需批准 U-03）：0 = SUCCESS；10 = SAVED_NOT_VERIFIED；11 = SAVED_INCONSISTENT；1 = SYSTEM_ERROR；2 = USAGE_ERROR。约定 10 和 11 属于“不可重试”：结果已落盘，重试不会改变事实。1 属于“可重试一次”：用同一输入，在幂等机制下不会产生新版本。
- **job_runs**：status 仍只用 'ok' / 'error'，遵守现有存储约定。非 SUCCESS 一律记 'error'，细分结果写进 `details_json.outcome`；message 前缀写成 `brief NOT_VERIFIED:` 这类形式。这样现有读取方不必改动，也不会把问题当成成功。
- **幂等**：幂等键 = sha256(run_id ‖ data_date ‖ sha256(输入正文))。registry 里已有同键记录时：不写新文件，返回原记录，退出码与第一次相同（结果由原记录的 consistency 推出）。同一 run_id 和 data_date 但正文不同：按 DEF-B3 的策略处理（新版本加 supersedes，或拒绝）。
- **重试策略**（写给例程的约定）：只有 exit 1 允许重试，最多 1 次，间隔不少于 60 秒，正文必须相同；exit 10 或 11 时直接把带横幅的晨报交给用户，不重试。
- **morning_brief 作业**：如果用户决定保留这个作业（见 U-04），`main()` 返回与 save_brief 相同的退出码；保存改走 save_brief 的同一函数（见 DEF-B3）。

**不可接受的修改方式**
- 只改退出码而不同步例程约定；
- 非 CONSISTENT 时返回 0，但把 stdout 写成“失败”；
- job_runs 新增 'inconsistent' 一类的取值，导致 `status='error'` 查询漏报；
- 失败自动重试并覆盖原晨报；
- 删掉横幅以让结果“通过”。

**正向测试**：CONSISTENT → 0；同输入重放 → 返回原记录，不产生新文件，退出码相同。

**负向测试**
- NOT_VERIFIED → 10、INCONSISTENT → 11，两者都已落盘且 registry 一致；
- 空正文 → 2，不落盘；
- 重放 10 或 11 → 仍是 10 或 11，不产生 `_v2`。

**故障注入**
- fsync 之后、registry 追加之前崩溃 → 下次以同一键运行时识别出孤儿文件（存在文件但无记录），走恢复流程（DEF-B3），不产生 `_v2`；
- registry 不可写 → 1，文件保留，并报告孤儿；
- 并发两次保存 → 一个成功，另一个按幂等返回或得到冲突，链不分叉（见 B3 的锁）。

**回归测试**：phase3i、e2e_sim、`test_morning1110_review3*`、`test_phase3_acceptance_defects`、全量 pytest。

**迁移风险**
- 例程按 exit 非 0 判失败时，可能把带横幅的晨报扣下不发，导致用户收不到晨报。所以退出码变更必须与例程提示词变更同一天生效。
- 旧 registry 记录没有幂等键，第一次重放时要按 (run_id, data_date, sha) 现场计算。

**回滚方法**：恢复 save_brief 和 morning_brief 的旧 blob。已写入的记录多了 `idem_key` / `outcome` 字段，对旧读者透明，不需要回滚数据。

**是否需要用户批准**：**需要**（U-03 退出码契约和例程提示词；U-04 morning_brief 作业去留）。在拿到证据之前不实施。

---

## DEF-B3 morning_brief 覆盖同一天的晨报

**当前行为**：`path.write_text` 截断写入 `brief_{day}.md`（3b715fe:src/jobs/morning_brief.py:336,350；7c3e4b7:218-219），不写 registry，不保留旧内容。

**复现证据**
- `test_cur_b3_*` 2 项 PASS；
- **生产实证**：E01 显示 morning_brief 在 11-03 运行了 3 次（id 3、5、10），message 都是同一路径 `reports/brief_2026-11-04.md`。三次生成只留下一份文件，前两次的内容已经丢失。

**根本原因**：存在两条互不相通的保存路径：作业用 write_text，例程代理用 save_brief。

**建议修改**
1. 抽出一个共享保存函数（例如 `paper/brief_store.py::save_brief_atomic`），save_brief 和 morning_brief 都调用它。
2. 写入顺序：
   1. 在同一目录写临时文件，write、fsync；
   2. `os.link(tmp, final)`：目标已存在时原子失败，保证不覆盖；名字被占用就递增 `_vN`；
   3. unlink 临时文件，fsync 目录；
   4. 在 `brief_registry.lock` 的 flock 内执行 `chain_append`。现在的 chain_append 不加锁，并发追加会产生重复 seq，链因此失效。
3. registry 记录字段：path、sha256、bytes、generated_at_utc / bj、`source`（morning_brief_job / routine_agent / manual）、run_id、data_date、version、`supersedes`（上一版本路径和 sha）、consistency、`idem_key`、`job_run_id`。
4. 第二次生成时的三种策略，由用户选择（U-04）：
   - (a) 拒绝，exit 12，提示人工处理；
   - (b) 生成新版本，带 supersedes 链接（推荐，与 save_brief 现有行为一致）；
   - (c) 写入 `pending_confirmation/` 目录，等待人工确认后再登记。
   正文相同时三种策略都按幂等处理，直接返回原记录。
5. 恢复：审计工具扫描 `reports/brief_*.md`。文件存在却没有 registry 记录（孤儿）时，追加一条 `recovered_orphan` 记录，consistency 记为 NOT_VERIFIED。只追加，不删除、不改名。
6. 文件头横幅与 registry 的 consistency 必须一致（与 B1 第 1 条第 7 步对应）。

**不可接受的修改方式**
- 先删除旧文件再写；
- 用 `os.replace` / `rename` 覆盖已有文件；
- 先写 registry 再写文件（会留下指向不存在文件的记录）；
- 修改历史 registry 记录；
- 为了“统一”而重写已有的晨报文件。

**正向测试**
- 第一次生成 → `brief_{day}.md` 加 1 条记录；
- 第二次正文不同 → `_v2` 加 supersedes；
- 正文相同 → 不新增文件。

**负向测试**
- 目标文件已存在（包括例程代理保存的文件）→ 原文件字节不变；
- registry 与文件 sha 不一致 → B1 判为 NOT_VERIFIED。

**故障注入**
- link 之前崩溃 → 只留下临时文件，下次运行清理（只删本进程命名规则下的 tmp）；
- link 之后、registry 之前崩溃 → 孤儿被恢复登记；
- 两个进程并发 → flock 串行，链不分叉；
- 磁盘满 → 1，没有半截文件进入最终名。

**回归测试**：morning_brief 相关测试（`test_morning1110_*`、review3 replay）、save_brief 的全部测试、全量 pytest。

**迁移风险**
- morning_brief 作业在当前正式环境中已停用（11-03 之后没有运行）。启用前需要先确定 U-04。
- 已有的 `brief_2026-11-04.md` 没有 registry 记录，迁移审计时会被识别为孤儿，追加 recovered_orphan 记录，不改动文件。

**回滚方法**：恢复两个文件的旧 blob。新增的 registry 记录是追加型，不需要回滚。旧版 lookup 能读新字段（多余字段会被忽略）。

**是否需要用户批准**：**需要**（U-04：生产写入行为变化、重复策略）。

---

## DEF-H1 / DEF-H2 HOLD 链尾截断与整链重生成（以及新发现的 DEF-H3）

**当前行为**
- `chain_verify` 只从创世块开始验证（3b715fe:src/paper/failstop.py:56-62），没有密钥，没有外部锚点。
- H1：删掉最后若干条记录后链仍然合法。截断的结果可能是状态回退：例如把 HOLD→RELEASED→HOLD 截成 HOLD→RELEASED。
- H2：整份文件重新生成，例如只剩一条 RELEASED，也能通过验证。
- **DEF-H3（本轮新发现）**：Builder 唯一入口 `run_builder_gated.hold_state()` **根本不校验哈希链**，只取最后一条 `type=hold` 记录（3b715fe:scripts/run_builder_gated.py:33-47；正式 7c3e4b7 同样在 33/41 行）。在合法链后追加一行未链接的 `{"type":"hold","state":"RELEASED"}`，入口就判为 RELEASED。brief_facts 对同一文件判为“验证失败”，两个读取方的结论互相矛盾。
- 已有的失败关闭：registry 缺失、为空或损坏时，入口判 HOLD（复现 `test_cur_h_missing_or_corrupt_registry_is_hold_at_entry`）。正式 registry 现在只有 1 条 HOLD，截断后为空，仍是 HOLD。

**复现证据**：R01 中 `test_cur_h1/h2/h3/h_missing` 4 项 PASS；R02 在**正式 7c3e4b7 代码**上 4 项都 PASS（H3 在正式入口成立）。只在临时副本和临时文件中操作，正式 hold_registry 没有改动。

**根本原因**：链的完整性只能证明“内部自洽”，证明不了“这就是最新、完整的那条链”；而入口读取方又绕开了已有的校验函数。

**攻击边界说明（必须如实陈述）**
- box 用户拥有 `(ALL : ALL) NOPASSWD: ALL`（evidence/E02）。凡是 box 上任何进程能写的位置，包括 root 拥有的目录、`chattr +i` 文件，在 box 用户面前都属于**同一可写权限域**。
- 与 HOLD 链位于同一权限域的锚点文件**不是真正的外部锚点**，只能防误操作，防不了有意或失控的 box 进程。
- gh 令牌（hosts.yml 中的 OAuth token）对归档仓库拥有 admin 和 push 权限（evidence/E03）。因此 box 进程可以向 GitHub 推送，也可以 force-push，甚至删除仓库。
- GitHub Free 的私有仓库**不能开启分支保护或规则集**（E03：两次只读 GET 都返回 HTTP 403，“Upgrade to GitHub Pro or make this repository public”）。“受保护的远程提交”在 $0 约束下不可得。

**方案比较**

| 方案 | 能检测 | 不能检测 / 攻击边界 | 成本 | 失败关闭行为 | 结论 |
|---|---|---|---|---|---|
| 0. 同目录锚点文件（reports/phase3k/hold_anchor.json） | 意外截断 | 与链同权限域：改链的进程同样能改锚点。**不是外部锚点** | $0 | 锚点缺失 → HOLD | 不采用（最多作缓存） |
| 1. 独立目录锚点（例如 root 拥有的 /var/lib/qd-anchor/，写入需 sudo） | 普通 python 进程（含 ledger guard 覆盖范围内）的误截断、误重写 | box 用户 NOPASSWD sudo → **仍属同一权限域**；只提高误操作门槛 | $0 | 锚点不可读、过期或不匹配 → HOLD + NOT_VERIFIED | 只作第一层“防误操作”，文档中不得称为外部锚点 |
| 2. 独立 Git 远程（私有仓库的锚点分支，只追加提交） | 截断、重生成、状态替换（与远端历史比对）；锚点不在本机磁盘 | box 令牌有 admin 权限，可以 force-push 或删库；Free 私有仓库没有分支保护。只能事后发现（GitHub 活动日志和用户本地 clone 能看到改写），不能阻止。断网时无法读取 | $0（不需要 Pro） | 远端不可达 → HOLD + NOT_VERIFIED（不放行） | 采用为“日常检测见证”，必须注明“box 可改写” |
| 2'. 公开仓库 + 分支保护 | 同上，并能阻止 force-push（admin 需开启“含管理员”） | 管理员仍可关闭保护；公开会暴露哈希和仓库名 | $0 | 同上 | 需用户决定（U-06），默认不采用 |
| 3. 用户离线检查点（用户在聊天或纸面保存 `{records, tip_hash, last_state, file_sha256}`） | 截断、重生成、状态替换、伪造追加。box 改不了用户手里的副本 | 需要用户参与，不能每天自动验证。用户的副本如果再交回 box 保存，就又落回同一权限域 | $0 | 放行时必须提供、比对一致的检查点，否则保持 HOLD | 采用为“放行（RELEASED）的唯一权威” |
| 4. 见证发布（每日晨报或聊天消息附 HOLD 链尾哈希） | 事后发现截断、重生成（用户收件箱里的历史消息 box 改不了） | 依赖用户（或独立审阅者）比对；消息内容本身由 box 生成 | $0 | — | 采用为辅助见证 |
| 5. 签名或 HMAC | 防重生成 | 需要创建密钥，本轮**禁止**；密钥若放在 box 上，仍属同一权限域 | — | — | 不采用 |

**建议设计**（分层；不改变正式 HOLD 的写入方式）
1. **先修 DEF-H3**：入口 `hold_state()` 改为调用与 brief_facts 相同的校验。规则：chain_verify 失败、records 与行数不符、最后一条不是 hold、或含任何未链接行 → 一律 HOLD。这是对已登记闸门文件 run_builder_gated.py 的修改，需要重新登记 gate_code_hash 和 er_code_hash（U-05）。
2. **锚点记录格式**（由独立的“锚点发布器”只读 registry 后生成，HOLD 写入方完全不改）：`{anchor_seq, registry_path, records, tip_hash, last_state, file_sha256, created_utc, prev_anchor_hash, anchor_hash}`。
3. **校验算法**（读取方）：
   - 取最新且可信的锚点 A（来自方案 3 或方案 2）；
   - 要求 registry 记录数 ≥ A.records，且第 A.records 条的 hash 等于 A.tip_hash，否则判为截断或重生成，返回 HOLD；
   - A 之后多出的记录视为“未锚定后缀”：日常运行中只承认其中的 HOLD；RELEASED 只有在被方案 3 的检查点覆盖时才生效；
   - 锚点读不到、比最近一次状态变更旧、或签发时间早于 registry 最后修改时间 → NOT_VERIFIED，并判为 HOLD。
4. **放行流程**：只有满足以下全部条件才算 RELEASED：用户在聊天中明确批准；同一条消息给出新的检查点（方案 3）；registry 最后一条 RELEASED 记录的 hash 与检查点一致；Git 远端锚点（方案 2）已追加且可读。
5. 每份晨报都附上 HOLD 的 records / tip_hash / last_state（方案 4）。

**不可接受的修改方式**
- 把同目录或同权限域的锚点文件称为“外部锚点”；
- 引入付费服务（Pro、云 KMS、时间戳服务）；
- 自行创建签名密钥或 HMAC 密钥；
- 改变正式 HOLD 的写入方式或格式；
- 改动正式 hold_registry；
- 锚点不可读时默认放行；
- 为了“修复”而重新生成整条链。

**正向测试**
- 链与锚点一致、末条为 HOLD → HOLD；
- 有用户检查点、末条 RELEASED 且一致 → RELEASED（只在临时副本中测试）。

**负向测试**
- 截断（H1）→ HOLD + NOT_VERIFIED；
- 整链重生成（H2）→ HOLD；
- 追加未链接行（H3）→ HOLD；
- 状态替换（改 state 并重算整条链）→ 锚点不匹配 → HOLD；
- 锚点过期、缺失、格式坏 → HOLD；
- 远端不可达 → HOLD。

**故障注入**：删末条、删中间、交换两行、重复一行、改 prev_hash、整链重算、锚点文件 chmod 000、锚点 JSON 损坏、远端返回 404 或超时。

**回归测试**
- `tests/test_phase3_acceptance_defects.py` 的 x02、x03 由 strict xfail 改为正向测试；
- DSR/HOLD 守卫 7 项；
- phase3k 测试；
- 全量 pytest。

**迁移风险**
- 入口修改会改变已登记的闸门哈希，必须走新的登记记录（只追加）。
- 现有正式链只有 1 条记录。首个锚点需要用户确认当前的 `{records:1, tip_hash, state:HOLD}` 作为检查点 0。

**回滚方法**：入口恢复原 blob，并追加一条重新登记的记录。锚点发布器是独立的只读工具，停用即可。锚点数据保留，不删除。

**是否需要用户批准**：**需要**（U-05 闸门文件修改与重新登记；U-06 锚点方案选择、远端仓库用途、检查点 0）。

---

## DEF-A2 run-id 与 data-date 不校验

**当前行为**：save_brief 接受任意 `--run-id`（包括 `../../../../tmp/evil`）和自由文本的 `--data-date`（如 "yesterday"、"not-a-date"），照样写 registry、exit 0（复现 `test_cur_a2_*` 3 项）。
已有缓解：未知运行得不到 CONSISTENT（run 目录不存在 → NOT_VERIFIED 加横幅）。

**调用链**
- 例程代理：从 Builder 输出或 `runs_index.jsonl` 取 run_id → `save_brief --run-id --data-date`（仓库外，见 E01：两条 registry 的 run_id 都是合法的 scheduled id）；
- `e2e_sim.py` 在测试副本中传入新生成的 run_id；
- `brief_lookup` 按字符串匹配；
- `verify_first_run` 从 `runs_index` 找运行（3b715fe:scripts/verify_first_run.py:34）。

**根本原因**：输入契约只要求“必填”，没有格式和存在性约束；run 目录路径直接拼接字符串。

**建议修改**
1. run_id 格式：`^(scheduled|manual|test)-\d{8}T\d{6}Z-[0-9a-f]{6}$`。
2. 存在性：run_id 必须出现在 `reports/phase3e/runs_index.jsonl` 中（逐行解析，不完整行判为错误），且 `finished_utc` 不为空。`runs/<run_id>` 的 resolve() 结果必须在 runs 目录之内。
3. 来源：正式晨报要求 run_type=scheduled；manual 或 test 的运行只能标为非正式（`formal=false`），横幅写明。
4. data-date 只接受 `YYYY-MM-DD`，且必须等于该运行的 `latest_complete_session`（取自 continuity_gate.json 或 ledger_records 的 data_date），否则判 INCONSISTENT（跨日期）。
5. 唯一性与新旧：
   - 同一 run_id 只能有一条 CONSISTENT 的现行版本，其余版本用 supersedes 关联；
   - 不是保存时最新的 scheduled 运行 → 判为 `STALE_RUN` → NOT_VERIFIED，除非显式传 `--historical`，此时记录标 `historical=true`，不计入“当日晨报成功”。
6. 结果：
   - 格式非法或不存在 → USAGE_ERROR（exit 2），**不落盘**；
   - 跨日期 → 落盘，INCONSISTENT；
   - 旧运行 → 落盘，NOT_VERIFIED / historical；
   - 重复运行 → 按 B2 的幂等处理。
   这些都是例程契约变更，需批准（U-07）。
7. 历史读取：只校验**新写入**的记录。旧记录照常可读，lookup 标 `legacy_unvalidated`，不回溯修改。

**不可接受的修改方式**
- 拒收后改成自动猜 run_id（例如取最新）；
- 为了让历史晨报“通过”而补写或修改旧记录；
- 放宽 data-date 解析（如接受“昨天”）；
- 跨日期时只警告不判定。

**正向测试**：合法、已完成、最新的 scheduled run，加上匹配的日期 → 正常保存。

**负向测试**
- 路径穿越 → 2，不落盘；
- 未知 run → 2；
- 未完成的 run → 2；
- 日期格式错 → 2；
- 跨日期 → INCONSISTENT；
- 旧运行 → NOT_VERIFIED；
- manual 或 test 运行 → `formal=false`。

**故障注入**：runs_index 缺失、某行损坏、run 目录被删、continuity_gate.json 损坏 → 全部失败关闭（不得判 CONSISTENT）。

**回归测试**：e2e_sim（测试副本中的 run_id 要满足格式；现在生成的就是这种格式）、phase3i、全量 pytest。

**迁移风险**：如果例程代理传的 run_id 不规范，会被拒收，导致晨报未保存。所以要先比对历史 registry 的 run_id，2 条都是规范格式。

**回滚方法**：恢复 save_brief 的旧 blob。新写入记录中多出的字段对旧读者透明。

**是否需要用户批准**：**需要**（U-07：例程契约）。

---

## DEF-A3 QD_NOW_UTC 污染上游采集元数据

**当前行为**：只要设置了 `QD_NOW_UTC`，`sched_data._now_sim()` 就使用它。如果没有设置 `QD_FIXTURE_DIR`，`_download` 会走真实的 yfinance 下载，原子替换 `PATHS` 下的正式 CSV / parquet，meta 的 `fetch_time_utc` 写入模拟时间，meta 里没有任何模拟标记（复现 `test_cur_a3_sim_clock_written_as_fetch_time`：在临时副本里用 monkeypatch 代替网络）。

**已有缓解**
- 正式入口 run_builder_gated 在真实工作区拒绝任何 QD_* 变量（3b715fe:101-104；正式 7c3e4b7:64-67）；
- run_gate 在有 QD_NOW_UTC 时把 run_type 强制为 test；
- 抓取时间晚于当前时间会报 timestamp_anomaly。

**残留路径**：不经由闸门入口的调用，例如直接运行 `src/jobs/builder_paper.py`（第 176 行调用 refetch）、交互式导入 `sched_data.refetch`，以及 `candle_closure` / `us_data_quality` / `continuity_gate` 间接调用 sched_data 的场景。

**依赖清单**（3b715fe）
- 生产代码：sched_data.py:70-72,136,140,163-172；run_gate.py:31-34,63-66；builder_paper.py:176；candle_closure.py:66,135,189,212；us_data_quality.py:18；data_gate_status.py:64；econ_calendar_status.py:46；shadow_runner.py:177；continuity_gate.py:33,39,65。
- 测试和脚本：wph_wpi_tests.py:51、e2e_sim.py:48、phase3e_run_tests.py:25、phase3f_run_tests.py:61、phase3j_gate_tests.py:30,179、phase3k_tests.py:30。这些地方都把 QD_NOW_UTC 与 QD_FIXTURE_DIR 一起用于临时副本。phase3j_gate_tests.py:179 是唯一在 REAL 根下调用的地方，它预期被入口拒绝。
- 登记：sched_data.py 以 file_sha256 登记在正式 `reports/phase3f/schedule_registry.jsonl` 中。

**根本原因**：模拟时钟是一个全局环境变量，没有和“测试数据目录”绑定；元数据只有一个时间字段，同时承担真实抓取时刻和逻辑时刻两种含义。

**建议修改**（不直接修改登记文件；实施时必须新登记 schedule_version）
1. 时钟绑定：`_now_sim()` 只在以下条件**全部**成立时使用模拟时间，否则抛出 `SimClockRefused`，调用方失败关闭：
   - 同时设置了 `QD_TEST_ROOT`；
   - `DESK_ROOT.resolve() == Path(QD_TEST_ROOT).resolve()`，且不等于 `/workspace/quant-desk`；
   - 根目录下存在测试副本标记文件 `.qd_test_copy`（由测试夹具创建，正式仓库中永远不存在）；
   - 同时设置了 `QD_FIXTURE_DIR`，且该目录位于测试根之内。
2. 分离字段：meta 写入 `fetch_time_utc`（**永远**是真实墙钟）、`logical_now_utc`（模拟时间，没有时为 null）、`clock_mode: real|simulated`。CC_v1 在正式模式下只认 `fetch_time_utc`；`clock_mode=simulated` 的 meta 在正式模式读取时直接判 DATA_ERROR。
3. 真实下载分支禁止在 simulated 模式下运行：`clock_mode=simulated` 时 `_download` 只能读夹具。
4. 兼容：现有测试脚本都已经同时设置 QD_FIXTURE_DIR，只需在夹具里加上 QD_TEST_ROOT 和标记文件（夹具更新，需逐条列出）。

**不可接受的修改方式**
- 直接改动已登记的 sched_data 而不新登记版本；
- 删除 QD_NOW_UTC 能力，导致历史测试失效；
- 在正式 meta 里事后“修正”时间；
- 只依赖入口的 QD_* 拒绝（这样其他路径仍会残留）；
- 去掉 staleness 或 Nasdaq 日期检查。

**正向测试**：临时副本中 QD_TEST_ROOT、标记文件和夹具齐全 → 模拟时间生效，meta 中 `clock_mode=simulated`，`fetch_time_utc` 为真实时间。

**负向测试**
- 只设 QD_NOW_UTC → SimClockRefused，不写任何文件；
- QD_TEST_ROOT 指向别的目录 → 拒绝；
- 标记文件缺失 → 拒绝；
- DESK_ROOT 为正式路径 → 拒绝；
- 正式模式读到 simulated 的 meta → DATA_ERROR。

**故障注入**：标记文件是指向正式目录的符号链接、QD_TEST_ROOT 使用相对路径或带 `..`、夹具目录在测试根之外 → 全部拒绝。

**回归测试**：phase3e/3f/3j/3k 测试脚本、wph_wpi、e2e_sim、CC_v1 / DGS_v1 测试、全量 pytest。

**迁移风险**：正式数据目录中已有的 meta 没有 `clock_mode` 字段。读取时把缺失视为 `real`（历史上正式写入都来自真实时钟，可从 run 记录 sim_now_utc=null 证明）。如果历史 refetch 记录中有 sim_now_utc 非空的情况，需要单独审计；本轮未检查正式 data 目录，标为 NOT VERIFIED。

**回滚方法**：恢复旧 blob，并追加一条恢复旧 schedule_version 的登记记录。新 meta 中多出的字段对旧读取方透明。

**是否需要用户批准**：**需要**（U-08：登记文件修改，以及元数据格式变化）。

---

## R3-2 Builder 不记录订单事件与成交事件

**当前行为**：builder_paper 中 `orders_placed = 0` 是写死的（3b715fe:src/jobs/builder_paper.py:113），不向 PaperEngine 下单。builder_status.json 没有 `orders` 和 `fill_events`（E01：正式 3 个运行目录的 builder_status 键都确认没有）。brief_facts 已经能读这两个键（256-296），但生产环境从来不提供，所以非零成交在生产上是 NOT VERIFIED。影子前瞻账本的成交（forward_ledger fill_status）与 10k 账户的 paper_orders 是两套不同的系统。

**根本原因**：Builder 处于“锁定、FLAT”状态，下单接线（signal → PaperEngine）没有实现；每次运行也没有导出事件的契约。

**建议设计**
1. 事件 schema（每次运行一份，放在 run 目录，用 failstop.chain_append 写成哈希链）：
   - `order_events.jsonl`：`{event_id, run_id, account_id, market, ledger_id, client_order_id, order_id, event_type, qty_requested, filled_qty_cum, remaining_qty, reason, db_row_hash, ts_utc}`。
     - event_id = sha256(run_id ‖ client_order_id ‖ event_type ‖ 订单内序号)；
     - event_type ∈ CREATED / SUBMITTED / ACKNOWLEDGED / PARTIALLY_FILLED / FILLED / CANCEL_REQUESTED / CANCELLED / REJECTED / UNKNOWN。
   - `fill_events.jsonl`：`{fill_event_id, run_id, account_id, order_id, client_order_id, fill_seq, qty(>0), price(>0), fee, slippage_cost, market_ts(成交 bar 日期 / 次日开盘), recorded_utc, content_hash, ledger_prev_hash, ledger_hash}`。
     - fill_event_id 沿用 `paper_fills.fill_event_id`（全局唯一索引）。
   - builder_status.json 增加 `orders: [...]` 和 `fill_events: [...]` 摘要，并分别统计订单数、有成交的订单数、成交事件数、成交数量（按 symbol 和 side）。
2. 状态迁移：沿用现有 lifecycle，**不改变 UNKNOWN 语义**：
   - CREATED → SUBMITTED → ACKNOWLEDGED → {PARTIALLY_FILLED ↔ PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED, UNKNOWN}；
   - PARTIALLY_FILLED 只能通过显式成交事件或 cancel_remaining 前进；
   - 超额成交拒绝（FillOversizeError），状态不变。
3. 事务边界：SQLite 是权威。订单、成交、账户事件和 outbox 行在同一个事务中提交。run 目录的事件文件在提交之后从 outbox 派生，沿用 journal_outbox 模式。paper_orders 和 paper_fills 增加 `run_id` 列（迁移），以便按运行重建。
4. 幂等和重放：
   - 同一 fill_event_id、同一内容 → 不新增；内容不同 → 冲突；
   - 重放同一 run_id 时，事件文件已存在，只比对不追加；
   - 新运行只导出本次事务产生的事件，不重复导出旧事件；
   - 重放不重复记账，由 paper_fills 唯一索引和 cash_applied 标志保证。
5. 恢复：如果在提交之后、事件文件写出之前崩溃，下次运行（或审计工具）按 run_id 从数据库重建事件文件，并对比 builder_status 的计数。不一致 → INCONSISTENT，阻断后续模拟成交。
6. 审计：四方对账，即数据库 ↔ 事件文件 ↔ builder_status ↔ 晨报 fill_stats，计数和数量必须全部相等；把全链校验（P4-F2）纳入其中。

**不可接受的修改方式**
- 用 `orders_placed` 冒充成交数；
- 从影子账本推断 10k 账户的成交；
- 事件文件先于数据库提交写出；
- 改变 UNKNOWN 或订单生命周期语义；
- 为了产生事件而在正式环境中运行 Builder；
- 改动 8 笔 pending 订单。

**正向测试**（合成临时库）：全额成交、部分成交加后续成交事件、撤单、拒单 → 事件数和数量与数据库一致；brief fill_stats 给出 CONSISTENT。

**负向测试**：重复 fill_event_id、超额成交、FILLED 但成交事件不足、成交找不到对应订单 → INCONSISTENT 或拒绝。

**故障注入**
- 提交后、写事件文件前 SIGKILL；
- 写到一半的 jsonl；
- outbox 卡在 pending；
- 重放同一运行 → 都能恢复到一致，且不重复记账。

**回归测试**：wpK/M/P/R/S/T/U 系列测试、第四阶段合成压力测试、全量 pytest。

**迁移风险**
- Builder 是锁定文件（run_builder_gated 声明“unmodified locked Builder”），修改需要解锁和重新登记；
- 改变 Builder 的输出；
- 正式 paper_orders 当前为 0 行，数据迁移本身风险低，但 schema 变化需要在测试副本中先演练。

**回滚方法**：新列可以为空；旧代码会忽略事件文件。回滚代码时保留已写出的事件文件作为审计材料，不删除。

**是否需要用户批准**：**需要**（U-16：Builder 输出和锁定状态变化）。本轮只设计，不写正式系统。
