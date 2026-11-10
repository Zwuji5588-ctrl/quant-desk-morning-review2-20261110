# 第三阶段：正式系统只读状态复核

方法：只用只读命令（git rev-parse/status/log/reflog，`sha256sum -c`，grep，sqlite `mode=ro`），脚本是 `scripts/phase3_formal_recheck_readonly.sh`（由第三轮复核脚本改写，只增加了两个分支的显示）。原始输出：`evidence/wp37_formal_readonly_recheck_1.txt`（报告前，2026-11-10 04:31:59Z = 北京 12:31:59），以及打包前的最终复核 `evidence/wp37_formal_readonly_recheck_final.txt`。

| 项 | 期望 | 结果（复核 1） | 结论 |
|---|---|---|---|
| 正式 HEAD / master | 7c3e4b7f86b3… | 7c3e4b7f86b3…；reflog 最新一条仍是 2026-11-06 01:52Z | 未动 |
| 第二轮分支 | c194df0 | c194df0 | 未动 |
| 被审计的第三轮分支 | 3a079d7 | 3a079d7（工作树 /workspace/quant-desk-review3 干净） | 未动 |
| HOLD registry | 4a2a2ddb…，1 条 HOLD | 4a2a2ddb…；(hold, HOLD, seq 0)；RELEASED 0 条；chain_verify ok；hold_state_checked = ('HOLD', None) | HOLD 有效 |
| 32 个账本 + 补充账本 | 清单 sha256 | 32/32 OK；补充账本全部 OK | 未动 |
| 8 笔历史 pending | 8 | 8（同一计数口径） | 未动 |
| 两个模拟账户 | 10000 / 10000 | us 10000，crypto 10000；paper_orders 0；paper_positions 0 | 未动 |
| 正式 Builder | 没有新运行 | builder_paper 最新仍是 id 36（2026-11-09 22:42Z） | 没有启动 |
| desk.sqlite | — | sha256 **ce27d1df…**（第三轮复核时是 4349b2c7…）；修改时间 2026-11-10 04:09:05Z | **变化来自例行采集，不是本任务**（见下） |
| ER_v1 防护拦截日志 | — | 修改时间仍是 11-05 07:52Z | 没有触碰受保护路径 |
| 正式工作区 git status | 第二轮快照 | 多了两个例程生成的 findings 文件：`findings_20261110T000642`（第三轮已记录）和 `findings_20261110T040911` | 是例程输出 |

**desk.sqlite 为什么变了：** job_runs 新增了 id 38 = `collectors`，开始 04:08:54Z，结束 04:09:05Z，status ok，message “collectors finished”（`evidence/wp37_desk_readonly_detail_1.txt`，只读查询）。数据库主文件的修改时间 04:09:05.08Z 与这条记录的结束时间完全吻合；`findings_20261110T040911` 也是同一次例程（每 4 小时一次，04:00Z 那一档）写的。这是正常的例程活动，不是本任务造成的：
- 本阶段所有测试、变异、回放都在临时副本或我的工作树里运行，`DESK_ROOT = Path(__file__).parents[2]`，指向副本自己的目录，碰不到正式 db；
- 本阶段对正式 db 只做过 `mode=ro` 读取；
- 账户、订单、持仓、builder 行都没有变化，各表行数记录在 `evidence/wp37_desk_readonly_detail_1.txt`（paper_orders 0，paper_positions 0，job_runs 38）。
另外看到 `db/desk.sqlite-wal`（0 字节，04:27:42Z）和 `-shm`，这是 SQLite 在 WAL 模式下读者打开数据库时产生的辅助文件；`-shm` 的时间 04:32:12Z 对应本次只读复核。04:27:42Z 那次打开不是本工作流做的（当时我只在 /tmp 副本里跑变异），可能是并行的另一个任务做了读取，**NOT VERIFIED**。

**结论：PASS**（正式系统没有因本任务产生任何写入；HOLD 有效；账本 / pending / 账户都没变）。
