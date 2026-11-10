# 第三阶段：缺陷与风险清单

“已修”指在 `sprint/morning-20261110-phase3-acceptance` 上修复（被审计分支没有改动）。每个缺陷都有一个演示测试（`tests/test_phase3_acceptance_defects.py`）。

## 1. 本次审计发现的缺陷
| ID | 项 | 严重度 | 描述 | 演示测试 | 状态 | 修复提交 |
|---|---|---|---|---|---|---|
| DEF-T1 | P1-T | 高 | 没有货币标记的整数价格完全不识别：带日期但写错的收盘价“SPY 收盘 2026-11-09 = 999”、“BTC … = 104523”给出 CONSISTENT（fail-open） | a01、a02、a10 | 已修 | ad868a3 |
| DEF-T2 | P1-T | 中 | 符号区分大小写；不认 BTCUSDT / ETH-USD 这类写法 → 价格被忽略 | a03、a04、a08 | 已修 | ad868a3 |
| DEF-T3 | P1-T | 中 | 全角数字 / 字母 / 标点没有归一化 | a05、a09 | 已修（NFKC） | ad868a3 |
| DEF-T4 | P1-T | 中 | 没有可识别符号的行只在出现“收盘”时才检查；“最新价/报价/价格”这类行直接放过 | a06 | 已修 | ad868a3 |
| DEF-T5 | P1-T | 中 | 整数后面跟逗号 / 全角逗号时被当作千分位排除：“= 999，” → CONSISTENT（本阶段补杀变异 P07 时发现） | a12 | 已修 | 2ecb19e（红灯 9e2c15b） |
| DEF-F1 | P1-F | 高 | 订单状态 FILLED，但成交事件为 0 或不够时，fills 仍被当作“已证明”；SUBMITTED/CANCELLED 订单实际已全部成交也不提示 | f01、f06、f09（对照） | 已修：成交事件来源完整时判为冲突，否则 NOT_VERIFIED | ad868a3 |
| DEF-F2 | P1-F | 高 | 成交数量超过订单数量（超额成交）不报 | f02 | 已修 | ad868a3 |
| DEF-F3 | P1-F | 高 | 成交数量为负或为 0 照常计入，filled_qty 可以是负数 | f03 | 已修（冲突） | ad868a3 |
| DEF-F4 | P1-F | 中 | order_id 重复会被静默合并；缺 order_id 也不报 | f04、f05 | 已修（重复 = 冲突；缺失 = NOT_VERIFIED） | ad868a3 |
| DEF-F5 | P1-F | 低 | 晨报只显示订单数和成交事件数，不显示成交数量 | f08 | 已修（显示“成交数量”） | ad868a3 |
| DEF-A1 | P0-A | 中 | save_brief 从 `<--root>/src` 加载核验代码：数据目录可以带一份忽略真实时钟 / 永远返回 CONSISTENT 的检查器 | r01 | 已修（只从脚本所在仓库加载） | ad868a3 |
| DEF-B1 | P0-B | 中 | 下游 `scripts/brief_lookup.py` 只核对 sha256：INCONSISTENT 的晨报照样返回“通过”、退出码 0、`--path-only` 照样给路径 | x01（strict xfail） | **未修，BLOCKED**：会改变 verify_first_run / e2e 链的 CLI 约定，需要用户批准 | — |
| DEF-B2 | P0-B | 中 | save_brief / morning_brief 在 INCONSISTENT / NOT_VERIFIED 时退出码仍为 0，只看退出码的调度器会当作成功 | 代码审查（save_brief.main 总是 return 0；morning_brief.main 正常返回） | **未修，BLOCKED**：例程调度器在仓库外，改退出码可能触发例程重试、产生 _v2 晨报，需要批准 | — |
| DEF-B3 | P0-B | 低（早已存在） | morning_brief 用 `path.write_text` 覆盖 `brief_{day}.md`，不写 brief_registry；会覆盖例程代理已经保存的同名晨报（之后 brief_lookup 的 sha 对不上，结果是“尚未验证”，属于保守失败） | 代码审查（7c3e4b7 / c194df0 / 3a079d7 都有这一行） | 未修（不是本轮引入），BLOCKED | — |
| DEF-H1 | P1-H | 中（已知 R3-3） | 删掉最后一条或最后几条 HOLD 记录后，剩下的链仍然合法 | x02（strict xfail） | **未修，BLOCKED**：需要 HOLD 写入方在 run 目录或单独文件里记录链尾 hash（外部锚点） | — |
| DEF-H2 | P1-H | 中 | 链没有密钥、也没有外部锚点：整份重新生成、换了状态的 registry 也能通过验证 | x03（strict xfail） | **未修，BLOCKED**（与 H1 同一个根因） | — |
| DEF-A3 | P0-A（残留） | 中 | `sched_data` 在设置 `QD_NOW_UTC` 时把模拟时间写进行情 meta 的 `fetch_time_utc`，CC_v1 据此判断收盘。如果模拟时间落在真实抓取时刻和晨报时刻之间，盘中K线会被当成已收盘 | 代码审查：sched_data.py 第 70–72、136、139–140、163 行 | **未修，BLOCKED**：sched_data 是已登记的闸门文件。缓解措施：设了 QD_NOW_UTC 的 Builder 运行会被强制标为 test（run_gate）；抓取时间晚于现在会报 timestamp_anomaly → DATA_ERROR | — |
| DEF-A2 | P0-A（风险） | 低 | save_brief 接受任意 `--run-id`，不核对它是不是最新 / 当天的定时运行；`--data-date` 是自由文本 | 代码审查 | 未修（会改例程约定）。收盘价仍按真实时钟和当前数据核对 | — |

## 2. 第三轮（R3-x）遗留风险的现状
| ID | 现状 |
|---|---|
| R3-1 自由文本启发式 | 范围扩大了（整数、大小写、交易对、全角、价格词、逗号），仍然 **WEAK**：中文数字、“七百五十二”、没有价格词也没有“=”的整数仍认不出；只认观察列表 7 个符号 + 4 个中文别名 |
| R3-2 Builder 不写每次运行的订单 / 成交事件 | 不变：非零成交在生产上是 **NOT VERIFIED**；改 Builder 输出需要批准（BLOCKED） |
| R3-3 HOLD 末尾截断 | 记为 DEF-H1，另加 DEF-H2（整份重新生成）——BLOCKED |
| R3-4 更严格 → 更多 NOT_VERIFIED / error | 不变（有意为之） |
| R3-5 `--root` | DEF-A1 已修（代码不再从 root 加载）；root 仍然决定数据目录（WEAK） |
| R3-6 QD_NOW_UTC | 晨报链路不受影响（PASS）；上游采集链路的残留记为 DEF-A3（BLOCKED） |
| R3-7 Q21 等价变异 | 复核成立 |
| R3-9 正式仍运行旧代码 | 不变；合入需要批准 |

## 3. 本阶段改动带来的新风险
- banner 里引用的原文经过 NFKC，全角标点会变成半角；审计时要到原文里找原句（原文保留在 banner 下面，没有改动）。
- 新增的价格词和“=”后整数规则可能产生新的 NOT_VERIFIED 噪声（例如“回合数=12”）。方向是保守的，不会因此出现虚假的 CONSISTENT。真实晨报回放的条目数没有变化（6/14/2/17）。
- 订单 / 成交的新规则目前只能在合成数据上验证：生产 Builder 还不写 `orders` / `fill_events`。

## 4. 不能算作已验证的事项（NOT VERIFIED）
生产例程中的表现；仓库外的例行调度器怎么处理 job_runs=error 或退出码；非零成交时的成交统计；`phase3i_brief_tests.py`（仍未运行）；第一轮遗留项。
