# partial_fills.py：refuse_official_db 先于自身任何写入

修改：`migrate_partial_fills(conn)` 第一条语句为（延迟导入，避免循环导入）
`from paper.account_isolation import refuse_official_db; refuse_official_db(conn)`。
**没有**加入“调用方事务即拒绝”规则（按指令）：在调用方事务内被调用时（例如 order_txn 自己的事务中的
`_persist_new_fill`），它加入该事务、不提交。

| 测试（tests/test_def_w1_ca13_wrapup.py） | 结果 |
|---|---|
| P1 正式路径 / 硬链接别名：拒绝，跟踪到的语句只有 `PRAGMA database_list`，total_changes 0，dump 与 main/-wal/-shm 字节不变，别名旁不产生 -wal | PASSED（2） |
| P2 活动 WAL（autocheckpoint=0、未检查点的帧）：正式路径拒绝且字节不变；旁边放置正式 -wal 硬链接的独立库也拒绝；持有者的数据仍在 | PASSED |
| P3 身份不确定（正式文件缺失 + QD_ALLOW_OFFICIAL=1）：失败关闭，无写入 | PASSED |
| P4 独立库：成功，重复调用幂等（remaining_qty 列、uq_paper_fills_event_id 索引） | PASSED |
| P5 调用方事务内（显式 BEGIN / BEGIN IMMEDIATE）：不拒绝、无 COMMIT/ROLLBACK/END，仍在调用方事务中，其他连接看不到变更，调用方回滚后 dump 不变 | PASSED（2） |
| P6 spy：refuse_official_db 是第一个动作，随后只有它自己的 PRAGMA | PASSED |
| P7 apply_fill_event 经 `_persist_new_fill` 走 migrate_partial_fills 仍正常；重放无副作用 | PASSED |

红测（同一测试、6b60384 代码）：P1×2、P2、P3、P6 FAILED；P4、P5、P7 PASSED（这几个是非回归测试）。
变异：W01 去掉拒绝、W02 拒绝挪到第一条自身语句之后、W03 加入调用方事务拒绝 → 全部被杀死。
