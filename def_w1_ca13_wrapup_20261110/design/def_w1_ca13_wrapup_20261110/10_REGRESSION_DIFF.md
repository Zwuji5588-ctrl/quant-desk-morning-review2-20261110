# 全量回归对比（guard 下；与基线相同的 2 个 deselect）

基线：t44ua7 tip 7bbdb55 —— 1009 passed / 3 failed（h01、g01、p1f13）/ 3 xfailed（logs/10_full_baseline_7bbdb55.log）
本轮：db4bf69 —— **1035 passed / 2 failed（h01、g01）/ 3 xfailed / 2 deselected**（logs/11_full_tip_db4bf69.log；bcbc585 结果相同）

```
base: 1015 results {'PASSED': 1009, 'XFAIL': 3, 'FAILED': 3}
fix : 1040 results {'PASSED': 1035, 'XFAIL': 3, 'FAILED': 2}
tests in base but not in fix (deleted/renamed): 0
new tests only in fix: 25  outcomes {'PASSED': 25}
new per file: {'tests/test_def_w1_ca13_wrapup.py': 23, 'tests/test_morning1110_review3.py': 2}
same test, different outcome: 1
  FAILED -> PASSED  tests/test_morning1110_review3.py::test_p1f13_order_lifecycle_modules_unchanged_from_round2
xfail/xpass set identical: True  (3 vs 3)
```

- 没有新增失败；没有测试被删除或改名；xfail 集合相同。
- p1f13：FAILED → PASSED（版本化迁移）。
- h01 / g01：仍失败，与基线相同（已登记 gate 文件与基线不一致，属于更早轮次的已知状态，本轮未触碰）。
- 新增 25 个测试全部 PASSED：test_def_w1_ca13_wrapup.py 23 个 + p1f13 新增 2 个。
- 被修改测试中的已有用例（CA3/CA4、F3/F4）结果不变（PASSED），断言改为精确类型。
