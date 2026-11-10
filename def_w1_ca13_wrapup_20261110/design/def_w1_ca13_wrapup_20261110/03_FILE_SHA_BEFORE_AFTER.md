# 修改文件 sha256（before = t44ua7 代码 tip 7bbdb55；after = 本轮 tip db4bf69）

| 文件 | before (7bbdb55) | after (db4bf69) |
|---|---|---|
| src/common/db.py | 9a012629275b5507f6ed36e1fe046072944ab0f978a7581df8f2776268281f17 | a85bf743ca4609e87b438810157dda2576075ff8f5a1d0e86cd381bce14c5cda |
| src/paper/idempotency.py | 35e6df4144bb4cefc778f7a6c0c8ad3a8c880a6108314215831408ca05822773 | f75ca5262756f5d30cccc090d9343bf8792f51a8dfbb945cb805b43f37869fe1 |
| src/paper/order_txn.py | 1800c1773f2c9ee583e8b69d84ea63bf47b113a53fc861069c09383b0316293c | 1097389a27cd0978424c6d0fd27312b9ceaebfaad625739726b9c2139342a959 |
| src/paper/partial_fills.py | a262c449e6dd577ce531f6e99213f2837f96b3906ce91f33ae9a852039b31169 | bd89c4f1055cbe4eabf0aa75f56b308e82423d3dce67fc8f9e4e9fb7da8f86ca |
| tests/test_def_w1_ca13_wrapup.py | (new) | c2978f0bc79f9e9199aa21dc3c3186cfc856ed4b702082d0e785d18ab27c9d81 |
| tests/test_def_w1_ca1_ca3_remediation.py | 83e259b8b199e155fe79676a34c7a8bd7e3a5a7de42a58cfd326d98cdccf9986 | 29e0c7e9f9b9fa55a11bc04a49d76d3495e9734470c06e335b88afffb00f17b6 |
| tests/test_def_w1_r2_ca_callers.py | 49393ea31e823b222f5dcd91003e6546968725731f96aa5bca006e05d035c42c | f962846ed6895bc3b47891aef507663fd61fa57e2848e3b2219653e11bad666f |
| tests/test_morning1110_review3.py | 142de090b5169355ef9193427dd504a2a28f63e26a6345fc8d2b626e17d50099 | f6835c3a716705e031626ee6524c77a448eba1f2df5a75bfa184a7fbb43113dd |

未修改：`src/paper/engine.py`（5b5ed7fd…，见 07）、`src/paper/account_isolation.py`、`src/common/path_isolation.py`。
本轮提交（6b60384..db4bf69）：586117a（先写测试）、02ef156（生产修复）、c999684 / bcbc585（两个新测试自身缺陷修正，未放宽断言）、
db4bf69（p1f13 补一个回滚检查，杀死变异 W12）。
