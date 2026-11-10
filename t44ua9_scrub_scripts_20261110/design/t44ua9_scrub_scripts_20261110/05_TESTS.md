# 05 测试结果

## 新测试 tests/test_t44ua9_scripts_sim_db.py（10 个函数，参数化后 43 项；全部只用 tmp_path 中新建的合成库）
| 测试 | 覆盖指令第六节 |
|---|---|
| S1 静态 AST（剥除文档字符串）：无 seed_real_holdings / snapshot.json / research.sqlite / paper_sim.sqlite；无无参 get_conn/init_db；PaperEngine 必须带 db_path；无 DB_PATH / PATHS["reports"] | 不写持仓、不覆盖 snapshot、无默认正式路径 |
| R1 缺少参数 → 退出 2，消息含 "no default" | 缺路径安全退出 |
| R2 正式路径、正式目录中的新名字、仓库默认 db 目录、空路径 → 拒绝且不创建任何文件 | 无默认正式路径 |
| R3 正式库替身、硬链接别名、硬链接 -wal 旁的新名字、已存在的模拟库、父目录不存在 → 拒绝且不改变任何文件 | 不自动降级到其他库 |
| G1–G3 三个脚本在新临时库上成功；两个 10k 空仓账户；real_holdings 表 0 行；无 -wal/-shm/临时文件残留 | 临时模拟库可正常运行 |
| E1 注入异常 → 目录为空；E2 同一路径第二次运行 → 拒绝且原库不变；E3 is_official_desk_db 恒为 True → 拒绝 | 异常时无部分写入 |
| autouse 夹具：每个测试前后正式库 stat 不变、ROOT/real_holdings 与 reports/paper_engine_validation*.json 不变 | 不覆盖 snapshot / 报告 |

## 红/绿
- 红（tests-first 4bee1bb，旧脚本）：43 failed（`logs/red_scripts_4bee1bb.log`）；最终测试在旧脚本上：43 failed（`logs/red2_final_tests_on_old_scripts.log`）。
- 第一次绿（1b8429f）：6 failed（S1 误匹配文档字符串文字；引擎伴随文件 `<db>.ledger.jsonl` 残留）→ b0b0805 修复（S1 只查代码；伴随文件随 DB 一起原子链接，旧伴随文件拒绝）。
- 绿（b0b0805）：43 passed（`logs/green_scripts_b0b0805.log`）。
- 全量回归中同样 43 passed（见 07）。

## 清理扫描（不打印数值）
- 清单内容扫描、删除后复扫：见 01。
- 新分支全历史扫描：tip 0 命中，祖先 172 个敏感提交（02）。重写镜像：0（03）。
- 新归档候选与 ZIP 完整扫描：见 12。
- 行情价格误报：检测器对低精度数值要求上下文，17174 个价格巧合数值被抑制，只计数（08）。
- 按指令未做：DEF-W1 硬链接矩阵、33 个变异、16 线程压力、跨文件系统测试。
