"""morning-20261110 第二轮审阅修正（P1）：WAITING_DATA 下游传播。

S: Scout _volume_anomaly 只在 CC_v1 verdict==OK 时产生正常 volume_anomaly；
   WAITING_DATA 保留数据质量发现（原因、完整截止日、预期最新日），DATA_ERROR fail closed。
N: 夜间审计 WAITING_DATA 语义：指标仅作历史参考、显著标记过期、不得通过/升级/淘汰入墓、
   DATA_ERROR 停止并记录 error。DSR 0.95 不变。
B: 晨报正式生成路径（jobs/morning_brief.main 与 scripts/save_brief.py）真实集成：
   收盘价只来自 CC_v1 OK；盘中值标注“盘中”+抓取时间；Nasdaq 日期取自本次运行原始响应；
   outcome/fills/HOLD 与运行记录一致；一致性失败时晨报顶部显著报错。
全部使用合成数据与 tmp 目录；不读写正式 desk.sqlite / 账本 / HOLD。
"""
from __future__ import annotations

import hashlib
import importlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

UTC = timezone.utc
RUN_ID = "scheduled-20261109T224241Z-c72ed7"


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _xnys(start: str, end: str) -> list[str]:
    import exchange_calendars as xc
    return [str(d.date()) for d in xc.get_calendar("XNYS").sessions_in_range(start, end)]


def _frame(days, base=100.0, vol=1e6, seed=0, last_vol=None, sym=None):
    rng = np.random.default_rng(seed)
    px = base * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(days))))
    rows = []
    for i, d in enumerate(days):
        c = float(round(px[i], 2))
        r = {"Date": d, "Open": c, "High": round(c * 1.01, 2), "Low": round(c * 0.99, 2), "Close": c, "Volume": vol}
        if sym:
            r["Symbol"] = sym
        rows.append(r)
    f = pd.DataFrame(rows)
    if last_vol is not None:
        f.loc[f.index[-1], "Volume"] = last_vol
    f["Date"] = pd.to_datetime(f["Date"])
    return f.set_index("Date").sort_index()


def _crypto_days(start: str, end: str) -> list[str]:
    return [str(d.date()) for d in pd.date_range(start, end, freq="D")]


def _meta(fetch_started: str | None, *, legacy: str | None = None) -> dict:
    m = {"source": "synthetic", "fetch_time_utc": legacy or fetch_started}
    if fetch_started:
        m["extra"] = {"bars_fetch_started_utc": fetch_started}
    return m


# =====================================================================================
# S. Scout
# =====================================================================================

def _scout_csv(tmp_path, days, last_vol, sym="BTC"):
    p = tmp_path / f"{sym}_1d.csv"
    _frame(days, base=75000, vol=10000.0, last_vol=last_vol, sym=sym).to_csv(p, index_label="Date")
    return p


def test_s01_waiting_data_with_nonempty_accepted_frame_never_yields_volume_anomaly(tmp_path):
    from jobs import scout as SC
    from common.candle_closure import fetch_basis_from_meta, filter_closed_bars
    days = _crypto_days("2026-10-01", "2026-11-06")
    p = _scout_csv(tmp_path, days, last_vol=90000.0)  # 11-06 已收盘（抓取于 11-07），量 9x —— 若被使用会触发异动
    meta = _meta("2026-11-07T00:05:00+00:00")
    now = _utc("2026-11-09T19:00:49Z")  # 11-07/11-08 本应收盘但未抓取 → stale_vs_now → WAITING_DATA
    raw = pd.read_csv(p, parse_dates=["Date"]).set_index("Date").drop(columns=["Symbol"])
    ft, basis = fetch_basis_from_meta(meta)
    r = filter_closed_bars(raw, "crypto", fetch_started_utc=ft, now_utc=now, basis=basis)
    assert r["verdict"] == "WAITING_DATA" and r["accepted_frame"] is not None and len(r["accepted_frame"]) == len(days)
    a = SC._volume_anomaly("crypto", "BTC", p, meta, now_utc=now)
    assert a is not None and a["category"] == "data_quality", a
    body = json.loads(a["body"])
    assert body["verdict"] == "WAITING_DATA"
    assert body["data_complete_through"] == "2026-11-06"
    assert body["expected_last_closed_at_now"] == "2026-11-08"
    assert any("stale_vs_now" in x for x in body["issues"])
    assert "WAITING_DATA" in a["title"]


def test_s02_ok_computes_normal_volume_anomaly(tmp_path):
    from jobs import scout as SC
    days = _crypto_days("2026-10-01", "2026-11-08")
    p = _scout_csv(tmp_path, days, last_vol=90000.0)
    a = SC._volume_anomaly("crypto", "BTC", p, _meta("2026-11-09T00:05:00+00:00"), now_utc=_utc("2026-11-09T08:00:00Z"))
    assert a and a["category"] == "volume_anomaly" and "2026-11-08" in a["title"]


def test_s03_data_error_fails_closed(tmp_path):
    from jobs import scout as SC
    days = _crypto_days("2026-10-01", "2026-11-08")
    f = _frame(days, base=75000, vol=10000.0, last_vol=90000.0, sym="BTC")
    f = pd.concat([f, f.iloc[[-3]]]).sort_index()  # 重复日期 → DATA_ERROR
    p = tmp_path / "BTC_1d.csv"; f.to_csv(p, index_label="Date")
    a = SC._volume_anomaly("crypto", "BTC", p, _meta("2026-11-09T00:05:00+00:00"), now_utc=_utc("2026-11-09T08:00:00Z"))
    assert a["category"] == "data_quality" and json.loads(a["body"])["verdict"] == "DATA_ERROR"


def test_s04_stale_vs_now_no_normal_market_finding_us(tmp_path):
    from jobs import scout as SC
    days = _xnys("2026-09-01", "2026-11-06")
    p = tmp_path / "MSFT_1d.csv"
    _frame(days, vol=1e6, last_vol=9e6).to_csv(p, index_label="Date")
    a = SC._volume_anomaly("us", "MSFT", p, _meta("2026-11-06T22:00:00+00:00"), now_utc=_utc("2026-11-10T00:30:00Z"))
    assert a["category"] == "data_quality" and json.loads(a["body"])["verdict"] == "WAITING_DATA"


def test_s05_missing_metadata_not_released(tmp_path):
    from jobs import scout as SC
    days = _crypto_days("2026-10-01", "2026-11-08")
    p = _scout_csv(tmp_path, days, last_vol=90000.0)
    for meta in (None, {}, {"fetch_time_utc": "2026-11-09 00:05:00"}):  # 缺失 / 空 / 无时区
        a = SC._volume_anomaly("crypto", "BTC", p, meta, now_utc=_utc("2026-11-09T08:00:00Z"))
        assert a["category"] == "data_quality" and json.loads(a["body"])["verdict"] == "DATA_ERROR"


def test_s06_scout_main_waiting_data_keeps_quality_finding_raw_and_ledgers_unchanged(tmp_path, monkeypatch):
    from jobs import scout as SC
    from common import db as DB
    from common.paths import PATHS
    for k in ("data_raw_us", "data_raw_crypto", "data_metadata", "findings"):
        d = tmp_path / k; d.mkdir(); monkeypatch.setitem(PATHS, k, d)
    ledger = tmp_path / "ledger_chain.jsonl"; ledger.write_text('{"seq":0}\n')
    # BTC: closed through 11-06 but stale at now; ETH: OK and anomalous
    _frame(_crypto_days("2026-10-01", "2026-11-06"), base=75000, vol=1e4, last_vol=9e4, sym="BTC").to_csv(PATHS["data_raw_crypto"] / "BTC_1d.csv", index_label="Date")
    _frame(_crypto_days("2026-10-01", "2026-11-08"), base=2000, vol=1e4, last_vol=9e4, sym="ETH").to_csv(PATHS["data_raw_crypto"] / "ETH_1d.csv", index_label="Date")
    (PATHS["data_metadata"] / "crypto_BTC_1d.json").write_text(json.dumps(_meta("2026-11-07T00:05:00+00:00")))
    (PATHS["data_metadata"] / "crypto_ETH_1d.json").write_text(json.dumps(_meta("2026-11-09T00:05:00+00:00")))
    before = {p.name: _sha(p) for p in list(PATHS["data_raw_crypto"].iterdir()) + [ledger]}
    dbp = tmp_path / "desk.sqlite"; DB.init_db(dbp)
    monkeypatch.setattr(SC, "get_conn", lambda: DB.get_conn(dbp))
    monkeypatch.setattr(SC, "init_db", lambda: None)
    monkeypatch.setattr(SC, "ensure_layout", lambda: None)
    monkeypatch.setattr(SC, "read_rules_text", lambda: "")
    monkeypatch.setattr(SC, "collect_us", lambda: {})
    monkeypatch.setattr(SC, "collect_crypto", lambda: {"BTC": {"ok": True}, "ETH": {"ok": True}})
    monkeypatch.setattr(SC, "_now_utc", lambda: _utc("2026-11-09T08:00:00Z"))
    SC.main()
    c = sqlite3.connect(dbp)
    rows = c.execute("SELECT symbol, category, title, body, actionable FROM findings").fetchall()
    btc = [r for r in rows if r[0] == "BTC"]
    assert not any(r[1] == "volume_anomaly" for r in btc)
    q = [r for r in btc if r[1] == "data_quality"]
    assert q and json.loads(q[0][3])["verdict"] == "WAITING_DATA" and q[0][4] == 0
    assert any(r[0] == "ETH" and r[1] == "volume_anomaly" for r in rows)  # 正向对照
    after = {p.name: _sha(p) for p in list(PATHS["data_raw_crypto"].iterdir()) + [ledger]}
    assert before == after


# =====================================================================================
# N. 夜间审计
# =====================================================================================

def _nqa():
    return importlib.import_module("nightly_quant_audit")


def test_n01_effective_verdict_waiting_blocks_pass_and_retire():
    NQA = _nqa()
    for raw in ("通过", "淘汰", "待验证"):
        v, note = NQA.effective_verdict(raw, "WAITING_DATA")
        assert v == "待验证" and "历史参考" in note and raw in note
    assert NQA.effective_verdict("通过", "OK") == ("通过", "")
    assert NQA.effective_verdict("淘汰", "OK") == ("淘汰", "")
    with pytest.raises(RuntimeError):
        NQA.effective_verdict("通过", "DATA_ERROR")
    with pytest.raises(RuntimeError):
        NQA.effective_verdict("通过", None)


def test_n02_market_status_worst_wins_and_banner():
    NQA = _nqa()
    dm = {"us:SPY": {"closure": {"verdict": "OK", "data_complete_through": "2026-11-09", "expected_last_closed": "2026-11-09", "issues": []}},
          "us:MSFT": {"closure": {"verdict": "WAITING_DATA", "data_complete_through": "2026-11-06", "expected_last_closed": "2026-11-06",
                                  "expected_last_closed_at_now": "2026-11-09", "issues": ["stale_vs_now: x"]}},
          "crypto:BTC": {"closure": {"verdict": "OK", "data_complete_through": "2026-11-08", "expected_last_closed": "2026-11-08", "issues": []}}}
    st = NQA.market_data_status(dm)
    assert st == {"us": "WAITING_DATA", "crypto": "OK"}
    b = "\n".join(NQA.data_status_banner(dm))
    assert "数据不完整或已过期" in b and "us:MSFT" in b and "历史参考" in b and "不是最新完整样本外结果" in b
    assert NQA.data_status_banner({k: v for k, v in dm.items() if k != "us:MSFT"}) == []


def _nightly_env(tmp_path, monkeypatch, *, now: str, crypto_fetch: str, us_fetch: str, cr_last: str = "2026-11-08"):
    NQA = _nqa()
    from common import db as DB
    root = tmp_path / "desk"
    for d in ("config", "data/raw/us", "data/raw/crypto", "data/metadata", "reports/quant_nightly",
              "strategies/us", "strategies/crypto", "strategies/graveyard"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "config" / "strategy_registry.yaml").write_text((ROOT / "config" / "strategy_registry.yaml").read_text())
    us_days = _xnys("2022-06-01", "2026-11-09")
    cr_days = _crypto_days("2023-01-01", cr_last)
    for i, s in enumerate(("SPY", "QQQ", "MSFT", "NVDA")):
        _frame(us_days, base=100 + 10 * i, seed=i + 1).to_csv(root / "data/raw/us" / f"{s}_1d.csv", index_label="Date")
        (root / "data/metadata" / f"us_{s}_1d.json").write_text(json.dumps(_meta(us_fetch)))
    for i, s in enumerate(("BTC", "ETH", "BNB")):
        _frame(cr_days, base=1000 + 100 * i, seed=10 + i).to_csv(root / "data/raw/crypto" / f"{s}_1d.csv", index_label="Date")
        (root / "data/metadata" / f"crypto_{s}_1d.json").write_text(json.dumps(_meta(crypto_fetch)))
    dbp = tmp_path / "desk.sqlite"; DB.init_db(dbp)
    monkeypatch.setattr(NQA, "ROOT", root)
    monkeypatch.setattr(NQA, "get_conn", lambda: DB.get_conn(dbp))
    monkeypatch.setattr(NQA, "init_db", lambda: None)
    monkeypatch.setattr(NQA, "read_rules_text", lambda: "")
    monkeypatch.setattr(NQA, "git_commit", lambda: "synthetic")
    monkeypatch.setattr(NQA, "code_hash", lambda: "c" * 64)
    monkeypatch.setattr(NQA, "ensure_registry", lambda: None)
    reg = []
    monkeypatch.setattr(NQA, "register_experiment", lambda **k: reg.append(k))
    monkeypatch.setattr(NQA, "MC_RUNS", 30)
    monkeypatch.setattr(NQA, "load_ohlcv", lambda m, s, prefer_adj_close=True:
                        pd.read_csv(root / "data/raw" / m / f"{s}_1d.csv", parse_dates=["Date"]).set_index("Date").sort_index())
    monkeypatch.setattr(NQA, "_now_utc", lambda: _utc(now))
    return NQA, root, dbp, reg


def test_n03_nightly_main_waiting_data_is_historical_reference_only(tmp_path, monkeypatch):
    # 所有 K 线在抓取时已收盘，但到运行时已过期（11-06 抓取后中断 3 天的真实形态）
    NQA, root, dbp, reg = _nightly_env(tmp_path, monkeypatch, now="2026-11-12T19:00:49Z",
                                       crypto_fetch="2026-11-09T00:05:00+00:00", us_fetch="2026-11-09T22:42:42+00:00")
    NQA.main()
    c = sqlite3.connect(dbp)
    verdicts = [r[0] for r in c.execute("SELECT verdict FROM audits")]
    assert verdicts and set(verdicts) == {"待验证"}
    assert c.execute("SELECT COUNT(*) FROM graveyard").fetchone()[0] == 0
    st, msg = c.execute("SELECT status, message FROM job_runs WHERE job_name='quant_auditor'").fetchone()
    assert st == "ok" and "WAITING_DATA" in msg
    for p in (root / "strategies/us/strategy_db.jsonl", root / "strategies/crypto/strategy_db.jsonl"):
        for line in p.read_text().splitlines():
            rec = json.loads(line)
            assert rec["advance_to_builder"] is False and rec["data_status"] == "WAITING_DATA"
            assert rec["historical_reference_only"] is True and "raw_verdict" in rec
    assert not (root / "strategies/graveyard/graveyard.jsonl").exists() or (root / "strategies/graveyard/graveyard.jsonl").read_text() == ""
    tag = "20261113"
    summ = json.loads((root / "reports/quant_nightly" / f"{tag}.json").read_text())
    assert summ["advance_to_builder"] == [] and summ["data_status"] == {"us": "WAITING_DATA", "crypto": "WAITING_DATA"}
    md = (root / "reports/quant_nightly" / f"{tag}.md").read_text()
    head = "\n".join(md.splitlines()[:12])
    assert "数据不完整或已过期" in head and "不是最新完整样本外结果" in head
    assert "历史参考" in md and "通过 " not in md.split("## 消融")[0].replace("不得产生通过", "")
    assert all(k["verdict"] == "待验证" for k in reg)
    # 不产生模拟信号/订单/成交
    assert c.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0] == 0


def test_n04_nightly_main_ok_positive_control_keeps_raw_verdicts(tmp_path, monkeypatch):
    NQA, root, dbp, reg = _nightly_env(tmp_path, monkeypatch, now="2026-11-10T08:00:00Z", cr_last="2026-11-09",
                                       crypto_fetch="2026-11-10T00:05:00+00:00", us_fetch="2026-11-09T22:42:42+00:00")
    NQA.main()
    c = sqlite3.connect(dbp)
    summ = json.loads((root / "reports/quant_nightly/20261110.json").read_text())
    assert summ["data_status"] == {"us": "OK", "crypto": "OK"}
    raw = [r["raw_verdict"] for r in summ["results"]]
    eff = [r["verdict"] for r in summ["results"]]
    assert raw == eff  # OK 时结论不被改写
    md = (root / "reports/quant_nightly/20261110.md").read_text()
    assert "数据不完整或已过期" not in md
    assert c.execute("SELECT COUNT(*) FROM graveyard").fetchone()[0] == sum(1 for v in raw if v == "淘汰")


def test_n05_nightly_main_data_error_stops_and_records_error(tmp_path, monkeypatch):
    NQA, root, dbp, reg = _nightly_env(tmp_path, monkeypatch, now="2026-11-10T08:00:00Z", cr_last="2026-11-09",
                                       crypto_fetch="2026-11-10T00:05:00+00:00", us_fetch="2026-11-09T22:42:42+00:00")
    (root / "data/metadata/crypto_ETH_1d.json").write_text(json.dumps({"source": "x"}))  # 无抓取时间 → DATA_ERROR
    with pytest.raises(RuntimeError):
        NQA.main()
    c = sqlite3.connect(dbp)
    st, msg = c.execute("SELECT status, message FROM job_runs WHERE job_name='quant_auditor'").fetchone()
    assert st == "error" and "DATA_ERROR" in msg
    assert c.execute("SELECT COUNT(*) FROM audits").fetchone()[0] == 0
    assert not (root / "reports/quant_nightly/20261110.md").exists()


def test_n06_dsr_gate_unchanged():
    src = (ROOT / "scripts" / "nightly_quant_audit.py").read_text()
    assert '"min_dsr": 0.95,' in src and 'dsr["dsr"] >= GATES["min_dsr"]' in src
    assert _nqa().GATES["min_dsr"] == 0.95


# =====================================================================================
# B. 晨报正式生成路径
# =====================================================================================

NOW_BRIEF = "2026-11-09T23:13:19Z"   # 北京 11-10 07:13
US_SYMS = ["SPY", "QQQ", "MSFT", "NVDA"]
CR_SYMS = ["BTC", "ETH", "BNB"]


def _nasdaq_body(sym: str, dates: list[str]) -> bytes:
    rows = [{"date": f"{d[5:7]}/{d[8:10]}/{d[:4]}", "close": "$100.00", "volume": "1,000", "open": "$99.00",
             "high": "$101.00", "low": "$98.00"} for d in sorted(dates, reverse=True)]
    return json.dumps({"data": {"symbol": sym, "totalRecords": len(rows), "tradesTable": {"rows": rows}}}).encode()


def _write_run(reports: Path, *, results="WAITING_DATA", nasdaq_dates=None, meta_latest=None, hold="HOLD",
               corrupt_sha=False, fills=0):
    rd = reports / "phase3e" / "runs" / RUN_ID
    (rd / "continuity_gate").mkdir(parents=True, exist_ok=True)
    ledgers = [f"L{i}" for i in range(10)]
    res = {f"V|{l}": results for l in ledgers}
    (rd / "run_manifest.json").write_text(json.dumps({"run_id": RUN_ID, "results": res}))
    with open(rd / "ledger_records.jsonl", "w") as f:
        for l in ledgers:
            pb = [{"date": "2026-11-09", "fill": {"qty": 1}}] if fills else []
            f.write(json.dumps({"run_id": RUN_ID, "ledger_id": l, "result": results, "processed_bars": pb}) + "\n")
    (rd / "builder_status.json").write_text(json.dumps({"run_id": RUN_ID, "orders_placed": 0}))
    (rd / "continuity_gate.json").write_text(json.dumps({"gate_version": "CG_v1", "operator_hold": hold,
                                                         "blocked_versions": ["A", "B", "C", "NVDA_base", "SPY_trend"]}))
    nd = nasdaq_dates or _xnys("2026-11-02", "2026-11-06")
    for s in ("NVDA", "SPY"):
        body = _nasdaq_body(s, nd)
        (rd / "continuity_gate" / f"nasdaq_{s}_raw.body").write_bytes(body)
        sha = hashlib.sha256(body).hexdigest()
        if corrupt_sha:
            sha = "0" * 64
        (rd / "continuity_gate" / f"nasdaq_{s}_meta.json").write_text(json.dumps({
            "symbol": s, "http_status": 200, "sha256": sha, "raw_file": f"nasdaq_{s}_raw.body",
            "latest_data_date": meta_latest or max(nd)}))
    hr = reports / "phase3k"; hr.mkdir(parents=True, exist_ok=True)
    (hr / "hold_registry.jsonl").write_text(json.dumps({"type": "hold", "state": "HOLD", "seq": 0}) + "\n")
    return rd


def _write_market(data_root: Path, *, us_fetch=None, cr_fetch=None, us_last="2026-11-09", cr_last="2026-11-09"):
    """data_root/{raw/us, raw/crypto, metadata}. us_fetch/cr_fetch: dict sym -> bars_fetch_started_utc."""
    (data_root / "raw/us").mkdir(parents=True, exist_ok=True)
    (data_root / "raw/crypto").mkdir(parents=True, exist_ok=True)
    (data_root / "metadata").mkdir(parents=True, exist_ok=True)
    (data_root / "raw/calendar").mkdir(parents=True, exist_ok=True)
    us_fetch = us_fetch or {}
    cr_fetch = cr_fetch or {}
    vals = {"SPY": 735.29, "QQQ": 656.10, "MSFT": 530.61, "NVDA": 186.64}
    last = {"SPY": 752.69, "QQQ": 679.23, "MSFT": 547.31, "NVDA": 178.67}
    for i, s in enumerate(US_SYMS):
        days = _xnys("2026-08-03", us_last)
        f = _frame(days, base=500, seed=i + 1)
        f.loc[pd.Timestamp("2026-11-06"), "Close"] = vals[s]
        f.loc[pd.Timestamp(us_last), "Close"] = last[s]
        f.to_csv(data_root / "raw/us" / f"{s}_1d.csv", index_label="Date")
        (data_root / "metadata" / f"us_{s}_1d.json").write_text(json.dumps(_meta(us_fetch.get(s, "2026-11-09T22:42:42+00:00"))))
    for i, s in enumerate(CR_SYMS):
        days = _crypto_days("2026-08-01", cr_last)
        f = _frame(days, base=70000 / (i + 1), seed=20 + i, sym=s)
        f.loc[pd.Timestamp(cr_last), "Close"] = 74885.32 if s == "BTC" else float(f["Close"].iloc[-1])
        f.to_csv(data_root / "raw/crypto" / f"{s}_1d.csv", index_label="Date")
        (data_root / "metadata" / f"crypto_{s}_1d.json").write_text(json.dumps(_meta(cr_fetch.get(s, "2026-11-09T00:05:00+00:00"))))


def _builder_row(conn, *, results="WAITING_DATA", run_id=RUN_ID):
    det = {"run_id": run_id, "orders_placed": 0,
           "run_manifest": {"run_id": run_id, "results": {f"V|L{i}": results for i in range(10)}},
           "gated_run": {"continuity_gate": {"blocked_versions": ["A", "B", "C", "NVDA_base", "SPY_trend"]}}}
    conn.execute("INSERT INTO job_runs (job_name, started_at_utc, finished_at_utc, status, message, details_json) VALUES (?,?,?,?,?,?)",
                 ("builder_paper", "2026-11-09T22:42:41+00:00", "2026-11-09T22:42:43+00:00", "ok",
                  f"outcome={results} run_id={run_id}", json.dumps(det)))
    conn.commit()


@pytest.fixture
def brief_env(tmp_path, monkeypatch):
    from jobs import morning_brief as MB
    from common import db as DB
    from common.paths import PATHS
    import paper.challenger_section as CS
    import paper.run_gate as RG
    data_root = tmp_path / "data"
    reports = tmp_path / "reports"; reports.mkdir()
    for k, sub in (("data_raw_us", "raw/us"), ("data_raw_crypto", "raw/crypto"), ("data_metadata", "metadata"),
                   ("data_raw_calendar", "raw/calendar")):
        monkeypatch.setitem(PATHS, k, data_root / sub)
    monkeypatch.setitem(PATHS, "reports", reports)
    dbp = tmp_path / "desk.sqlite"; DB.init_db(dbp)
    monkeypatch.setattr(MB, "get_conn", lambda: DB.get_conn(dbp))
    monkeypatch.setattr(MB, "init_db", lambda: None)
    monkeypatch.setattr(MB, "ensure_layout", lambda: None)
    monkeypatch.setattr(MB, "read_rules_text", lambda: "")
    monkeypatch.setattr(MB, "refresh_us_bars_if_closed", lambda: {"attempted": False})
    monkeypatch.setattr(MB, "forward_status", lambda: {"frozen_versions": [], "chain": {}})
    monkeypatch.setattr(MB, "verify_chain", lambda: {"ok": True})
    monkeypatch.setattr(MB, "_now_utc", lambda: _utc(NOW_BRIEF))
    monkeypatch.setattr(CS, "halt_banner", lambda: [])
    monkeypatch.setattr(CS, "section_lines", lambda: [])
    monkeypatch.setattr(CS, "risk1_lines", lambda: [])
    monkeypatch.setattr(RG, "acceptance_lines", lambda: [])

    class Env:
        pass
    e = Env()
    e.MB, e.dbp, e.data_root, e.reports = MB, dbp, data_root, reports

    def run(*, builder_results="WAITING_DATA"):
        conn = DB.get_conn(dbp); _builder_row(conn, results=builder_results); conn.close()
        MB.main()
        text = (reports / "brief_2026-11-10.md").read_text()
        c = sqlite3.connect(dbp)
        row = c.execute("SELECT status, message FROM job_runs WHERE job_name='morning_brief' ORDER BY id DESC").fetchone()
        return text, row
    e.run = run
    return e


def _lines_with(text, *needles):
    return [l for l in text.splitlines() if all(n in l for n in needles)]


def test_b00_positive_control_complete_data_consistent(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, nasdaq_dates=_xnys("2026-11-02", "2026-11-09"))
    text, row = e.run()
    assert "一致性检查：CONSISTENT" in text and "⚠️ 晨报一致性检查未通过" not in text
    assert _lines_with(text, "us/SPY", "收盘 2026-11-09", "752.69")
    assert _lines_with(text, "crypto/BTC", "收盘 2026-11-08")
    assert _lines_with(text, "Nasdaq", "NVDA", "2026-11-09")
    assert "BRIEF_FACTS_V1" in text
    assert row[0] == "ok"


def test_b01_msft_qqq_intraday_labelled_with_fetch_time_never_close(brief_env):
    e = brief_env
    _write_market(e.data_root, us_fetch={"MSFT": "2026-11-09T20:06:52+00:00", "QQQ": "2026-11-09T20:06:52+00:00"}, cr_last="2026-11-08")
    _write_run(e.reports)
    text, row = e.run()
    for sym, v in (("MSFT", "547.31"), ("QQQ", "679.23")):
        hits = [l for l in text.splitlines() if v in l and "BRIEF_FACTS" not in l]
        assert hits and all("盘中" in l and "2026-11-09T20:06:52" in l for l in hits), hits
        assert not _lines_with(text, f"us/{sym}", "收盘 2026-11-09")
        assert _lines_with(text, f"us/{sym}", "WAITING_DATA")
    facts = json.loads(text.split("BRIEF_FACTS_V1")[1].split("-->")[0])
    assert "MSFT" not in facts["closes"] and "QQQ" not in facts["closes"]


def test_b02_crypto_unclosed_bar_not_a_close(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_fetch={s: "2026-11-09T20:06:55+00:00" for s in CR_SYMS})
    _write_run(e.reports)
    text, row = e.run()
    btc = [l for l in text.splitlines() if "74885.32" in l and "BRIEF_FACTS" not in l]
    assert btc and all("盘中" in l and "2026-11-09T20:06:55" in l for l in btc)
    assert _lines_with(text, "crypto/BTC", "收盘 2026-11-08")
    assert not _lines_with(text, "crypto/BTC", "收盘 2026-11-09")


def test_b03_stale_cache_marked_waiting_not_close(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-06", cr_fetch={s: "2026-11-06T08:06:14+00:00" for s in CR_SYMS})
    _write_run(e.reports)
    text, row = e.run()
    l = [x for x in _lines_with(text, "crypto/BTC", "WAITING_DATA") if x.startswith("- ⚠️ crypto/BTC")]
    assert l and "数据完整至 2026-11-05" in l[0] and "非最新收盘" in l[0]
    assert not _lines_with(text, "crypto/BTC", "收盘 2026-11-06")
    assert [x for x in text.splitlines() if "2026-11-06" in x and "盘中" in x and "crypto/BTC" not in x] or \
        _lines_with(text, "盘中", "2026-11-06T08:06:14")


def test_b04_waiting_data_summary_prominent(brief_env):
    e = brief_env
    _write_market(e.data_root, us_fetch={"MSFT": "2026-11-09T20:06:52+00:00"}, cr_last="2026-11-08")
    _write_run(e.reports)
    text, row = e.run()
    head = "\n".join(text.splitlines()[:8])
    assert "WAITING_DATA" in head and "us/MSFT" in head


def test_b05_nasdaq_date_mismatch_with_raw_response_is_loud(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, meta_latest="2026-11-09")  # 元数据声称 11-09，原始响应只到 11-06
    text, row = e.run()
    assert text.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过")
    assert "Nasdaq" in "\n".join(text.splitlines()[:12]) and "2026-11-06" in "\n".join(text.splitlines()[:12])
    assert _lines_with(text, "Nasdaq", "NVDA", "2026-11-06")  # 正文显示原始响应日期
    assert row[0] == "error" and "INCONSISTENT" in row[1]


def test_b06_nasdaq_raw_hash_mismatch_is_loud(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, corrupt_sha=True)
    text, row = e.run()
    assert text.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过") and "sha256" in text.split("\n## ")[0]


def test_b07_outcome_mismatch_with_run_record_is_loud(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, results="WAITING_DATA")
    text, row = e.run(builder_results="SUCCESS")  # job_runs 声称成功，运行目录记录 WAITING_DATA
    top = text.split("\n## ")[0]
    assert text.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过") and "outcome" in top
    assert row[0] == "error"


def test_b08_hold_mismatch_is_loud(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, hold="NONE")  # 运行时记录无 HOLD，但登记簿是 HOLD
    text, row = e.run()
    assert text.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过") and "hold" in text.split("\n## ")[0].lower()


def test_b09_verifier_crash_is_shown_not_silent(brief_env, monkeypatch):
    e = brief_env
    import paper.brief_facts as BF
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports)
    monkeypatch.setattr(BF, "verify_brief_text", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
    text, row = e.run()
    assert text.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过") and "NOT_VERIFIED" in text.splitlines()[0]
    assert "boom" in text.split("\n## ")[0] and row[0] == "error"


# ---- save_brief.py（例行代理撰写的晨报的正式保存路径） ----

def _save_root(tmp_path):
    root = tmp_path / "desk"
    (root / "reports").mkdir(parents=True)
    (root / "src").symlink_to(ROOT / "src")
    (root / "config").symlink_to(ROOT / "config")
    _write_market(root / "data", us_fetch={"MSFT": "2026-11-09T20:06:52+00:00", "QQQ": "2026-11-09T20:06:52+00:00"},
                  cr_fetch={s: "2026-11-09T20:06:55+00:00" for s in CR_SYMS})
    _write_run(root / "reports")
    return root


def _save(root, body: str, tmp_path):
    f = tmp_path / "in.md"; f.write_text(body)
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "save_brief.py"), "--root", str(root), "--run-id", RUN_ID,
                        "--data-date", "2026-11-09", "--file", str(f), "--now", NOW_BRIEF],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    rec = json.loads(p.stdout.strip().splitlines()[-1])
    return rec, (root / rec["path"]).read_text()


def test_b10_save_brief_agent_prose_intraday_as_close_is_flagged(tmp_path):
    root = _save_root(tmp_path)
    body = "# 研究晨报\n- SPY 收 752.69（前日 735.29），NVDA 178.67。\n- QQQ 679.23（前日 656.10），MSFT 547.31（前日 530.61）。\n"
    rec, saved = _save(root, body, tmp_path)
    assert saved.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过")
    assert "MSFT" in saved.split(body[:6])[0] and "QQQ" in saved.split(body[:6])[0]
    assert rec["consistency"]["status"] in ("INCONSISTENT",)
    assert saved.endswith(body)  # 原文保留，不静默改写


def test_b11_save_brief_correct_facts_saved_verbatim(tmp_path):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    facts = {"run_id": RUN_ID, "outcome": "WAITING_DATA", "fills": 0, "hold_state": "HOLD",
             "blocked_versions": ["A", "B", "C", "NVDA_base", "SPY_trend"],
             "closes": {"SPY": {"date": "2026-11-09", "value": 752.69}},
             "nasdaq_latest": {"NVDA": "2026-11-06", "SPY": "2026-11-06"}}
    body = ("# 研究晨报\n- SPY 收盘 752.69。\n- MSFT 547.31（盘中数据，抓取时间 2026-11-09T20:06:52+00:00，非收盘价）。\n"
            + BF.render_facts_block(facts) + "\n")
    rec, saved = _save(root, body, tmp_path)
    assert saved == body and rec["consistency"]["status"] == "CONSISTENT"


def test_b12_save_brief_without_facts_is_not_verified_banner(tmp_path):
    root = _save_root(tmp_path)
    rec, saved = _save(root, "# 研究晨报\n- 无价格。\n", tmp_path)
    assert saved.splitlines()[0].startswith("# ⚠️ 晨报一致性检查未通过") and rec["consistency"]["status"] == "NOT_VERIFIED"


def test_b13_save_brief_wrong_outcome_and_close_claim_from_waiting_symbol(tmp_path):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    facts = {"run_id": RUN_ID, "outcome": "SUCCESS", "fills": 3, "hold_state": "HOLD",
             "blocked_versions": ["A", "B", "C", "NVDA_base", "SPY_trend"],
             "closes": {"MSFT": {"date": "2026-11-06", "value": 530.61}},
             "nasdaq_latest": {"NVDA": "2026-11-02", "SPY": "2026-11-06"}}
    rec, saved = _save(root, "# b\n" + BF.render_facts_block(facts) + "\n", tmp_path)
    top = saved.split("# b\n")[0]
    assert rec["consistency"]["status"] == "INCONSISTENT"
    for needle in ("outcome", "fills", "MSFT", "2026-11-02"):
        assert needle in top, needle


# =====================================================================================
# G. 守护
# =====================================================================================

def test_g01_registered_gate_files_unchanged_from_baseline():
    for f in ("scripts/continuity_gate.py", "scripts/run_builder_gated.py", "src/paper/sched_data.py", "src/paper/run_gate.py",
              "src/paper/shadow_runner.py"):
        base = subprocess.run(["git", "show", f"9a4cb1d:{f}"], cwd=ROOT, capture_output=True, check=True).stdout
        assert (ROOT / f).read_bytes() == base, f


def test_g02_new_code_never_touches_hold_or_formal_paths():
    for f in ("src/paper/brief_facts.py", "src/jobs/scout.py", "scripts/nightly_quant_audit.py", "src/jobs/morning_brief.py",
              "scripts/save_brief.py"):
        s = (ROOT / f).read_text()
        assert "RELEASED" not in s.replace('"RELEASED"', "") or f == "src/paper/brief_facts.py"
        assert "/workspace/quant-desk/" not in s
    bf = (ROOT / "src/paper/brief_facts.py").read_text()
    assert "open(" not in bf.replace("read_text", "").replace("read_bytes", "") or "'w'" not in bf
