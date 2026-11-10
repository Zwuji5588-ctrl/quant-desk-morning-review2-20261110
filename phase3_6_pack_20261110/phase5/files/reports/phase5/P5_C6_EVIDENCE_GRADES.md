# P5-C6 每个策略的证据等级与未解决问题

- 工作包：P5-C6　分支：`sprint/phase5-strategy-review`
- 数据来源：`reports/phase5/data/C2_evidence_table.json`（SHA256 `eef22c58f91935f0…`）

## 1. 分级规则（事先写入脚本 `GRADE_RULES`，阈值全部沿用第二阶段 `verdict_from` 的既有阈值，没有新调）

- **未通过**：既有 verdict=淘汰；或 OOS 总收益 ≤ 0；或 combined_cost 压力收益 ≤ 0
- **证据不足**：非未通过，且（OOS 完整往返 < 8 或 top1 盈利占比 > 0.6）
- **研究中**：非以上两类，且存在 delay_2bar 收益 ≤ 0 或 gap_adverse 收益 ≤ -0.05 的稳健性警示
- **可继续观察**：非以上三类（唯一未过项是 DSR < 0.95）。仍然不是“通过”。
- **通过**：DSR ≥ 0.95 且通过全部门槛且有可靠前瞻证据 —— 本次没有任何变体可能进入此类（无前瞻证据）

说明：任务书要求的四类状态为“研究中、证据不足、未通过、可继续观察”。“可继续观察”只表示除 DSR 外没有触发其他警示，**仍未通过**；DSR 全部 < 0.95，且没有任何前瞻证据，因此**没有任何变体可以推荐给第六阶段**。

## 2. 分级结果

| 等级 | 数量 |
|---|---|
| 通过 | 0 |
| 可继续观察 | 19 |
| 研究中 | 4 |
| 证据不足 | 11 |
| 未通过 | 15 |

## 3. 逐个变体

| 市场 | 变体@标的 | 等级 | 触发原因 | DSR | 跑输买入持有 | 未解决问题 |
|---|---|---|---|---|---|---|
| us | us_trend_sma_20_50@SPY | 证据不足 | round_trips=5<8；top1_pnl_share=0.64>0.6 | 0.607 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_trend_sma_20_50@QQQ | 证据不足 | round_trips=6<8；top1_pnl_share=0.65>0.6 | 0.396 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_trend_sma_20_50@MSFT | 未通过 | oos_total_return<=0；combined_cost_ret<=0 | 0.124 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2 |
| us | us_trend_sma_20_50@NVDA | 可继续观察 | dsr=0.375<0.95 | 0.375 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_trend_sma_50_200@SPY | 证据不足 | round_trips=1<8；top1_pnl_share=1.00>0.6 | 0.510 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_trend_sma_50_200@QQQ | 证据不足 | round_trips=1<8；top1_pnl_share=1.00>0.6 | 0.463 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_trend_sma_50_200@MSFT | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.090 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2 |
| us | us_trend_sma_50_200@NVDA | 证据不足 | round_trips=1<8；top1_pnl_share=1.00>0.6 | 0.501 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_1.5@SPY | 可继续观察 | dsr=0.432<0.95 | 0.432 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_1.5@QQQ | 可继续观察 | dsr=0.417<0.95 | 0.417 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_1.5@MSFT | 研究中 | delay_2bar_ret<=0 | 0.267 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_1.5@NVDA | 可继续观察 | dsr=0.706<0.95 | 0.706 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_2.0@SPY | 可继续观察 | dsr=0.475<0.95 | 0.475 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_2.0@QQQ | 未通过 | combined_cost_ret<=0 | 0.162 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_2.0@MSFT | 研究中 | delay_2bar_ret<=0 | 0.260 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_mr_z_20_2.0@NVDA | 可继续观察 | dsr=0.713<0.95 | 0.713 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2x_hold5@SPY | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.065 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2 |
| us | us_volspike_2x_hold5@QQQ | 未通过 | phase2_verdict=淘汰 | 0.147 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2x_hold5@MSFT | 可继续观察 | dsr=0.182<0.95 | 0.182 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2x_hold5@NVDA | 证据不足 | round_trips=4<8 | 0.267 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2.5x_hold3@SPY | 证据不足 | round_trips=1<8；top1_pnl_share=1.00>0.6 | 0.289 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2.5x_hold3@QQQ | 证据不足 | round_trips=1<8；top1_pnl_share=1.00>0.6 | 0.147 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2.5x_hold3@MSFT | 证据不足 | round_trips=5<8；top1_pnl_share=0.74>0.6 | 0.665 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volspike_2.5x_hold3@NVDA | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.123 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2 |
| us | us_volregime_calm_sma2050@SPY | 可继续观察 | dsr=0.315<0.95 | 0.315 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volregime_calm_sma2050@QQQ | 可继续观察 | dsr=0.478<0.95 | 0.478 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volregime_calm_sma2050@MSFT | 可继续观察 | dsr=0.433<0.95 | 0.433 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| us | us_volregime_calm_sma2050@NVDA | 可继续观察 | dsr=0.632<0.95 | 0.632 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有 |
| crypto | crypto_trend_sma_20_50@BTC | 可继续观察 | dsr=0.280<0.95 | 0.280 | 否 | DSR<0.95（门槛不变）；无前瞻证据；所在市场 PBO>0.5 |
| crypto | crypto_trend_sma_20_50@ETH | 可继续观察 | dsr=0.296<0.95 | 0.296 | 否 | DSR<0.95（门槛不变）；无前瞻证据；所在市场 PBO>0.5 |
| crypto | crypto_trend_sma_20_50@BNB | 可继续观察 | dsr=0.303<0.95 | 0.303 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_trend_sma_50_200@BTC | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.108 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_trend_sma_50_200@ETH | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.032 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_trend_sma_50_200@BNB | 证据不足 | round_trips=3<8；top1_pnl_share=0.84>0.6 | 0.327 | 否 | DSR<0.95（门槛不变）；无前瞻证据；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_1.5@BTC | 研究中 | delay_2bar_ret<=0 | 0.222 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_1.5@ETH | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.078 | 否 | DSR<0.95（门槛不变）；无前瞻证据；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_1.5@BNB | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.131 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_2.0@BTC | 研究中 | delay_2bar_ret<=0 | 0.245 | 否 | DSR<0.95（门槛不变）；无前瞻证据；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_2.0@ETH | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.044 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_mr_z_20_2.0@BNB | 可继续观察 | dsr=0.258<0.95 | 0.258 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_volspike_2x_hold5@BTC | 可继续观察 | dsr=0.201<0.95 | 0.201 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_volspike_2x_hold5@ETH | 可继续观察 | dsr=0.400<0.95 | 0.400 | 否 | DSR<0.95（门槛不变）；无前瞻证据；所在市场 PBO>0.5 |
| crypto | crypto_volspike_2x_hold5@BNB | 未通过 | combined_cost_ret<=0 | 0.182 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 1.76 < 2；所在市场 PBO>0.5 |
| crypto | crypto_volspike_3x_hold3@BTC | 证据不足 | round_trips=5<8 | 0.167 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_volspike_3x_hold3@ETH | 未通过 | phase2_verdict=淘汰；combined_cost_ret<=0 | 0.139 | 否 | DSR<0.95（门槛不变）；无前瞻证据；盈亏平衡成本倍数 1.46 < 2；所在市场 PBO>0.5 |
| crypto | crypto_volspike_3x_hold3@BNB | 未通过 | phase2_verdict=淘汰；oos_total_return<=0；combined_cost_ret<=0 | 0.000 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；盈亏平衡成本倍数 0.00 < 2；所在市场 PBO>0.5 |
| crypto | crypto_volregime_calm_sma2050@BTC | 可继续观察 | dsr=0.218<0.95 | 0.218 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
| crypto | crypto_volregime_calm_sma2050@ETH | 未通过 | combined_cost_ret<=0 | 0.168 | 否 | DSR<0.95（门槛不变）；无前瞻证据；盈亏平衡成本倍数 1.02 < 2；所在市场 PBO>0.5 |
| crypto | crypto_volregime_calm_sma2050@BNB | 可继续观察 | dsr=0.264<0.95 | 0.264 | 是 | DSR<0.95（门槛不变）；无前瞻证据；OOS 跑输买入持有；所在市场 PBO>0.5 |
