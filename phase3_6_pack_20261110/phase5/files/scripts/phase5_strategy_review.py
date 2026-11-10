#!/usr/bin/env python3
"""Phase 5（工作流 C）离线策略复核 —— 只读、零成本、不改既有登记和历史结果。

输入（全部只读）：
  - reports/phase2/credibility_report.json（49 个变体的既有结果，本分支内）
  - data/snapshots/20261104/*.csv（本分支内已提交的固定快照）
  - 正式仓库 /workspace/quant-desk/data/raw/{us,us_nasdaq,crypto,crypto_okx}/*.csv
    —— 先复制到临时目录再读，绝不写回；正式 sqlite 不读。
输出：reports/phase5/data/*.json|csv（本分支内，新文件，不覆盖任何既有报告）

子步骤：
  C1 data_quality      覆盖、缺失、OHLC、复权、时区、双源差异、快照与当前数据差异
  C2 evidence_table    49 行证据总表（来自既有报告字段，不重算）
  C3 reproduce         固定快照上独立复现 49 个变体（与原报告逐项比对）
  C4 risk              单策略/组合风险（相关性、回撤、集中度、在场时间）—— 描述性
  C5 cost_sensitivity  成本倍数情景与盈亏平衡成本倍数
  C6 grades            按事先写明的规则分级（GRADE_RULES）
不运行任何新假设；不调整任何参数。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from backtest.battery import run_standard_battery  # noqa: E402
from backtest.costs import CostModel  # noqa: E402
from backtest.engine import oos_split, run_long_only_signal_backtest  # noqa: E402
from backtest.multiple_testing import deflated_sharpe, per_period_sharpe  # noqa: E402
from strategies import signals as S  # noqa: E402

FORMAL = Path("/workspace/quant-desk")
OUT = ROOT / "reports" / "phase5" / "data"
CRED = ROOT / "reports" / "phase2" / "credibility_report.json"
SNAP = ROOT / "data" / "snapshots" / "20261104"
FN = {"trend_sma": S.trend_sma, "mean_reversion_z": S.mean_reversion_z, "volume_anomaly": S.volume_anomaly, "vol_regime": S.vol_regime}
US = ["SPY", "QQQ", "MSFT", "NVDA"]
CR = ["BTC", "ETH", "BNB"]
COST_MULTS = [0.0, 0.5, 1.0, 2.0, 3.0, 5.0]
DSR_GATE = 0.95  # 不变

# 事先写明的分级规则（阈值全部沿用 scripts/phase2_credibility.py::verdict_from 的既有阈值，不新调）
GRADE_RULES = {
    "未通过": "既有 verdict=淘汰；或 OOS 总收益 ≤ 0；或 combined_cost 压力收益 ≤ 0",
    "证据不足": "非未通过，且（OOS 完整往返 < 8 或 top1 盈利占比 > 0.6）",
    "研究中": "非以上两类，且存在 delay_2bar 收益 ≤ 0 或 gap_adverse 收益 ≤ -0.05 的稳健性警示",
    "可继续观察": "非以上三类（唯一未过项是 DSR < 0.95）。仍然不是“通过”。",
    "通过": "DSR ≥ 0.95 且通过全部门槛且有可靠前瞻证据 —— 本次没有任何变体可能进入此类（无前瞻证据）",
}


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def jdump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=lambda x: None if (isinstance(x, float) and np.isnan(x)) else str(x)), encoding="utf-8")
    return p


def nn(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(x) or np.isinf(x) else x


def load_like_data_io(path: Path, market: str) -> pd.DataFrame:
    """逐行复刻 src/common/data_io.py::load_ohlcv（prefer_adj_close=True）。"""
    df = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="last")]
    if "Adj Close" in df.columns and market == "us":
        raw_close = df["Close"].replace(0, pd.NA)
        factor = df["Adj Close"] / raw_close
        for c in ("Open", "High", "Low", "Close"):
            if c in df.columns:
                df[c] = df[c] * factor
        df["Close"] = df["Adj Close"]
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    return df


def copy_formal(tmp: Path) -> dict:
    man = {}
    for sub, syms in [("us", US), ("us_nasdaq", US), ("crypto", CR), ("crypto_okx", CR)]:
        for s in syms:
            src = FORMAL / "data" / "raw" / sub / f"{s}_1d.csv"
            if not src.exists():
                man[f"{sub}/{s}"] = None
                continue
            dst = tmp / sub / f"{s}_1d.csv"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            man[f"{sub}/{s}"] = {"formal_path": str(src), "sha256": sha(dst), "bytes": dst.stat().st_size}
    return man


# ---------------------------------------------------------------- C1
def c1_data_quality(tmp: Path, man: dict) -> dict:
    out = {"generated_at_utc": utcnow(), "inputs": man, "snapshot_dir": str(SNAP.relative_to(ROOT)), "symbols": {}}
    for market, syms, prim, sec in [("us", US, "us", "us_nasdaq"), ("crypto", CR, "crypto", "crypto_okx")]:
        for s in syms:
            rec = {}
            snap_p = SNAP / f"{market}_{s}_1d.csv"
            cur_p = tmp / prim / f"{s}_1d.csv"
            sec_p = tmp / sec / f"{s}_1d.csv"
            frames = {}
            for label, p in [("snapshot_20261104", snap_p), ("formal_current_primary", cur_p), ("formal_current_second", sec_p)]:
                if not p.exists():
                    rec[label] = None
                    continue
                raw = pd.read_csv(p, parse_dates=["Date"])
                d = raw.set_index("Date").sort_index()
                frames[label] = d
                idx = d.index
                cal_gap = pd.Series(idx[1:] - idx[:-1]).dt.days if len(idx) > 1 else pd.Series(dtype=float)
                if market == "us":
                    bdays = pd.bdate_range(idx.min(), idx.max())
                    missing_bdays = len(set(bdays) - set(idx))  # 含交易所假日；仅作上界
                    gaps_gt4 = int((cal_gap > 4).sum())
                else:
                    days = pd.date_range(idx.min(), idx.max(), freq="D")
                    missing_bdays = len(set(days) - set(idx))
                    gaps_gt4 = int((cal_gap > 1).sum())
                ohlc_bad = int(((d["Low"] > d[["Open", "Close"]].min(axis=1) + 1e-9) | (d["High"] < d[["Open", "Close"]].max(axis=1) - 1e-9)).sum())
                r = {
                    "path": str(p if label == "snapshot_20261104" else man.get(f"{prim if 'primary' in label else sec}/{s}", {}).get("formal_path")),
                    "sha256": sha(p), "rows": int(len(d)), "first": str(idx.min().date()), "last": str(idx.max().date()),
                    "duplicate_dates": int(idx.duplicated().sum()), "nan_cells": int(d[["Open", "High", "Low", "Close", "Volume"]].isna().sum().sum()) if "Volume" in d else None,
                    "ohlc_violations": ohlc_bad, "zero_volume_rows": int((d.get("Volume", pd.Series(dtype=float)) == 0).sum()),
                    ("missing_weekdays_upper_bound" if market == "us" else "missing_calendar_days"): int(missing_bdays),
                    ("gaps_gt_4_calendar_days" if market == "us" else "gaps_gt_1_day"): gaps_gt4,
                    "has_adj_close": "Adj Close" in d.columns,
                    "timezone_note": "America/New_York 交易日（日期无时区）" if market == "us" else "UTC 自然日（K 线开盘时间）",
                }
                if "Adj Close" in d.columns:
                    fac = (d["Adj Close"] / d["Close"]).dropna()
                    jumps = fac.pct_change().abs()
                    r["adj_factor_first"] = nn(fac.iloc[0]); r["adj_factor_last"] = nn(fac.iloc[-1])
                    r["adj_factor_jumps_gt_1pct"] = int((jumps > 0.01).sum())
                rec[label] = r
            # 双源差异（重叠日期，收盘价、开盘价相对差）
            if "formal_current_primary" in frames and "formal_current_second" in frames:
                a, b = frames["formal_current_primary"], frames["formal_current_second"]
                j = a[["Open", "Close"]].join(b[["Open", "Close"]], how="inner", rsuffix="_2")
                for col in ("Open", "Close"):
                    rel = ((j[col] - j[col + "_2"]).abs() / j[col + "_2"]).dropna()
                    rec[f"dual_source_{col.lower()}_rel_diff"] = {
                        "overlap_rows": int(len(rel)), "max": nn(rel.max()), "p99": nn(rel.quantile(0.99)) if len(rel) else None,
                        "n_gt_0.10pct": int((rel > 0.001).sum()),
                        "n_gt_0.10pct_by_year": {str(y): int(n) for y, n in rel[rel > 0.001].groupby(rel[rel > 0.001].index.year).size().items()},
                        "first_overlap": str(j.index.min().date()) if len(j) else None,
                        "last_overlap": str(j.index.max().date()) if len(j) else None}
                rec["dates_only_in_primary"] = int(len(set(a.index) - set(b.index)))
                rec["dates_only_in_second"] = int(len(set(b.index) - set(a.index)))
            # 快照与当前数据差异（历史是否被修订）
            if "snapshot_20261104" in frames and "formal_current_primary" in frames:
                a, b = frames["snapshot_20261104"], frames["formal_current_primary"]
                cols = ["Close"] + (["Adj Close"] if "Adj Close" in a.columns and "Adj Close" in b.columns else [])
                j = a[cols].join(b[cols], rsuffix="_cur", how="inner")
                for col in cols:
                    rel = ((j[col] - j[col + "_cur"]).abs() / j[col + "_cur"]).dropna()
                    rec[f"revision_{col.replace(' ', '_').lower()}"] = {"overlap_rows": int(len(rel)), "max_rel_diff": nn(rel.max()), "n_gt_1e-6": int((rel > 1e-6).sum())}
            out["symbols"][f"{market}:{s}"] = rec
    return out


# ---------------------------------------------------------------- C2
def c2_evidence(cred: dict) -> list[dict]:
    pbo = cred["summary"]["pbo"]
    rows = []
    for r in cred["results"]:
        st = r.get("stress") or {}
        cc = r.get("concentration") or {}
        cr = r.get("crashes") or {}
        rows.append({
            "market": r["market"], "variant": r["id"], "symbol": r["symbol"], "params": r["params"], "verdict_phase2": r["verdict"],
            "oos_sharpe": nn(r["oos_sharpe"]), "oos_total_return": nn(r["oos_total_return"]), "bh_oos": nn(r["bh_oos"]),
            "excess_vs_bh": nn(r["oos_total_return"] - r["bh_oos"]) if r.get("bh_oos") is not None else None,
            "lags_buy_hold": bool(r["oos_total_return"] < r["bh_oos"]),
            "oos_max_dd": nn(r["oos_max_dd"]), "oos_trades": r["oos_trades"], "round_trips": cc.get("round_trips"),
            "wf_stability": nn(r["wf_stability"]), "dsr": nn(r["dsr"]["dsr"]), "dsr_n_trials": r["dsr"]["n_trials"], "dsr_n_obs": r["dsr"]["n_obs"],
            "dsr_ge_0.95": bool(r["dsr"]["dsr"] >= DSR_GATE), "pbo_market": nn(pbo[r["market"]]["pbo"]),
            "combined_cost_ret": nn(st.get("combined_cost", {}).get("total_return")), "slip_2x_ret": nn(st.get("slip_2x", {}).get("total_return")),
            "delay_2bar_ret": nn(st.get("delay_2bar", {}).get("total_return")), "gap_adverse_ret": nn(st.get("gap_adverse", {}).get("total_return")),
            "top1_pnl_share": nn(cc.get("share_pnl_top1")), "longest_losing_streak": cc.get("longest_losing_streak"),
            "covid_2020_ret": nn(cr.get("covid_2020", {}).get("total_return")), "covid_2020_bh": nn(cr.get("covid_2020", {}).get("buy_hold_return")),
            "bear_2022_ret": nn(cr.get("bear_2022", {}).get("total_return")), "bear_2022_bh": nn(cr.get("bear_2022", {}).get("buy_hold_return")),
            "reasons_phase2": r.get("reasons"),
        })
    return rows


def grade(row: dict) -> tuple[str, list[str]]:
    why = []
    if row["verdict_phase2"] == "淘汰":
        why.append("phase2_verdict=淘汰")
    if row["oos_total_return"] is not None and row["oos_total_return"] <= 0:
        why.append("oos_total_return<=0")
    if row["combined_cost_ret"] is not None and row["combined_cost_ret"] <= 0:
        why.append("combined_cost_ret<=0")
    if why:
        return "未通过", why
    if (row["round_trips"] or 0) < 8:
        why.append(f"round_trips={row['round_trips']}<8")
    if row["top1_pnl_share"] is not None and row["top1_pnl_share"] > 0.6:
        why.append(f"top1_pnl_share={row['top1_pnl_share']:.2f}>0.6")
    if why:
        return "证据不足", why
    if row["delay_2bar_ret"] is not None and row["delay_2bar_ret"] <= 0:
        why.append("delay_2bar_ret<=0")
    if row["gap_adverse_ret"] is not None and row["gap_adverse_ret"] <= -0.05:
        why.append("gap_adverse_ret<=-0.05")
    if why:
        return "研究中", why
    return "可继续观察", [f"dsr={row['dsr']:.3f}<0.95"]


# ---------------------------------------------------------------- C3/C4/C5
def run_variants(cred: dict, reg: dict, cfg: dict, tmp: Path) -> dict:
    data = {}
    for m, syms in (("us", US), ("crypto", CR)):
        for s in syms:
            data[(m, s)] = load_like_data_io(SNAP / f"{m}_{s}_1d.csv", m)
    # 截断日期校准：选择让 OOS 长度与原报告 n_obs 一致的最后日期（客观依据，不看收益）
    target = {r["market"]: r["dsr"]["n_obs"] for r in cred["results"]}
    calib = {}
    for m, syms in (("us", US), ("crypto", CR)):
        df0 = data[(m, syms[0])]
        cands = []
        for k in range(0, 15):
            end = df0.index[-1 - k]
            d = df0.loc[:end]
            _, oos = oos_split(d, 0.3)
            if len(oos) == target[m]:
                cands.append(str(end.date()))
        calib[m] = {"target_oos_n_obs": target[m], "matching_end_dates": cands, "chosen_end": cands[0] if cands else None}
    results, oos_rets, positions = [], {}, {}
    ppy = {m: float(reg[m]["periods_per_year"]) for m in ("us", "crypto")}
    byid = {(r["market"], r["id"], r["symbol"]): r for r in cred["results"]}
    for m in ("us", "crypto"):
        for fam, variants in reg[m]["families"].items():
            for v in variants:
                for s in reg[m]["symbols"]:
                    end = calib[m]["chosen_end"]
                    df = data[(m, s)].loc[:end] if end else data[(m, s)]
                    base_cost = CostModel(**cfg["markets"][m]["costs"])
                    fn, params = FN[v["fn"]], dict(v["params"])
                    sigf = lambda o, _f=fn, _p=params: _f(o, **_p)  # noqa: E731
                    bat = run_standard_battery(df, sigf, cost=base_cost, periods_per_year=ppy[m], mc_runs=200)
                    sig = sigf(df).reindex(df.index).fillna(0.0)
                    _, oos = oos_split(df, 0.3)
                    osig = sig.reindex(oos.index).fillna(0.0)
                    base = run_long_only_signal_backtest(oos, osig, cost=base_cost, one_bar_delay=True, periods_per_year=ppy[m])
                    key = f"{m}:{v['id']}:{s}"
                    oos_rets[key] = base.returns.fillna(0.0)
                    positions[key] = osig.shift(1).fillna(0.0)  # 一根延迟后的实际在场
                    cs = {}
                    for k in COST_MULTS:
                        c = CostModel(fee_bps=base_cost.fee_bps * k, spread_bps=base_cost.spread_bps * k, slippage_bps=base_cost.slippage_bps * k)
                        rr = run_long_only_signal_backtest(oos, osig, cost=c, one_bar_delay=True, periods_per_year=ppy[m])
                        cs[str(k)] = {"total_return": nn(rr.metrics["total_return"]), "sharpe": nn(rr.metrics["sharpe"])}
                    # 盈亏平衡成本倍数（二分，上限 20 倍）
                    def tr(k):
                        c = CostModel(fee_bps=base_cost.fee_bps * k, spread_bps=base_cost.spread_bps * k, slippage_bps=base_cost.slippage_bps * k)
                        return run_long_only_signal_backtest(oos, osig, cost=c, one_bar_delay=True, periods_per_year=ppy[m]).metrics["total_return"]
                    r0 = tr(0.0)
                    if r0 <= 0:
                        be = 0.0
                    elif tr(20.0) > 0:
                        be = None  # >20x
                    else:
                        lo, hi = 0.0, 20.0
                        for _ in range(30):
                            mid = (lo + hi) / 2
                            lo, hi = (mid, hi) if tr(mid) > 0 else (lo, mid)
                        be = round((lo + hi) / 2, 3)
                    orig = byid[(m, v["id"], s)]
                    results.append({
                        "key": key, "market": m, "variant": v["id"], "symbol": s, "data_end": end, "n_rows": int(len(df)), "oos_n": int(len(oos)),
                        "repro_oos_sharpe": nn(bat["oos_metrics"]["sharpe"]), "orig_oos_sharpe": nn(orig["oos_sharpe"]),
                        "repro_oos_total_return": nn(bat["oos_metrics"]["total_return"]), "orig_oos_total_return": nn(orig["oos_total_return"]),
                        "repro_oos_trades": int(bat["oos_metrics"]["trade_count"]), "orig_oos_trades": int(orig["oos_trades"]),
                        "repro_bh_oos": nn(bat["buy_hold_oos"]), "orig_bh_oos": nn(orig["bh_oos"]),
                        "repro_wf_stability": nn(bat["walk_forward"]["stability"]), "orig_wf_stability": nn(orig["wf_stability"]),
                        "cost_sensitivity": cs, "breakeven_cost_multiple": be, "breakeven_note": ">20x" if be is None else None,
                        "time_in_market": nn(positions[key].mean()),
                    })
    # DSR 复算（同 phase2：按市场的 per-period SR 池）
    pool = {"us": [], "crypto": []}
    for r in results:
        pool[r["market"]].append(per_period_sharpe(oos_rets[r["key"]].values))
    for r in results:
        d = deflated_sharpe(oos_rets[r["key"]].values, pool[r["market"]], n_trials=len(pool[r["market"]]))
        r["repro_dsr"] = nn(d["dsr"]); r["orig_dsr"] = nn(byid[(r["market"], r["variant"], r["symbol"])]["dsr"]["dsr"])
        for f in ("oos_sharpe", "oos_total_return", "bh_oos", "dsr"):
            a, b = r[f"repro_{f}"], r[f"orig_{f}"]
            r[f"absdiff_{f}"] = None if a is None or b is None else abs(a - b)
        r["trades_match"] = r["repro_oos_trades"] == r["orig_oos_trades"]
    return {"calibration": calib, "results": results, "oos_returns": oos_rets, "positions": positions, "data": data}


def c4_risk(run: dict, cred: dict, grades: dict) -> dict:
    out = {"note": "描述性风险分析；组合为“全部已登记变体等权”的朴素组合，不是选出来的组合，不作为任何“通过”依据。", "markets": {}}
    for m, syms in (("us", US), ("crypto", CR)):
        keys = [k for k in run["oos_returns"] if k.startswith(m + ":")]
        R = pd.DataFrame({k: run["oos_returns"][k] for k in keys}).fillna(0.0)
        P = pd.DataFrame({k: run["positions"][k] for k in keys}).reindex(R.index).fillna(0.0)
        corr = R.corr()
        iu = np.triu_indices(len(keys), 1)
        cvals = corr.values[iu]
        n_nan_pairs = int(np.isnan(cvals).sum())
        const_series = [k for k in keys if R[k].std() == 0]
        cvals = cvals[~np.isnan(cvals)]
        ppy = 252.0 if m == "us" else 365.0
        def stats(ret):
            eq = (1 + ret).cumprod()
            dd = eq / eq.cummax() - 1
            return {"total_return": nn(eq.iloc[-1] - 1), "ann_vol": nn(ret.std() * np.sqrt(ppy)), "sharpe": nn(ret.mean() / ret.std() * np.sqrt(ppy)) if ret.std() > 0 else None,
                    "max_dd": nn(dd.min()), "worst_day": nn(ret.min()), "worst_day_date": str(ret.idxmin().date())}
        ew_all = R.mean(axis=1)
        # 同期买入持有（标的等权），用同一快照与同一 OOS 区间
        bh = {}
        for s in syms:
            d = run["data"][(m, s)].reindex(R.index)
            bh[s] = d["Close"].pct_change().fillna(0.0)
        BH = pd.DataFrame(bh).mean(axis=1)
        # 不按事后分级挑子组合（避免反向挑选）；只报告“全部已登记变体等权”。
        per_symbol_exposure = {s: nn(P[[k for k in keys if k.endswith(":" + s)]].mean().mean()) for s in syms}
        out["markets"][m] = {
            "n_variants": len(keys), "oos_start": str(R.index.min().date()), "oos_end": str(R.index.max().date()), "oos_n": int(len(R)),
            "pairwise_corr": {"n_pairs_valid": int(len(cvals)), "n_pairs_nan_constant_series": n_nan_pairs, "constant_return_series": const_series, "mean": nn(cvals.mean()), "median": nn(np.median(cvals)), "max": nn(cvals.max()), "min": nn(cvals.min()), "share_gt_0.7": nn((cvals > 0.7).mean())},
            "equal_weight_all_variants": stats(ew_all), "equal_weight_buy_hold_symbols": stats(BH),
            "avg_time_in_market_per_symbol": per_symbol_exposure,
            "simultaneous_long_share_max": nn((P > 0).mean(axis=1).max()), "simultaneous_long_share_mean": nn((P > 0).mean(axis=1).mean()),
            "single_variant": {k: {**stats(R[k]), "time_in_market": nn(P[k].mean())} for k in keys},
        }
        corr.to_csv(OUT / f"C4_corr_{m}.csv")
    # 跨市场：两个朴素组合的日收益相关（按日期对齐，美股非交易日剔除）
    us_ew = pd.DataFrame({k: v for k, v in run["oos_returns"].items() if k.startswith("us:")}).mean(axis=1)
    cr_ew = pd.DataFrame({k: v for k, v in run["oos_returns"].items() if k.startswith("crypto:")}).mean(axis=1)
    j = pd.concat([us_ew.rename("us"), cr_ew.rename("crypto")], axis=1, join="inner").dropna()
    out["cross_market_ew_corr"] = {"overlap_days": int(len(j)), "corr": nn(j.corr().iloc[0, 1]) if len(j) > 2 else None}
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cred = json.loads(CRED.read_text())
    reg = yaml.safe_load((ROOT / "config" / "strategy_registry.yaml").read_text())
    cfg = yaml.safe_load((ROOT / "config" / "watchlist.yaml").read_text())
    with tempfile.TemporaryDirectory(prefix="phase5_ro_") as td:
        tmp = Path(td)
        man = copy_formal(tmp)
        c1 = c1_data_quality(tmp, man)
        jdump("C1_data_quality.json", c1)
        ev = c2_evidence(cred)
        grades = {}
        for row in ev:
            g, why = grade(row)
            row["grade"], row["grade_reasons"] = g, why
            grades[f"{row['market']}:{row['variant']}:{row['symbol']}"] = g
        jdump("C2_evidence_table.json", {"source": str(CRED.relative_to(ROOT)), "source_sha256": sha(CRED), "dsr_gate": DSR_GATE,
                                          "grade_rules": GRADE_RULES, "rows": ev})
        pd.DataFrame(ev).drop(columns=["params", "reasons_phase2", "grade_reasons"]).to_csv(OUT / "C2_evidence_table.csv", index=False)
        run = run_variants(cred, reg, cfg, tmp)
        rep = run["results"]
        summ = {}
        for f in ("oos_sharpe", "oos_total_return", "bh_oos", "dsr"):
            vals = [r[f"absdiff_{f}"] for r in rep if r[f"absdiff_{f}"] is not None]
            summ[f] = {"max_absdiff": nn(max(vals)), "median_absdiff": nn(float(np.median(vals))), "n_le_0.01": int(sum(v <= 0.01 for v in vals)), "n": len(vals)}
        summ["trades_match"] = int(sum(r["trades_match"] for r in rep))
        summ["repro_dsr_ge_0.95"] = int(sum((r["repro_dsr"] or 0) >= DSR_GATE for r in rep))
        jdump("C3_reproduction.json", {"snapshot": str(SNAP.relative_to(ROOT)), "snapshot_sha256": {p.name: sha(p) for p in sorted(SNAP.glob('*.csv'))},
                                        "calibration": run["calibration"], "summary": summ,
                                        "note": "原 phase2 运行时的原始 CSV 未保留（按 combined data_hash 在 /workspace 下逐个文件比对未找到），因此只能在 20261104 快照上近似复现；不一致项逐条列出。",
                                        "rows": [{k: v for k, v in r.items() if k not in ("cost_sensitivity",)} for r in rep]})
        jdump("C5_cost_sensitivity.json", {"cost_multiples": COST_MULTS, "base_costs": {m: cfg["markets"][m]["costs"] for m in ("us", "crypto")},
                                            "note": "倍数同时作用于 fee/spread/slippage；在 20261104 快照的 OOS 区间上计算；盈亏平衡倍数为总收益降到 0 时的倍数（上限 20 倍）。",
                                            "rows": [{"key": r["key"], "cost_sensitivity": r["cost_sensitivity"], "breakeven_cost_multiple": r["breakeven_cost_multiple"],
                                                      "breakeven_note": r["breakeven_note"], "time_in_market": r["time_in_market"], "oos_trades": r["repro_oos_trades"]} for r in rep]})
        c4 = c4_risk(run, cred, grades)
        jdump("C4_risk.json", c4)
        jdump("RUN_MANIFEST.json", {"generated_at_utc": utcnow(), "script": "scripts/phase5_strategy_review.py", "script_sha256": sha(Path(__file__)),
                                     "formal_inputs_copied_readonly": man, "temp_dir_deleted": True, "network_used": False, "cost_usd": 0})
    print(json.dumps({"c3_summary": summ, "calibration": run["calibration"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
