# P1-F13 版本化迁移（tests/test_morning1110_review3.py）

## 原规则（保留为证据）
`test_p1f13_order_lifecycle_modules_unchanged_from_round2`：4 个订单生命周期模块
（order_txn / partial_fills / engine / idempotency）必须与 round-2 提交 `c194df06` 逐字节一致。
t44ua7（81e4be5，经授权的 CA-1/CA-3 整改）修改了 order_txn / engine / idempotency，因此该测试在 7bbdb55 上为 FAILED
（基线 3 个失败之一）。原函数体**逐字保留**为 `_p1f13_legacy_strict_round2_check()`（不被 pytest 收集），
并由新测试证明它现在仍然会失败、且只在有已批准后续版本的模块上失败。

## 新规则：版本化冻结（fail closed）
- `P1F13_VERSIONS`：每个模块一条版本链，第一项必须是 `round2`（commit c194df06，sha256 必须等于 `git show c194df06:<file>`
  的实际 sha256），后续每一项都必须带 `approval` 说明；**当前文件必须等于链上最后一个版本**。
- 没有后续批准版本的模块严格冻结在 round2。
- 以下情况全部判失败：manifest 中有未知模块；模块缺失或链为空；条目格式错误或 sha 不是 64 位十六进制；版本名重复；
  后续版本缺少 approval；链不以 round2/c194df06 开头；round2 sha 与 git blob 不符或无法读取；当前文件缺失；
  当前字节与最后一个版本不符（包括回滚到更早的已批准版本）。

| 模块 | 链 |
|---|---|
| order_txn.py | round2 b691042c… → t44ua7 1800c177… → t44ua8 1097389a… |
| partial_fills.py | round2 a262c449… → t44ua8 bd89c4f1…（t44ua7 未改） |
| engine.py | round2 c84bc5a3… → t44ua7 5b5ed7fd…（t44ua8 未改） |
| idempotency.py | round2 622a1fd9… → t44ua7 35e6df41… → t44ua8 f75ca526… |

## 测试
- `test_p1f13_order_lifecycle_modules_unchanged_from_round2`（保留原名以便回归逐项对比）：版本化检查无错误 → PASSED（原为 FAILED）。
- `test_p1f13_legacy_rule_still_detects_the_recorded_drift`（新）：原严格规则仍抛 AssertionError；只有带后续版本的模块与 round2 不同。
- `test_p1f13_versioned_freeze_fails_closed_on_synthetic_bad_manifests`（新）：用合成的坏 manifest 逐项验证上面每一种失败情况。
- 变异 W10–W13（去掉未知模块检查 / 不核验 round2 锚点 / 接受任意已批准版本 / 容忍文件缺失）全部被杀死（W12 起初存活，补了回滚检查后被杀死）。

## 局限
- 版本链中的 approval 文本只是记录，不是密码学签名；有人同时修改代码和 manifest 时测试无法识别。
  批准的真实性依赖代码审查（NOT VERIFIED by test）。
