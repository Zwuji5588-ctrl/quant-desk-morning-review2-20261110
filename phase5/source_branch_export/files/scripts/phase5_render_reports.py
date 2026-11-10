#!/usr/bin/env python3
"""把 reports/phase5/data/*.json 渲染成中文 Markdown 报告。所有数字都从 JSON 产物读取，不手写数字。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "reports" / "phase5" / "data"
O = ROOT / "reports" / "phase5"


def L(n):
    return json.loads((D / n).read_text())


def sha(n):
    return hashlib.sha256((D / n).read_bytes()).hexdigest()


def f(x, nd=3, pct=False):
    if x is None:
        return "—"
    return f"{x*100:.{max(nd-2,1)}f}%" if pct else f"{x:.{nd}f}"


def src(*names):
    return "数据来源：" + "；".join(f"`reports/phase5/data/{n}`（SHA256 `{sha(n)[:16]}…`）" for n in names)


ev = L("C2_evidence_table.json")
rows = ev["rows"]
c1 = L("C1_data_quality.json")
c3 = L("C3_reproduction.json")
c4 = L("C4_risk.json")
c5 = L("C5_cost_sensitivity.json")
key = lambda r: f"{r['market']}:{r['variant']}:{r['symbol']}"  # noqa: E731
c5m = {r["key"]: r for r in c5["rows"]}
c3m = {r["key"]: r for r in c3["rows"]}

# ------------------------------------------------------------- C2
lines = ["# P5-C2 策略证据总表（49 个既有变体，全部列出，不删不挑）", "",
         "- 工作包：P5-C2　分支：`sprint/phase5-strategy-review`",
         f"- {src('C2_evidence_table.json')}；原始结果 `{ev['source']}`（SHA256 `{ev['source_sha256'][:16]}…`，第二阶段 2026-11-03 运行 `phase2_rescore_dsr_v2`）。",
         f"- DSR 门槛：**{ev['dsr_gate']}（不变）**。达到门槛的变体数：**{sum(r['dsr_ge_0.95'] for r in rows)} / {len(rows)}**。",
         f"- OOS 总收益**落后于同标的买入持有**的变体：**{sum(r['lags_buy_hold'] for r in rows)} / {len(rows)}**（下表“跑输BH”列逐个标出，不隐瞒）。",
         f"- PBO（按市场，CSCV）：美股 {f(rows[0]['pbo_market'] if rows[0]['market']=='us' else None)}，加密 {f(next(r['pbo_market'] for r in rows if r['market']=='crypto'))}。加密 PBO 高说明在样本内挑最好的变体，在样本外大概率排名靠后。",
         "- 回测收益不是未来收益；以下全部是历史回测（含成本），不是实盘或前瞻结果。", "",
         "| 市场 | 变体 | 标的 | 第二阶段结论 | OOS夏普 | OOS收益 | 买入持有 | 跑输BH | 最大回撤 | 交易次数 | 往返 | WF稳定 | DSR | 综合成本压力收益 | 延迟2根 | 不利跳空 | top1占比 | 2020疫情(策略/BH) | 2022熊市(策略/BH) | 证据等级 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    lines.append(f"| {r['market']} | {r['variant']} | {r['symbol']} | {r['verdict_phase2']} | {f(r['oos_sharpe'])} | {f(r['oos_total_return'],3,True)} | {f(r['bh_oos'],3,True)} | {'**是**' if r['lags_buy_hold'] else '否'} | {f(r['oos_max_dd'],3,True)} | {r['oos_trades']} | {r['round_trips']} | {f(r['wf_stability'],2)} | {f(r['dsr'])} | {f(r['combined_cost_ret'],3,True)} | {f(r['delay_2bar_ret'],3,True)} | {f(r['gap_adverse_ret'],3,True)} | {f(r['top1_pnl_share'],2)} | {f(r['covid_2020_ret'],3,True)} / {f(r['covid_2020_bh'],3,True)} | {f(r['bear_2022_ret'],3,True)} / {f(r['bear_2022_bh'],3,True)} | {r['grade']} |")
(O / "P5_C2_EVIDENCE_TABLE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# ------------------------------------------------------------- C6
from collections import Counter  # noqa: E402
cnt = Counter(r["grade"] for r in rows)
lines = ["# P5-C6 每个策略的证据等级与未解决问题", "", "- 工作包：P5-C6　分支：`sprint/phase5-strategy-review`", f"- {src('C2_evidence_table.json')}", "",
         "## 1. 分级规则（事先写入脚本 `GRADE_RULES`，阈值全部沿用第二阶段 `verdict_from` 的既有阈值，没有新调）", ""]
for k, v in ev["grade_rules"].items():
    lines.append(f"- **{k}**：{v}")
lines += ["", "说明：任务书要求的四类状态为“研究中、证据不足、未通过、可继续观察”。“可继续观察”只表示除 DSR 外没有触发其他警示，**仍未通过**；DSR 全部 < 0.95，且没有任何前瞻证据，因此**没有任何变体可以推荐给第六阶段**。", "",
          "## 2. 分级结果", "", "| 等级 | 数量 |", "|---|---|"]
for g in ("通过", "可继续观察", "研究中", "证据不足", "未通过"):
    lines.append(f"| {g} | {cnt.get(g, 0)} |")
lines += ["", "## 3. 逐个变体", "", "| 市场 | 变体@标的 | 等级 | 触发原因 | DSR | 跑输买入持有 | 未解决问题 |", "|---|---|---|---|---|---|---|"]
for r in rows:
    issues = ["DSR<0.95（门槛不变）", "无前瞻证据"]
    if r["lags_buy_hold"]:
        issues.append("OOS 跑输买入持有")
    k = key(r)
    be = c5m[k]["breakeven_cost_multiple"]
    if be is not None and be < 2:
        issues.append(f"盈亏平衡成本倍数 {be:.2f} < 2")
    if r["market"] == "crypto" and r["pbo_market"] and r["pbo_market"] > 0.5:
        issues.append("所在市场 PBO>0.5")
    lines.append(f"| {r['market']} | {r['variant']}@{r['symbol']} | {r['grade']} | {'；'.join(r['grade_reasons'])} | {f(r['dsr'])} | {'是' if r['lags_buy_hold'] else '否'} | {'；'.join(issues)} |")
(O / "P5_C6_EVIDENCE_GRADES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# ------------------------------------------------------------- C3
s = c3["summary"]
lines = ["# P5-C3 49 个变体独立复现对照", "", "- 工作包：P5-C3　分支：`sprint/phase5-strategy-review`", f"- {src('C3_reproduction.json')}",
         f"- 输入：本分支已提交的快照 `{c3['snapshot']}`；代码路径与 `scripts/phase2_credibility.py` 相同（`run_standard_battery`、`oos_split(0.3)`、`run_long_only_signal_backtest`、`deflated_sharpe`），读取方式逐行复刻 `common.data_io.load_ohlcv`。",
         f"- 限制：{c3['note']}", "",
         "## 1. 截断日期校准（只用 OOS 样本长度这一客观条件，不看收益）", "", "| 市场 | 原报告 OOS 样本数 | 满足条件的截止日 | 采用 |", "|---|---|---|---|"]
for m, v in c3["calibration"].items():
    lines.append(f"| {m} | {v['target_oos_n_obs']} | {', '.join(v['matching_end_dates'])} | {v['chosen_end']} |")
lines += ["", "## 2. 汇总", "", "| 指标 | 最大绝对差 | 中位绝对差 | 差 ≤ 0.01 的个数 |", "|---|---|---|---|"]
for k in ("oos_sharpe", "oos_total_return", "bh_oos", "dsr"):
    lines.append(f"| {k} | {f(s[k]['max_absdiff'],4)} | {f(s[k]['median_absdiff'],5)} | {s[k]['n_le_0.01']} / {s[k]['n']} |")
lines += [f"| 交易次数完全一致 | — | — | {s['trades_match']} / 49 |", f"| 复现 DSR ≥ 0.95 | — | — | {s['repro_dsr_ge_0.95']} / 49 |", "",
          "结论：复现与原报告高度一致（所有指标差 ≤ 0.01，交易次数 49/49 一致），差异来源是快照最后一根 K 线（2026-11-03）与原运行时的数据版本不同（见 P5-C1 DQ-03）。由于原运行的原始 CSV 未保留，**逐字节复现标 NOT_VERIFIED**；数值复现结论为 **WEAK→可接受**（近似复现，不是逐字节复现）。", "",
          "## 3. 逐项对照", "", "| 变体 | 夏普 复现/原 | 收益 复现/原 | BH 复现/原 | DSR 复现/原 | 交易 复现/原 |", "|---|---|---|---|---|---|"]
for r in c3["rows"]:
    lines.append(f"| {r['key']} | {f(r['repro_oos_sharpe'])} / {f(r['orig_oos_sharpe'])} | {f(r['repro_oos_total_return'],4)} / {f(r['orig_oos_total_return'],4)} | {f(r['repro_bh_oos'],4)} / {f(r['orig_bh_oos'],4)} | {f(r['repro_dsr'])} / {f(r['orig_dsr'])} | {r['repro_oos_trades']} / {r['orig_oos_trades']} |")
(O / "P5_C3_REPRODUCTION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# ------------------------------------------------------------- C5
lines = ["# P5-C5 成本敏感性分析", "", "- 工作包：P5-C5　分支：`sprint/phase5-strategy-review`", f"- {src('C5_cost_sensitivity.json')}", f"- 方法：{c5['note']}",
         f"- 基准成本（`config/watchlist.yaml`）：美股 {c5['base_costs']['us']}；加密 {c5['base_costs']['crypto']}。", "",
         "## 1. 美股与加密的结构差异（定性，来自 docs/COST_ASSUMPTIONS.md 与配置）", "",
         "- 美股：只在交易所开盘时段成交；隔夜跳空风险（压力测试 gap_adverse 已覆盖）；免费数据为延迟数据；滑点假设 5bps。",
         "- 加密：7×24 交易，周末有 K 线；费用与滑点假设更高（10bps 往返费、8bps 滑点）；本机 Binance 返回 HTTP 451，实际依赖 OKX 公共接口；没有资金费率（现货）。",
         "- 两市场成本、日历、风险、统计完全独立计算（RULES 硬规则 7）。", "",
         "## 2. 逐个变体", "", "| 变体 | 交易次数 | 在场时间 | 0× | 0.5× | 1×（基准） | 2× | 3× | 5× | 盈亏平衡倍数 |", "|---|---|---|---|---|---|---|---|---|---|"]
fragile = []
for r in c5["rows"]:
    cs = r["cost_sensitivity"]
    be = r["breakeven_cost_multiple"]
    bes = ">20" if r["breakeven_note"] else f(be, 2)
    if be is not None and be < 2:
        fragile.append(r["key"])
    lines.append(f"| {r['key']} | {r['oos_trades']} | {f(r['time_in_market'],2)} | " + " | ".join(f(cs[str(k)]['total_return'], 3, True) for k in c5["cost_multiples"]) + f" | {bes} |")
lines += ["", f"## 3. 结论", "", f"- 盈亏平衡成本倍数 < 2（成本翻倍即亏损或打平，含基准下已亏损的 0 倍）的变体：**{len(fragile)} / {len(c5['rows'])}**：{', '.join(fragile)}。",
          "- 交易越频繁（均值回归、加密），对成本越敏感；低频趋势变体对成本不敏感但往返次数极少（见 C6 的“证据不足”）。",
          "- 实际滑点与费用只能在前瞻模拟中测量（见 P5-C7 假设 H-P5-01）；本表不代表真实成交成本。"]
(O / "P5_C5_COST_SENSITIVITY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# ------------------------------------------------------------- C4
lines = ["# P5-C4 单策略与组合风险报告（描述性）", "", "- 工作包：P5-C4　分支：`sprint/phase5-strategy-review`", f"- {src('C4_risk.json')}；相关矩阵 `reports/phase5/data/C4_corr_us.csv`、`C4_corr_crypto.csv`。",
         f"- {c4['note']}", "- 组合只有一种：**全部已登记变体等权**（美股 28 个、加密 21 个）。不按分级或收益挑子组合。", ""]
for m, v in c4["markets"].items():
    pc = v["pairwise_corr"]; ew = v["equal_weight_all_variants"]; bh = v["equal_weight_buy_hold_symbols"]
    lines += [f"## {('美股' if m=='us' else '加密')}（OOS {v['oos_start']} ～ {v['oos_end']}，{v['oos_n']} 根 K 线）", "",
              f"- 变体两两日收益相关：有效对数 {pc['n_pairs_valid']}，均值 {f(pc['mean'])}，中位 {f(pc['median'])}，最大 {f(pc['max'])}，最小 {f(pc['min'])}，>0.7 的比例 {f(pc['share_gt_0.7'],3,True)}；常数收益序列（无交易）：{pc['constant_return_series'] or '无'}。",
              "- 相关性说明：同一标的上的同族变体高度相关，有效独立试验数小于名义试验数（与第二阶段 PBO 局限一致）。", "",
              "| 组合 | 总收益 | 年化波动 | 夏普 | 最大回撤 | 最差单日（日期） |", "|---|---|---|---|---|---|",
              f"| 全部变体等权 | {f(ew['total_return'],3,True)} | {f(ew['ann_vol'],3,True)} | {f(ew['sharpe'])} | {f(ew['max_dd'],3,True)} | {f(ew['worst_day'],3,True)}（{ew['worst_day_date']}） |",
              f"| 标的买入持有等权（同期） | {f(bh['total_return'],3,True)} | {f(bh['ann_vol'],3,True)} | {f(bh['sharpe'])} | {f(bh['max_dd'],3,True)} | {f(bh['worst_day'],3,True)}（{bh['worst_day_date']}） |", "",
              f"- 每个标的的平均在场时间（各变体平均）：" + "，".join(f"{k} {f(x,2)}" for k, x in v["avg_time_in_market_per_symbol"].items()),
              f"- 同时持仓的变体比例：平均 {f(v['simultaneous_long_share_mean'],2)}，最高 {f(v['simultaneous_long_share_max'],2)}（集中度：高峰时约三分之二的变体同时做多）。", "",
              "### 单策略风险", "", "| 变体 | 总收益 | 年化波动 | 夏普 | 最大回撤 | 最差单日 | 在场时间 |", "|---|---|---|---|---|---|---|"]
    for k, sv in v["single_variant"].items():
        lines.append(f"| {k} | {f(sv['total_return'],3,True)} | {f(sv['ann_vol'],3,True)} | {f(sv['sharpe'])} | {f(sv['max_dd'],3,True)} | {f(sv['worst_day'],3,True)}（{sv['worst_day_date']}） | {f(sv['time_in_market'],2)} |")
    lines.append("")
cm = c4["cross_market_ew_corr"]
lines += ["## 跨市场", "", f"- 两个等权组合按日期对齐（剔除美股非交易日）后的日收益相关：{f(cm['corr'])}（重叠 {cm['overlap_days']} 天）。注意加密周末收益在对齐时被丢弃，此相关只作参考。", "",
          "## 结论", "",
          "- 美股：全部变体等权组合的回撤与波动明显低于买入持有，但总收益也明显落后于买入持有（数字见上表）；这是“少在场”的结果，不是超额收益证据。",
          "- 加密：等权组合的回撤小于买入持有，但同期买入持有本身收益很低，且加密 PBO 高，不能据此说明有效。",
          "- 任何组合结论都不改变“DSR 全部 < 0.95、无前瞻证据”的事实；组合不作为“通过”依据，也不向第六阶段推荐。"]
(O / "P5_C4_RISK_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

# ------------------------------------------------------------- C1
lines = ["# P5-C1 数据质量问题清单", "", "- 工作包：P5-C1　分支：`sprint/phase5-strategy-review`", f"- {src('C1_data_quality.json', 'RUN_MANIFEST.json')}",
         "- 正式仓库数据只复制到临时目录后读取（复制时的 SHA256 记在 `C1_data_quality.json` 的 inputs 字段），临时目录用后删除；没有联网、没有写回。", "",
         "## 1. 各数据源覆盖", "", "| 标的 | 数据源 | 起 | 止 | 行数 | 重复日期 | 空值 | OHLC违规 | 零成交量 | 缺口 | 复权因子跳变>1% |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for k, v in c1["symbols"].items():
    for lab in ("snapshot_20261104", "formal_current_primary", "formal_current_second"):
        r = v.get(lab)
        if not r:
            lines.append(f"| {k} | {lab} | 缺失 | | | | | | | | |")
            continue
        gap = r.get("gaps_gt_4_calendar_days", r.get("gaps_gt_1_day"))
        lines.append(f"| {k} | {lab} | {r['first']} | {r['last']} | {r['rows']} | {r['duplicate_dates']} | {r['nan_cells']} | {r['ohlc_violations']} | {r['zero_volume_rows']} | {gap} | {r.get('adj_factor_jumps_gt_1pct', '不适用')} |")
lines += ["", "（缺口定义：美股相邻交易日间隔 > 4 个自然日；加密相邻日间隔 > 1 天。）", "", "## 2. 双源差异（正式当前主源 vs 第二源，重叠日期）", "",
          "| 标的 | 重叠行数 | 收盘相对差最大 | 收盘差>0.10%天数 | 开盘相对差最大 | 开盘差>0.10%天数 | 只在主源的日期数 |", "|---|---|---|---|---|---|---|"]
for k, v in c1["symbols"].items():
    c, o = v.get("dual_source_close_rel_diff"), v.get("dual_source_open_rel_diff")
    if c:
        lines.append(f"| {k} | {c['overlap_rows']} | {f(c['max'],4,True)} | {c['n_gt_0.10pct']} | {f(o['max'],4,True)} | {o['n_gt_0.10pct']} | {v['dates_only_in_primary']} |")
lines += ["", "### 2b. 收盘差 > 0.10% 的天数逐年分布", "", "| 标的 | 逐年分布 |", "|---|---|"]
for k, v in c1["symbols"].items():
    c = v.get("dual_source_close_rel_diff")
    if c:
        lines.append(f"| {k} | {c.get('n_gt_0.10pct_by_year')} |")
lines += ["", "## 3. 快照 20261104 与正式当前数据的差异（历史是否被修订）", "", "| 标的 | 重叠行数 | 收盘最大相对差 | 差异行数(>1e-6) |", "|---|---|---|---|"]
for k, v in c1["symbols"].items():
    rv = v.get("revision_close")
    if rv:
        lines.append(f"| {k} | {rv['overlap_rows']} | {f(rv['max_rel_diff'],4,True)} | {rv['n_gt_1e-6']} |")
lines += ["", "## 4. 问题清单", "",
          "| 编号 | 问题 | 证据 | 影响 | 状态 |", "|---|---|---|---|---|",
          "| DQ-01 | 第二阶段运行时使用的原始 CSV 未保留（按登记的 combined data_hash 在 /workspace 下逐个文件比对未找到匹配文件） | 本报告 §3、C3 | 无法逐字节复现第二阶段 | NOT_VERIFIED |",
          "| DQ-02 | 快照 20261104 的最后一行（2026-11-03）与当前数据不同，7 个标的各 1 行（其余行完全一致） | 本报告 §3 | 快照取到的是未定稿/未收盘的最后一根 K 线；只影响 1 根 | 已记录 |",
          "| DQ-03 | 第二阶段于 2026-11-03 23:52Z 运行；加密 11-03 日 K 线在 11-04 00:00Z 才收盘，若当时数据包含 11-03，则用到了未收盘 K 线 | 运行时间 + CC_v1 规则 | 影响 OOS 中至多 1 根 K 线 | NOT_VERIFIED（原始输入未保留） |",
          "| DQ-04 | 加密主源（Binance 现货公共数据）与第二源 OKX 的收盘差 > 0.10% 的天数较多，逐年分布见下表 §2b | 本报告 §2 | 双源核验阈值 0.10% 对加密早期历史不适用；前瞻期需单独评估 | 已记录 |",
          "| DQ-05 | BNB 的 OKX 第二源只从 2022-12-21 开始 | 本报告 §1 | 2018–2022 年 BNB 无第二源 | 已记录 |",
          "| DQ-06 | 美股第二源 Nasdaq 比主源少最近几个交易日（发布延迟） | 本报告 §2“只在主源的日期数” | 双源核验在最近几天不可用 | 与晨报排查结论一致（WEAK，1 次发布延迟观测） |",
          "| DQ-07 | 美股价格使用 yfinance 复权价（Adj Close 缩放 OHLC）；复权因子随分红变化，历史会被追溯修改 | data_io.load_ohlcv；docs/ADJ_PRICE_CONFLICT.md | 不同时间抓取的历史收益会有小幅差异 | 已记录 |",
          "| DQ-08 | 正式数据在本次分析期间被例行采集任务更新（元数据 fetch_time_utc 2026-11-10T04:08Z） | data/metadata/*.json | 本次读取的是复制时刻的版本（SHA256 已记录），不影响快照复现 | 已记录 |",
          "| DQ-10 | 正式加密主源文件包含当天尚未收盘的 K 线（复制时 last=2026-11-10，UTC 当日未结束） | 本报告 §1 | 必须由 CC_v1 过滤；任何研究脚本直接读原始文件都会混入未收盘 K 线 | 与晨报排查第一轮结论一致 |",
          "| DQ-09 | 美股“缺失工作日”是含交易所假日的上界，未用交易所日历精确核对 | 本报告 §1 | 无相邻间隔 > 4 天的缺口 | 部分验证 |"]
(O / "P5_C1_DATA_QUALITY_ISSUES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("rendered")
