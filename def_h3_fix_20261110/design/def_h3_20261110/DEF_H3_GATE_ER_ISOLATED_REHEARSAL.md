# DEF-H3 gate_lock / ER 登记隔离演练（第五节）

- 脚本：`tools/h3_gate_er_rehearsal.sh 4fc8781…` 和 `tools/h3_gate_er_check.py`。原始输出见 `logs/30_gate_er_rehearsal.log`，包含完整命令和全部 JSON。
- 环境：全部在 `mktemp -d /tmp/h3_rehearsal.XXXX` 中进行，结束后删除。**没有任何结果复制回正式目录。**
- 登记方式：使用原有登记脚本 `scripts/phase3j_register_gate.py` 和 `scripts/phase3k_register_er.py`，它们的 ROOT 取自脚本所在路径，即临时副本。
- 起点：副本由 `git archive e04428e` 生成，先删除其中随 git 带来的 3 个历史登记文件，再从零生成合成登记。
- 正式文件只读：er_code_hash 计算会读取正式 venv 中的 `.pth` 文件。
- 每个场景检查两层：
  1. 与入口 `gated()` 中门禁比较代码完全相同的直接比较（3b715fe 第 125–130 行）；
  2. 用 H3 测试的假模块驱动副本中的 `main()`：门禁哈希函数**不 mock**，真实读取副本登记，然后读 `continuity_gate.json` 的 `fail_closed`。

## 步骤与结果

| 步骤 | 场景 | 直接比较 | 入口 fail_closed | 结论 | operator_hold | 执行器调用 |
|---|---|---|---|---|---|---|
| 1 | 旧代码加合成旧登记（gate、ER、HOLD）。已保存：gate `51b1fcb0…`、ER `d450274a…`、HOLD `ed0a8fd7…` | 一致 | false | RECOGNIZED | HOLD | 0 |
| 2–3 | 覆盖修复后代码。sha256 从 `c2594c58…6756` 变为 `d342c4ad…47e5`；gate_code_hash 从 `3527f37b…` 变为 `d6ae7462…`；er_code_hash 从 `59564a90…` 变为 `f75143fb…` | — | — | — | — | — |
| S1 | 新代码，只有旧登记（旧 hash） | 不一致 | true（`gate code hash d6ae… != registered 3527…`） | **BLOCKED** | HOLD | 0 |
| 4–5 / S2 | 用原有脚本按原格式追加新登记（append-only，gate 和 ER 各 2 行） | 一致 | false | **RECOGNIZED**（门禁识别新代码；HOLD 仍阻断） | HOLD | 0 |
| S3a | 在正确登记之后追加一条错误 gate hash（000…） | 不一致 | true | **BLOCKED** | HOLD | 0 |
| S3b | 在正确登记之后追加一条错误 ER hash（fff…） | 不一致 | true（`ER_v1 hash f751… != registered ffff…`） | **BLOCKED** | HOLD | 0 |
| S4a | gate 登记缺失 | registered=None | true | **BLOCKED** | HOLD | 0 |
| S4b | ER 登记缺失 | registered=None | true | **BLOCKED** | HOLD | 0 |
| S5a | gate 登记尾部损坏（在正确登记之后） | 异常 JSONDecodeError | true | **BLOCKED** | HOLD | 0 |
| S5b | ER 登记中间出现损坏行（在正确登记之后） | 异常 JSONDecodeError | true | **BLOCKED** | HOLD | 0 |
| 7 / S6a | 回滚：恢复旧代码，最新登记仍是新 hash | 不一致（`3527… != registered d6ae…`） | true | **BLOCKED** | HOLD | 0 |
| S6b | 用同一脚本追加“恢复登记”（gate 和 ER 各 3 行） | 一致 | false | RECOGNIZED（旧代码，没有 H3 保护） | HOLD | 0 |

S3a、S3b、S4、S5 都从“新登记已正确”的状态出发，每次只注入一个故障。

## 结论

- 新登记能识别修复后代码的准确 hash；旧 hash、错误 hash、缺失登记、损坏登记一律不能通过门禁（入口失败关闭，全部 WAITING_DATA）。
- 回滚到旧代码后，必须追加对应的恢复登记，否则入口会阻断。登记只认最新一条 `gate_lock` 或 `entry_restriction_lock`；历史中存在旧 hash 不等于放行。
- 所有场景的 operator_hold 都是 HOLD，执行器调用次数都是 0。
- 正式 4 个登记文件演练前后的 sha256 完全相同：
  - gate `2f3fcf5c…40f1`
  - ER `fe9bb521…47b0`
  - HOLD `4a2a2ddb…7c19`
  - schedule `0302b3c7…15ee2`
- 正式登记**不需要**为了完成本包而被修改，没有触发停止条件。将来若部署到正式环境，需要用户另行批准一次正式登记，并且要在正式代码线上重新计算 hash。
