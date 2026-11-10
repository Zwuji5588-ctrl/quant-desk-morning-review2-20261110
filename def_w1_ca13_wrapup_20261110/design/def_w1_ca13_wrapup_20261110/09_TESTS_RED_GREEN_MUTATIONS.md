# 测试：先红后绿 + 变异

所有数据库测试只使用 pytest tmp_path 下新建的合成库；正式库替身为 tmp 下的合成 desk.sqlite（monkeypatch OFFICIAL_DESK_DB）。
全部运行均在 `git archive` 临时副本中执行，并加载 W1R2 系统级访问 guard（PYTHONPATH=/tmp/w1r2_guard）；本轮所有运行 guard 事件 0（未生成事件日志）。

| 运行 | 版本 | 结果 | 日志 |
|---|---|---|---|
| 红 | 586117a（新测试 + 6b60384 代码） | 61 failed / 71 passed：W1、W2、P1×2、P2、P3、P6、P7*、C1、C2×5、t44ua7 的 CA3/CA4 精确类型 31 个、F3×12、F4、p1f13×3 | logs/05_… |
| 红 2 | bcbc585 的测试 + 6b60384 的 db.py / partial_fills.py | W2、P1×2 FAILED，P7 PASSED | logs/05b_… |
| 绿 1 | 02ef156 | 173 passed / 2 failed（W2、P7：新测试自身缺陷） | logs/06a_… |
| 绿 2 | c999684 | 173 / 2（同上，修正不完整） | logs/06b_… |
| 绿 | bcbc585 | 175 passed / 0 failed | logs/06_… |

*P7 在第一次红测中因测试自身缺陷（KeyError）失败，修正后在旧代码上 PASSED（非回归测试）。
两个测试缺陷的修正：W2 原来把文档字符串里的英文单词 “executed” 误判为 SQL——改为通过 AST 去掉文档字符串后再检查，
并新增“函数体不调用 execute/executemany/executescript/commit”的 AST 断言（更严格）；P7 原来读取了 apply_fill_event 返回值中不存在的键——改为直接查询表。

## 变异（tools/wrapup_mutations.py，db4bf69，logs/20_mutations_db4bf69.json）：13/13 被杀死
W01–W03 partial_fills；W04–W07 CallerTransactionOpen（W06 是因收集错误而“杀死”）；W08 seed 改成静默 no-op；
W09 seed 写入占位行；W10–W13 p1f13 检查器。
在 bcbc585 上 W12 曾存活（logs/20a_…），因此在 db4bf69 中补充了“回滚到更早的已批准版本必须失败”的检查。
