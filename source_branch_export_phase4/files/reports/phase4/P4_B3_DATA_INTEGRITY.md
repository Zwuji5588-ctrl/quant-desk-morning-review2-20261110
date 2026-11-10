# P4-B3 每日数据完整性检查与双源核验设计（准备稿）

- 工作包：P4-B3　分支：`sprint/phase4-forward-sim-prep`
- 复用现有门：CG_v1（Builder 运行前连续性门）、DQ_v1、CC_v1（收盘判定，以抓取开始时间为准，无法证明已收盘一律拒绝并记录原因）、DGS_v1（取最差状态，任一非 OK 不出信号）。本设计只规定前瞻模拟如何使用它们，不改动这些门。

## 1. 每日检查清单（每个市场、每个标的）

| # | 检查 | 通过条件 | 失败处置 |
|---|---|---|---|
| 1 | 最新 K 线存在 | 预期交易日（美股按交易所日历；加密按 UTC 日）的 K 线存在 | WAITING_DATA |
| 2 | 已收盘 | CC_v1 判定 closed（以抓取开始时间为准） | 拒绝该 K 线，记录原因 |
| 3 | 连续性 | 与上一根之间无缺口（美股跳过休市日） | WAITING_DATA；不得插值 |
| 4 | OHLC 合法 | low ≤ open/close ≤ high，volume ≥ 0，无 NaN | DATA_ERROR |
| 5 | 双源一致 | 开盘价、收盘价相对偏差 ≤ 0.10%（与 RUNBOOK 现行阈值一致） | WAITING_DATA，保存两源原始响应和哈希 |
| 6 | 成交量稳定 | 30 分钟以上两次采样一致（phase3o 规则） | 不就绪 |
| 7 | 复权一致 | 美股用不复权价成交、复权价算信号时，两者比例变化需有公司行动记录 | NOT_VERIFIED，见 docs/ADJ_PRICE_CONFLICT.md |
| 8 | 时区 | 美股 session date 为纽约日期；加密为 UTC 日 | DATA_ERROR |
| 9 | 新鲜度 | 美股 ≤ 48h、加密 ≤ 36h（watchlist max_stale_hours） | kill switch：stale data |

## 2. 双源安排

| 市场 | 主源 | 第二源 | 已知问题 |
|---|---|---|---|
| 美股 | yfinance（延迟） | Nasdaq 官方历史接口 | Nasdaq 收盘后约 5h47m 仍缺、6h46m 出现（1 次观测，WEAK）；Stooq 可作第三源核对收盘 |
| 加密 | Binance 现货（本机 HTTP 451） | OKX 公共接口 | 本机无法直连 Binance，实际主源为 OKX；需要另一个免费公共源（如 Coinbase/Kraken 公共 K 线）作第二源 —— **尚未验证可用性**，标 NOT_VERIFIED |

## 3. 经济日历

数据源未定（BLK-07）。前瞻模拟期间事件风险检查一律输出 NOT_VERIFIED，不得写成“无事件”。

## 4. 输出

每日每市场生成一条 `gate_result` 事件（P4-B2），并在日报“数据完整性”一节逐项列出；DGS_v1 取最差状态。
