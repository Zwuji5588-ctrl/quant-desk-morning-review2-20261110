"""2026-11-10 晨报问题专项：数据门禁（隔离分支，仅合成数据）。

覆盖：严格收盘 K 线过滤（加密 + 美股）、Nasdaq 缺口分类（发布延迟 vs 中间缺口）、
旧缓存 / 文件替换 / 哈希不匹配 / 时间戳异常、例行任务缺口分类（不补写）、
经济日历状态（无可靠来源 → NOT VERIFIED）、晨报与运行结果一致性、
以及 13 项集成场景：任何非 OK 数据状态都不得产生信号 / 订单 / 成交。

不启动正式 Builder，不读写正式 desk.sqlite / 账本 / HOLD。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common import candle_closure as CC  # noqa: E402
from common import econ_calendar_status as ECS  # noqa: E402
from paper import brief_consistency as BC  # noqa: E402
from paper import data_gate_status as DG  # noqa: E402
from paper import routine_gap_audit as RGA  # noqa: E402

UTC = timezone.utc


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _crypto_df(days, vol=10000.0, extra_cols=None):
    rows = []
    for i, d in enumerate(days):
        px = 75000.0 + i
        r = {"Date": d, "Symbol": "BTC", "Open": px, "High": px + 500, "Low": px - 500, "Close": px + 10, "Volume": vol}
        if extra_cols:
            r.update(extra_cols(d))
        rows.append(r)
    f = pd.DataFrame(rows)
    f["Date"] = pd.to_datetime(f["Date"])
    return f.set_index("Date").sort_index()


def _days(start: str, n: int):
    s = pd.Timestamp(start)
    return [str((s + pd.Timedelta(days=i)).date()) for i in range(n)]


def _us_df(days):
    rows = [{"Date": d, "Open": 100.0 + i, "High": 102.0 + i, "Low": 99.0 + i, "Close": 101.0 + i, "Volume": 1e6}
            for i, d in enumerate(days)]
    f = pd.DataFrame(rows)
    f["Date"] = pd.to_datetime(f["Date"])
    return f.set_index("Date").sort_index()


US_SESS = ["2026-10-29", "2026-10-30", "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09"]


# =====================================================================================
# A. 加密 K 线收盘判定（问题 2）
# =====================================================================================

def test_c01_normal_closed_bars_ok():
    """抓取于 11-10 00:05Z：11-09 已收盘（00:00Z + 60s 结算余量）→ 全部接受，OK。"""
    df = _crypto_df(_days("2026-11-01", 9))  # 11-01..11-09
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-10T00:05:00Z"))
    assert r["verdict"] == "OK", r
    assert r["rejected"] == []
    assert r["data_complete_through"] == "2026-11-09"
    assert r["expected_last_closed"] == "2026-11-09"
    assert r["frame"] is not None and len(r["frame"]) == 9


def test_c02_real_incident_nov6_partial_bar_rejected_by_fetch_time_not_run_time():
    """复现 20261110 夜间审计缺陷：11-06 K 线抓取于 11-06 08:06Z（BTC 量≈5383），
    审计运行于 11-09 19:00Z。旧逻辑用运行时间判断 → 误判已收盘；新逻辑按抓取时间 → 拒绝并记录原因。"""
    days = _days("2026-10-28", 10)  # .. 2026-11-06
    df = _crypto_df(days)
    df.loc[pd.Timestamp("2026-11-06"), "Volume"] = 5383.0
    # 旧逻辑（nightly_quant_audit.closed_bars 9a4cb1d 版本）在 11-09 19:00Z 运行时会保留 11-06
    import importlib.util
    spec = importlib.util.spec_from_file_location("nqa_old_logic", ROOT / "tests" / "_legacy_closed_bars_9a4cb1d.py")
    legacy = importlib.util.module_from_spec(spec); spec.loader.exec_module(legacy)
    kept, dropped = legacy.closed_bars(df, "crypto", _utc("2026-11-09T19:00:49Z"))
    assert "2026-11-06" not in dropped and pd.Timestamp("2026-11-06") in kept.index  # 缺陷复现
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-06T08:06:11Z"),
                              now_utc=_utc("2026-11-09T19:00:49Z"))
    assert pd.Timestamp("2026-11-06") not in r["accepted_frame"].index
    assert {"date": "2026-11-06", "reason": "not_closed_at_fetch"} in [
        {k: x[k] for k in ("date", "reason")} for x in r["rejected"]]
    assert r["data_complete_through"] == "2026-11-05"
    # 运行于 11-09 19:00Z：11-06..11-08 都应已收盘，但 11-06 08:06Z 之后无抓取 → 相对运行时间过期 → WAITING_DATA，不得当成完整
    assert r["verdict"] == "WAITING_DATA" and "stale_vs_now" in r["issues"][0]
    assert r["expected_last_closed_at_now"] == "2026-11-08"
    assert r["frame"] is None and DG.signal_frame(r) is None
    assert r["rejected"][0]["fetch_started_utc"].startswith("2026-11-06T08:06:11")
    # 同一批数据若在抓取当时消费：正在形成的 11-06 被拒绝且记录，截至 11-05 完整 → OK
    r_then = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-06T08:06:11Z"), now_utc=_utc("2026-11-06T08:10:00Z"))
    assert r_then["verdict"] == "OK" and [x["date"] for x in r_then["rejected"]] == ["2026-11-06"]


def test_c03_near_close_boundary():
    """临近收盘：11-09 23:59:30Z 抓取 → 11-09 未收盘；00:00:30Z（未过 60s 结算余量）仍拒绝；00:01:00Z 接受。"""
    df = _crypto_df(_days("2026-11-05", 5))  # 11-05..11-09
    for ft, closed in (("2026-11-09T23:59:30Z", False), ("2026-11-10T00:00:30Z", False), ("2026-11-10T00:01:00Z", True)):
        r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc(ft))
        assert (pd.Timestamp("2026-11-09") in r["accepted_frame"].index) is closed, ft
        if not closed:
            assert r["rejected"][-1]["date"] == "2026-11-09"


def test_c04_unclosed_bar_never_reaches_frame_and_middle_unclosed_is_error():
    df = _crypto_df(_days("2026-11-05", 5))
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-09T20:06:56Z"))
    assert pd.Timestamp("2026-11-09") not in r["frame"].index
    # 中间 K 线的 confirm=0（数据源声明未完成）→ 不是“尾部正在形成”，属于数据错误
    df2 = _crypto_df(_days("2026-11-05", 5), extra_cols=lambda d: {"confirm": 0 if d == "2026-11-07" else 1})
    r2 = CC.filter_closed_bars(df2, "crypto", fetch_started_utc=_utc("2026-11-10T01:00:00Z"))
    assert r2["verdict"] == "DATA_ERROR"
    assert r2["frame"] is None
    assert any(x["date"] == "2026-11-07" and x["reason"] == "source_not_confirmed" for x in r2["rejected"])


def test_c05_timezone_change_index_rejected():
    """时区：K 线日期必须是 UTC 午夜。以北京时间午夜标注的索引（= UTC 16:00 前一日）→ DATA_ERROR，不得改写。"""
    df = _crypto_df(_days("2026-11-05", 4))
    bj = df.copy(); bj.index = bj.index.tz_localize("Asia/Shanghai")
    r = CC.filter_closed_bars(bj, "crypto", fetch_started_utc=_utc("2026-11-10T01:00:00Z"))
    assert r["verdict"] == "DATA_ERROR" and r["frame"] is None
    assert any("timestamp" in i for i in r["issues"])
    utc_aware = df.copy(); utc_aware.index = utc_aware.index.tz_localize("UTC")
    r2 = CC.filter_closed_bars(utc_aware, "crypto", fetch_started_utc=_utc("2026-11-10T01:00:00Z"))
    assert r2["verdict"] != "DATA_ERROR"  # UTC 午夜带时区 → 可接受
    naive_hour = df.copy(); naive_hour.index = naive_hour.index + pd.Timedelta(hours=8)
    r3 = CC.filter_closed_bars(naive_hour, "crypto", fetch_started_utc=_utc("2026-11-10T01:00:00Z"))
    assert r3["verdict"] == "DATA_ERROR"
    # fetch 时间无时区 → 无法证明收盘
    r4 = CC.filter_closed_bars(df, "crypto", fetch_started_utc=datetime(2026, 11, 10, 1, 0))
    assert r4["verdict"] == "DATA_ERROR" and "closure_unprovable" in " ".join(r4["issues"])


def test_c06_duplicates_block_without_silent_drop():
    df = _crypto_df(_days("2026-11-05", 4))
    dup = pd.concat([df, df.iloc[[-1]]]).sort_index()
    before = dup.copy()
    r = CC.filter_closed_bars(dup, "crypto", fetch_started_utc=_utc("2026-11-10T01:00:00Z"))
    assert r["verdict"] == "DATA_ERROR" and r["frame"] is None
    assert any("duplicate" in i for i in r["issues"])
    pd.testing.assert_frame_equal(dup, before)  # 输入未被修改


def test_c07_source_delay_is_waiting_not_ok():
    """数据源延迟：11-10 06:00Z 抓取，应已有 11-09，但源只给到 11-08 → WAITING_DATA，不得当成完整。"""
    df = _crypto_df(_days("2026-11-01", 8))  # ..11-08
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-10T06:00:00Z"))
    assert r["verdict"] == "WAITING_DATA"
    assert r["expected_last_closed"] == "2026-11-09" and r["data_complete_through"] == "2026-11-08"
    assert r["frame"] is None and r["accepted_frame"] is not None
    assert not DG.signals_allowed(r["verdict"])


def test_c08_cross_day_and_gap():
    """跨日：抓取恰在跨日后 → 前一日可用、当日拒绝；中间缺一天 → DATA_ERROR（不得跳过）。"""
    df = _crypto_df(_days("2026-11-06", 5))  # 11-06..11-10
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-10T00:02:00Z"))
    assert r["data_complete_through"] == "2026-11-09"
    assert [x["date"] for x in r["rejected"]] == ["2026-11-10"]
    assert r["verdict"] == "OK"
    gap = df.drop(pd.Timestamp("2026-11-08"))
    r2 = CC.filter_closed_bars(gap, "crypto", fetch_started_utc=_utc("2026-11-10T00:02:00Z"))
    assert r2["verdict"] == "DATA_ERROR" and any("gap" in i for i in r2["issues"])


def test_c09_future_bar_and_close_time_mismatch_are_errors():
    df = _crypto_df(_days("2026-11-06", 6))  # ..11-11, fetched 11-10 → 11-11 is a future bar
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-10T03:00:00Z"))
    assert r["verdict"] == "DATA_ERROR" and any("future_bar" in i for i in r["issues"])
    ok_ct = lambda d: {"close_time": int((pd.Timestamp(d, tz="UTC") + pd.Timedelta(days=1)).value // 10**6) - 1}
    df2 = _crypto_df(_days("2026-11-06", 4), extra_cols=ok_ct)
    assert CC.filter_closed_bars(df2, "crypto", fetch_started_utc=_utc("2026-11-10T03:00:00Z"))["verdict"] == "OK"
    bad_ct = lambda d: {"close_time": int((pd.Timestamp(d, tz="UTC") + pd.Timedelta(hours=8)).value // 10**6)}
    df3 = _crypto_df(_days("2026-11-06", 4), extra_cols=bad_ct)
    r3 = CC.filter_closed_bars(df3, "crypto", fetch_started_utc=_utc("2026-11-10T03:00:00Z"))
    assert r3["verdict"] == "DATA_ERROR" and any("close_time" in i for i in r3["issues"])


def test_c10_legacy_metadata_fetch_time_uncertainty():
    """旧元数据只有 fetch_time_utc（写于资金费率抓取之后，晚于 K 线抓取）→ 不能证明临界 K 线已收盘。"""
    df = _crypto_df(_days("2026-11-05", 5))  # ..11-09
    meta_legacy = {"fetch_time_utc": "2026-11-10T00:05:00+00:00"}
    ft, basis = CC.fetch_basis_from_meta(meta_legacy)
    assert basis == "legacy_meta_fetch_time_utc"
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=ft, basis=basis)
    assert any(x["date"] == "2026-11-09" and x["reason"] == "closure_unprovable_legacy_fetch_time" for x in r["rejected"])
    meta_new = {"fetch_time_utc": "2026-11-10T00:05:00+00:00", "extra": {"bars_fetch_started_utc": "2026-11-10T00:04:00+00:00"}}
    ft2, basis2 = CC.fetch_basis_from_meta(meta_new)
    assert basis2 == "bars_fetch_started_utc"
    assert CC.filter_closed_bars(df, "crypto", fetch_started_utc=ft2, basis=basis2)["data_complete_through"] == "2026-11-09"
    ft3, basis3 = CC.fetch_basis_from_meta({})
    assert ft3 is None
    assert CC.filter_closed_bars(df, "crypto", fetch_started_utc=ft3, basis=basis3)["verdict"] == "DATA_ERROR"


# =====================================================================================
# B. 美股 K 线收盘判定（新发现：MSFT/QQQ 11-09 盘中 K 线被当作收盘）
# =====================================================================================

def test_u01_msft_intraday_bar_fetched_1506_et_rejected():
    df = _us_df(US_SESS)
    r = CC.filter_closed_bars(df, "us", fetch_started_utc=_utc("2026-11-09T20:06:52Z"))
    assert [x["date"] for x in r["rejected"]] == ["2026-11-09"]
    assert r["rejected"][0]["reason"] == "not_closed_at_fetch"
    assert r["data_complete_through"] == "2026-11-06"
    assert r["verdict"] == "OK"  # 截至抓取时最新完整会话 = 11-06，已交付
    r2 = CC.filter_closed_bars(df, "us", fetch_started_utc=_utc("2026-11-09T22:42:42Z"))  # 17:42 ET
    assert r2["data_complete_through"] == "2026-11-09" and r2["rejected"] == []


def test_u02_dst_boundary_close_times():
    """10-30（EDT，收盘 20:00Z）与 11-02（EST，收盘 21:00Z）+ 60 分钟余量。"""
    df = _us_df(["2026-10-29", "2026-10-30"])
    assert CC.filter_closed_bars(df, "us", fetch_started_utc=_utc("2026-10-30T21:00:00Z"))["data_complete_through"] == "2026-10-30"
    assert CC.filter_closed_bars(df, "us", fetch_started_utc=_utc("2026-10-30T20:59:00Z"))["rejected"][0]["date"] == "2026-10-30"
    df2 = _us_df(["2026-10-30", "2026-11-02"])
    assert CC.filter_closed_bars(df2, "us", fetch_started_utc=_utc("2026-11-02T21:30:00Z"))["rejected"][0]["date"] == "2026-11-02"
    assert CC.filter_closed_bars(df2, "us", fetch_started_utc=_utc("2026-11-02T22:00:00Z"))["rejected"] == []


def test_u03_us_weekend_bar_and_session_hole_error():
    df = _us_df(["2026-11-05", "2026-11-06", "2026-11-07"])
    assert CC.filter_closed_bars(df, "us", fetch_started_utc=_utc("2026-11-10T00:00:00Z"))["verdict"] == "DATA_ERROR"
    hole = _us_df(["2026-11-03", "2026-11-05", "2026-11-06"])
    r = CC.filter_closed_bars(hole, "us", fetch_started_utc=_utc("2026-11-07T00:00:00Z"))
    assert r["verdict"] == "DATA_ERROR" and any("2026-11-04" in i for i in r["issues"])


# =====================================================================================
# C. Nasdaq 覆盖分类（问题 1）
# =====================================================================================
REQ = ["2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09"]


def test_n01_latest_missing_before_publish_window_is_publish_pending():
    """真实事件：22:42Z（17:42 ET）请求，Nasdaq 只到 11-06 → 发布未到（WAITING_DATA），不是数据错误，也不是 OK。"""
    nq = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"]
    r = DG.classify_nasdaq_coverage(REQ, nq, request_utc=_utc("2026-11-09T22:42:42Z"))
    assert r["verdict"] == "WAITING_DATA"
    assert r["per_day"]["2026-11-09"] == "PUBLISH_PENDING"
    assert r["overdue"] is False
    assert r["earliest_expected_publish_utc"].startswith("2026-11-10T02:47")  # close 21:00Z + 5h47m（唯一观测的下界）
    assert not DG.signals_allowed(r["verdict"])


def test_n02_latest_missing_after_deadline_is_overdue_but_still_blocked():
    nq = ["2026-11-04", "2026-11-05", "2026-11-06"]
    r = DG.classify_nasdaq_coverage(REQ, nq, request_utc=_utc("2026-11-10T06:00:00Z"))
    assert r["verdict"] == "WAITING_DATA" and r["overdue"] is True
    assert r["per_day"]["2026-11-09"] == "LATEST_OVERDUE"


def test_n03_intermediate_missing_is_data_error():
    nq = ["2026-11-04", "2026-11-06", "2026-11-09"]
    r = DG.classify_nasdaq_coverage(REQ, nq, request_utc=_utc("2026-11-10T06:00:00Z"))
    assert r["verdict"] == "DATA_ERROR"
    assert r["per_day"]["2026-11-05"] == "INTERMEDIATE_GAP"


def test_n04_request_failure_and_empty():
    assert DG.classify_nasdaq_coverage(REQ, None, request_utc=_utc("2026-11-10T06:00:00Z"),
                                       error="HTTP 503")["verdict"] == "WAITING_DATA"
    r = DG.classify_nasdaq_coverage(REQ, [], request_utc=_utc("2026-11-10T06:00:00Z"))
    assert r["verdict"] != "OK"


def test_n05_static_snapshot_is_not_gate_source():
    """data/raw/us_nasdaq/*.csv 静态快照（末行 11-02）不是闸门数据源；闸门读的是实时接口原始响应。"""
    import inspect
    src = (ROOT / "scripts" / "continuity_gate.py").read_text() + (ROOT / "src" / "paper" / "sched_data.py").read_text()
    assert "us_nasdaq" not in src
    assert "api.nasdaq.com" in (ROOT / "src" / "paper" / "sched_data.py").read_text()


# =====================================================================================
# D. 旧缓存 / 文件替换 / 哈希 / 时间戳
# =====================================================================================

def test_d01_stale_cache_and_regression():
    prev = {"latest_data_date": "2026-11-06", "sha256": "aa", "response_utc": "2026-11-09T22:42:43Z"}
    same = {"latest_data_date": "2026-11-06", "sha256": "aa", "response_utc": "2026-11-10T06:00:00Z"}
    r = DG.detect_stale_cache(prev, same, expected_session="2026-11-09")
    assert r["verdict"] == "STALE" and "identical" in r["reason"]
    regressed = {"latest_data_date": "2026-11-05", "sha256": "bb", "response_utc": "2026-11-10T06:00:00Z"}
    assert DG.detect_stale_cache(prev, regressed, expected_session="2026-11-09")["verdict"] == "DATA_ERROR"
    fresh = {"latest_data_date": "2026-11-09", "sha256": "cc", "response_utc": "2026-11-10T06:00:00Z"}
    assert DG.detect_stale_cache(prev, fresh, expected_session="2026-11-09")["verdict"] == "OK"


def test_d02_file_replaced_and_hash_mismatch(tmp_path):
    p = tmp_path / "NVDA_1d.csv"
    body = _us_df(US_SESS).to_csv(index_label="Date").encode()
    p.write_bytes(body)
    meta = {"extra": {"payload_sha256": hashlib.sha256(body).hexdigest()}}
    assert DG.verify_file_integrity(p, meta)["verdict"] == "OK"
    p.write_bytes(body.replace(b"101.0", b"111.0", 1))  # 文件被替换
    r = DG.verify_file_integrity(p, meta)
    assert r["verdict"] == "DATA_ERROR" and "mismatch" in r["reason"]
    assert DG.verify_file_integrity(p, {"extra": {}})["verdict"] == "DATA_ERROR"  # 无登记哈希 → 不能证明
    assert DG.verify_file_integrity(tmp_path / "missing.csv", meta)["verdict"] == "DATA_ERROR"


def test_d03_timestamp_anomalies():
    now = _utc("2026-11-10T06:00:00Z")
    assert DG.check_meta_timestamps({"fetch_time_utc": "2026-11-11T00:00:00+00:00", "market_time_end": "2026-11-09"}, now)["verdict"] == "DATA_ERROR"
    assert DG.check_meta_timestamps({"fetch_time_utc": "2026-11-09T20:06:52+00:00", "market_time_end": "2026-11-12"}, now)["verdict"] == "DATA_ERROR"
    assert DG.check_meta_timestamps({"fetch_time_utc": "garbage", "market_time_end": "2026-11-09"}, now)["verdict"] == "DATA_ERROR"
    assert DG.check_meta_timestamps({"fetch_time_utc": "2026-11-09T22:42:42+00:00", "market_time_end": "2026-11-09"}, now)["verdict"] == "OK"


def test_d04_cross_source_time_inconsistency():
    assert DG.cross_source_latest("2026-11-09", "2026-11-06", expected_session="2026-11-09")["verdict"] == "WAITING_DATA"
    assert DG.cross_source_latest("2026-11-10", "2026-11-09", expected_session="2026-11-09")["verdict"] == "DATA_ERROR"
    assert DG.cross_source_latest("2026-11-06", "2026-11-09", expected_session="2026-11-09")["verdict"] == "WAITING_DATA"
    assert DG.cross_source_latest("2026-11-09", "2026-11-09", expected_session="2026-11-09")["verdict"] == "OK"


def test_d05_combine_worst_wins_and_hold_blocks_everything():
    assert DG.combine(["OK", "WAITING_DATA", "STALE"]) == "STALE"
    assert DG.combine(["OK", "DATA_ERROR", "WAITING_DATA"]) == "DATA_ERROR"
    assert DG.combine([]) == "DATA_ERROR"  # 没有任何证据 ≠ OK
    assert DG.combine(["OK", "SOMETHING_NEW"]) == "DATA_ERROR"  # 未知状态按错误处理
    d = DG.builder_decision({"NVDA": "OK", "SPY": "OK"}, hold_state="HOLD")
    assert d["signals_allowed"] is False and d["orders_allowed"] is False and d["fills_allowed"] is False
    assert d["auto_backfill_allowed"] is False


# =====================================================================================
# E. 例行任务缺口（问题 3）
# =====================================================================================

def _jr(id_, job, start, status="ok", finished=True, details=None):
    return {"id": id_, "job_name": job, "started_at_utc": start, "finished_at_utc": start if finished else None,
            "status": status, "message": "", "details_json": json.dumps(details or {})}


def test_r01_five_categories_distinguished():
    slots = [
        {"routine": "scout", "slot_utc": "2026-11-06T12:00:00+00:00", "jobs": ["collectors", "scout"], "report": None},
        {"routine": "scout", "slot_utc": "2026-11-06T08:00:00+00:00", "jobs": ["collectors", "scout"], "report": None},
        {"routine": "scout", "slot_utc": "2026-11-06T04:00:00+00:00", "jobs": ["collectors", "scout"], "report": None},
        {"routine": "scout", "slot_utc": "2026-11-06T00:00:00+00:00", "jobs": ["collectors", "scout"], "report": None},
        {"routine": "quant", "slot_utc": "2026-11-09T19:00:00+00:00", "jobs": ["quant_auditor"], "report": "reports/quant_nightly/20261110.md"},
    ]
    jobs = [
        _jr(29, "collectors", "2026-11-06T00:06:30+00:00", details={"us": {"NVDA": {"ok": False, "error": "HTTP 429"}}}),
        _jr(30, "scout", "2026-11-06T00:08:14+00:00"),
        _jr(31, "collectors", "2026-11-06T04:01:36+00:00", details={"us": {"NVDA": {"ok": True}}}),
        _jr(32, "scout", "2026-11-06T04:03:18+00:00"),
        _jr(33, "collectors", "2026-11-06T08:06:11+00:00", details={"us": {"NVDA": {"ok": True}}}),
        _jr(34, "quant_auditor", "2026-11-09T19:00:49+00:00"),
    ]
    artifacts = [{"kind": "findings", "path": "findings/findings_20261106T081400+0000.jsonl", "ts_utc": "2026-11-06T08:14:00+00:00"}]
    out = RGA.classify_slots(slots, jobs, artifacts, existing_reports=set())
    cat = {s["slot_utc"][:16]: s["category"] for s in out}
    assert cat["2026-11-06T12:00"] == "NOT_STARTED"
    assert cat["2026-11-06T08:00"] == "STARTED_NOT_COMPLETED"   # collectors ok + findings 文件，但没有 scout 运行记录
    assert cat["2026-11-06T04:00"] == "COLLECTED_NOT_VERIFIED"  # 采集 ok 但没有双源校验
    assert cat["2026-11-06T00:00"] == "COLLECTION_FAILED"
    assert cat["2026-11-09T19:00"] == "REPORT_FAILED"           # 任务 ok 但报告文件不存在
    for s in out:
        assert s["category"] in RGA.CATEGORIES
        assert s["backfilled"] is False


def test_r02_running_row_is_started_not_completed_and_audit_never_writes(tmp_path):
    db = tmp_path / "copy.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE job_runs (id INTEGER PRIMARY KEY, job_name TEXT, started_at_utc TEXT, finished_at_utc TEXT, status TEXT, message TEXT, details_json TEXT)")
    c.execute("INSERT INTO job_runs VALUES (1,'builder_paper','2026-11-06T22:31:00+00:00',NULL,'running','',NULL)")
    c.commit(); c.close()
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    jobs = RGA.load_job_runs_readonly(db)
    slots = RGA.expected_slots(RGA.DEFAULT_SCHEDULE, _utc("2026-11-06T22:00:00Z"), _utc("2026-11-09T23:59:00Z"),
                               routines=["builder"])
    out = RGA.classify_slots(slots, jobs, [], existing_reports=set())
    assert out[0]["category"] == "STARTED_NOT_COMPLETED"
    assert [s["category"] for s in out[1:]] == ["NOT_STARTED", "NOT_STARTED", "NOT_STARTED"]
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before  # 只读，不补写


def test_r03_next_run_gap_summary_identifies_gaps_and_forbids_backfill():
    slots = RGA.expected_slots(RGA.DEFAULT_SCHEDULE, _utc("2026-11-06T22:00:00Z"), _utc("2026-11-09T23:00:00Z"), routines=["builder"])
    jr = [_jr(36, "builder_paper", "2026-11-09T22:42:41+00:00")]
    out = RGA.classify_slots(slots, jr, [], existing_reports={"reports/brief_2026-11-10.md"})
    no_brief = RGA.classify_slots(slots, jr, [], existing_reports=set())
    assert no_brief[-1]["category"] == "REPORT_FAILED"  # Builder 跑了但晨报缺失 → 报告生成失败
    s = RGA.next_run_gap_summary(out)
    assert s["gap_count"] == 3 and s["auto_backfill_allowed"] is False and s["records_written"] == 0
    assert all(g["routine"] == "builder" for g in s["gaps"])
    assert any("不得自动补跑" in line for line in s["brief_lines"])


# =====================================================================================
# F. 经济日历（问题 4）
# =====================================================================================

def test_e01_calendar_without_macro_source_is_not_verified():
    cal = {"fetched_at_utc": "2026-11-09T20:07:01+00:00", "earnings": [], "macro": [],
           "us_public_holidays": [{"date": "2026-10-12", "name": "Columbus Day", "source": "nager.at"},
                                  {"date": "2026-10-12", "name": "Indigenous Peoples' Day", "source": "nager.at"},
                                  {"date": "2026-11-11", "name": "Veterans Day", "source": "nager.at"},
                                  {"date": "2026-11-26", "name": "Thanksgiving Day", "source": "nager.at"}]}
    st = ECS.assess_calendar(cal, {"timezone": "America/New_York", "missing": True}, now_utc=_utc("2026-11-10T00:00:00Z"))
    assert st["macro"]["status"] == "NOT VERIFIED" and st["earnings"]["status"] == "NOT VERIFIED"
    assert st["overall"] == "NOT VERIFIED"
    assert "2026-11-11" in st["holidays"]["non_exchange_holidays"]  # 退伍军人节 NYSE 照常开市
    assert "2026-11-26" not in st["holidays"]["non_exchange_holidays"]
    assert "2026-10-12" in st["holidays"]["duplicate_dates"]
    assert ECS.brief_may_claim_no_major_events(st) is False


def test_e02_calendar_missing_or_unreadable_is_unknown_not_empty():
    st = ECS.assess_calendar(None, None, now_utc=_utc("2026-11-10T00:00:00Z"))
    assert st["overall"] == "NOT VERIFIED" and st["macro"]["status"] == "NOT VERIFIED"
    assert ECS.brief_may_claim_no_major_events(st) is False
    # 伪造/未带来源的宏观事件不得被视为已验证
    st2 = ECS.assess_calendar({"macro": [{"date": "2026-11-13", "name": "CPI"}], "earnings": [], "us_public_holidays": []},
                              {}, now_utc=_utc("2026-11-10T00:00:00Z"))
    assert st2["macro"]["status"] == "NOT VERIFIED"
    assert st2["macro"]["events_without_provenance"] == 1


# =====================================================================================
# G. 13 项集成场景（问题 6）
# =====================================================================================

def _fake_runner(monkeypatch, tmp_path, verdicts):
    """驱动真实 shadow_runner.run_all_gated：数据门禁结果由 RG.gate 替身给出；
    一旦进入任何信号/成交路径就记录（用于证明非 OK 时绝不进入）。"""
    from paper import shadow_runner as SR
    from paper import run_gate as RG
    from paper import failstop as FS
    reached, halted, prov = [], [], []

    def fake_gate(df, market, sym, now_utc=None, evidence_dir=None):
        v = verdicts[sym]
        return {"symbol": sym, "verdict": v, "frame": (df if v == "OK" else None), "latest_complete_bar": "2026-11-09",
                "dropped_partial_bars": [], "fetch_time_utc": "x", "source": "synthetic", "run_day_type": "TRADING",
                "run_day_ny": "2026-11-10", "waiting_reason": "synthetic"}
    monkeypatch.setattr(RG, "gate", fake_gate)
    monkeypatch.setattr(RG, "capture_incident", lambda *a, **k: "incident")
    monkeypatch.setattr(FS, "halt", lambda vid, why, ev=None: halted.append((vid, why)))
    monkeypatch.setattr(FS, "is_halted", lambda vid: False)
    monkeypatch.setattr(FS, "status", lambda vid: {"reason": "x"})
    monkeypatch.setattr(FS, "record_provenance", lambda *a, **k: prov.append(a))
    monkeypatch.setattr(FS, "provenance", lambda *a, **k: {"git_commit": "test"})
    monkeypatch.setattr(SR, "_ledger_tip", lambda vid, kind: "tip")
    monkeypatch.setattr(SR, "_lock_hash", lambda vid, kind: "lock")
    monkeypatch.setattr(SR, "_line1_update", lambda *a, **k: reached.append("line1") or [])
    monkeypatch.setattr(SR, "run_challengers_full_one", lambda *a, **k: reached.append("challenger") or {"status": "ACTIVE", "processed_bars": []})
    monkeypatch.setattr(SR.RS, "update", lambda *a, **k: reached.append("risk1") or {"status": "ACTIVE", "processed_bars": []})
    import paper.forward_ledger as FL
    monkeypatch.setattr(FL, "verify_frozen_lock", lambda: {"ok": True})
    monkeypatch.setattr(FL, "verify_chain", lambda: {"tip_hash": "t"})

    class FakeRun:
        run_id, run_type, schedule_version = "test-x", "test", "sched_test"
        dir = tmp_path; log_path = tmp_path / "run.log"; refetch = {}
        records = []
        class log:  # noqa: N801
            info = staticmethod(lambda *a, **k: None); error = staticmethod(lambda *a, **k: None)
        def record(self, **kw):
            self.records.append(kw); return kw
    run = FakeRun(); run.records = []
    out = SR.run_all_gated(run, _us_df(US_SESS), _us_df(US_SESS), None, "codehash")
    return out, reached, halted, run.records


def test_i00_positive_control_ok_reaches_signal_path(monkeypatch, tmp_path):
    """对照：数据 OK 时替身信号路径确实被调用 → 证明下列“未调用”断言有检测力。"""
    out, reached, halted, recs = _fake_runner(monkeypatch, tmp_path, {"NVDA": "OK", "SPY": "OK"})
    assert len(reached) == 10 and not halted


@pytest.mark.parametrize("nv,sp,expect", [
    ("WAITING_DATA", "OK", "WAITING_DATA"),     # 11 Builder 等待数据
    ("OK", "WAITING_DATA", "WAITING_DATA"),
    ("DATA_ERROR", "OK", "HALTED"),             # 12 数据错误停止信号生成
    ("STALE", "OK", "HALTED"),                  # 6 旧缓存 → STALE
    ("DATA_ERROR", "WAITING_DATA", "HALTED"),   # 10 多个问题同时出现：最坏者胜
])
def test_i11_i12_non_ok_never_reaches_signal_order_fill(monkeypatch, tmp_path, nv, sp, expect):
    from paper.shadow_runner import VERSION_MAP
    v = {"NVDA": nv, "SPY": sp}
    out, reached, halted, recs = _fake_runner(monkeypatch, tmp_path, v)
    clean_versions = [n for n, (_f, _r, syms) in VERSION_MAP.items() if all(v[s] == "OK" for s in syms)]
    # 信号/成交路径只被“所有依赖符号均 OK”的版本调用（每版本 full + 1% 两本账）
    assert len(reached) == 2 * len(clean_versions)
    for k, res in out["versions"].items():
        name = k.split("|")[0]
        if name in clean_versions:
            continue
        assert res == expect or res in ("WAITING_DATA", "HALTED"), (k, res)
        worst = max((v[s] for s in VERSION_MAP[name][2]), key={"OK": 0, "WAITING_DATA": 1, "STALE": 2, "DATA_ERROR": 3}.get)
        assert res == ("WAITING_DATA" if worst == "WAITING_DATA" else "HALTED"), (k, res)
    if expect == "HALTED":
        assert halted, "DATA_ERROR/STALE must halt affected ledgers"
    else:
        assert not halted


def _cg_root(tmp_path, last_day="2026-11-03"):
    """最小合成账本根：只含 continuity_gate.last_processed_day 读取的 bar_close_state。"""
    vm = {"NVDA_base": ("fwd_NVDA_full", "fwd_NVDA_risk1", ["NVDA"]), "SPY_trend": ("fwd_SPY_full", "fwd_SPY_risk1", ["SPY"])}
    for full, r1, _s in vm.values():
        for base, vid in (("reports/phase3c/challengers", full), ("reports/phase3d/risk1", r1)):
            p = tmp_path / base / vid / "chain.jsonl"; p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"type": "bar_close_state", "state": {"last_bar": last_day}}) + "\n")
    return vm


def _cg_eval(tmp_path, nasdaq_days, yf_days=None, fetch="2026-11-10T04:00:00+00:00", now="2026-11-10T04:30:00+00:00", raise_nasdaq=False):
    sys.path.insert(0, str(ROOT / "scripts"))
    import continuity_gate as CG
    vm = _cg_root(tmp_path)
    yfd = _us_df(yf_days or US_SESS)
    nq = {d: {"open": float(yfd.loc[pd.Timestamp(d), "Open"]), "close": float(yfd.loc[pd.Timestamp(d), "Close"])}
          for d in nasdaq_days if pd.Timestamp(d) in yfd.index}

    def fetcher(s, a, b):
        if raise_nasdaq:
            raise RuntimeError("HTTP 503 Service Unavailable")
        return nq
    return CG.evaluate(tmp_path, vm, [], {"NVDA": yfd, "SPY": yfd}, _utc(now), fetcher, None,
                       {"NVDA": fetch, "SPY": fetch}, 0.001)


def _integrated(res, now):
    """把 CG_v1 结果与本分支新增分类合并成单一数据状态与 Builder 决策。"""
    return DG.integrate_cg_result(res, request_utc=_utc(now), hold_state="NONE")


def test_i01_nasdaq_middle_day_missing(tmp_path):
    res = _cg_eval(tmp_path, [d for d in US_SESS if d != "2026-11-05"])
    integ = _integrated(res, "2026-11-10T04:30:00+00:00")
    assert integ["verdict"] == "DATA_ERROR" and integ["signals_allowed"] is False
    assert all(not v["pass"] for v in res["ledgers"].values())


def test_i02_nasdaq_latest_day_missing_real_timing(tmp_path):
    res = _cg_eval(tmp_path, US_SESS[:-1], fetch="2026-11-09T22:42:42+00:00", now="2026-11-09T22:42:43+00:00")
    integ = _integrated(res, "2026-11-09T22:42:43+00:00")
    assert integ["verdict"] == "WAITING_DATA" and integ["nasdaq"]["NVDA"]["per_day"]["2026-11-09"] == "PUBLISH_PENDING"
    assert integ["signals_allowed"] is False and integ["orders_allowed"] is False and integ["fills_allowed"] is False


def test_i03_sources_time_inconsistent(tmp_path):
    # yfinance 停在 11-06（抓取时间也早于 11-09 收盘 + 60min），Nasdaq 已有 11-09
    res = _cg_eval(tmp_path, US_SESS, yf_days=US_SESS[:-1], fetch="2026-11-09T20:06:52+00:00")
    integ = _integrated(res, "2026-11-10T04:30:00+00:00")
    assert integ["verdict"] != "OK" and integ["signals_allowed"] is False


def test_i04_crypto_unclosed_bar_blocks_signal_use():
    df = _crypto_df(_days("2026-11-01", 9))
    r = CC.filter_closed_bars(df, "crypto", fetch_started_utc=_utc("2026-11-09T20:06:56Z"))
    assert pd.Timestamp("2026-11-09") not in r["frame"].index
    assert DG.signal_frame(r) is r["frame"]
    late = CC.filter_closed_bars(df.iloc[:-2], "crypto", fetch_started_utc=_utc("2026-11-10T06:00:00Z"))
    assert DG.signal_frame(late) is None


def test_i05_source_request_failure(tmp_path):
    res = _cg_eval(tmp_path, US_SESS, raise_nasdaq=True)
    integ = _integrated(res, "2026-11-10T04:30:00+00:00")
    assert integ["verdict"] in ("WAITING_DATA", "DATA_ERROR") and integ["signals_allowed"] is False


def test_i06_source_returns_old_cache():
    prev = {"latest_data_date": "2026-11-06", "sha256": "d3897b42", "response_utc": "2026-11-09T22:42:43Z"}
    r = DG.detect_stale_cache(prev, dict(prev, response_utc="2026-11-10T04:00:00Z"), expected_session="2026-11-09")
    assert r["verdict"] == "STALE" and not DG.signals_allowed(r["verdict"])


def test_i07_timestamp_anomaly(tmp_path):
    res = _cg_eval(tmp_path, US_SESS, fetch="2026-11-12T00:00:00+00:00")  # fetch time in the future
    integ = DG.integrate_cg_result(res, request_utc=_utc("2026-11-10T04:30:00Z"), hold_state="NONE",
                                   meta={"NVDA": {"fetch_time_utc": "2026-11-12T00:00:00+00:00", "market_time_end": "2026-11-09"}})
    assert integ["verdict"] == "DATA_ERROR" and integ["signals_allowed"] is False


def test_i08_i09_file_replaced_hash_mismatch(tmp_path):
    res = _cg_eval(tmp_path, US_SESS)
    p = tmp_path / "SPY.csv"; p.write_bytes(b"Date,Open\n2026-11-09,1\n")
    integ = DG.integrate_cg_result(res, request_utc=_utc("2026-11-10T04:30:00Z"), hold_state="NONE",
                                   files={"SPY": (p, {"extra": {"payload_sha256": "0" * 64}})})
    assert integ["verdict"] == "DATA_ERROR" and integ["signals_allowed"] is False
    assert any("SPY" in r and "mismatch" in r for r in integ["reasons"])


def test_i10_multiple_problems_reported_together(tmp_path):
    res = _cg_eval(tmp_path, [d for d in US_SESS if d not in ("2026-11-05", "2026-11-09")])
    p = tmp_path / "SPY.csv"; p.write_bytes(b"x")
    integ = DG.integrate_cg_result(res, request_utc=_utc("2026-11-10T04:30:00Z"), hold_state="HOLD",
                                   files={"SPY": (p, {"extra": {"payload_sha256": "0" * 64}})})
    assert integ["verdict"] == "DATA_ERROR"
    joined = " | ".join(integ["reasons"])
    assert "INTERMEDIATE_GAP" in joined and "mismatch" in joined and "HOLD" in joined


def test_i10b_all_ok_but_hold_still_blocks(tmp_path):
    res = _cg_eval(tmp_path, US_SESS)
    integ = DG.integrate_cg_result(res, request_utc=_utc("2026-11-10T04:30:00Z"), hold_state="HOLD")
    assert integ["data_verdict"] == "OK"
    assert integ["signals_allowed"] is False and integ["fills_allowed"] is False


def test_i13_brief_consistent_with_run_and_flags_intraday_close_claims():
    run = json.loads((ROOT / "tests" / "fixtures_morning1110" / "post_run_operator_record_c72ed7.json").read_text())
    bars = {"MSFT": {"date": "2026-11-09", "fetch_started_utc": "2026-11-09T20:06:52+00:00", "market": "us"},
            "QQQ": {"date": "2026-11-09", "fetch_started_utc": "2026-11-09T20:06:52+00:00", "market": "us"},
            "NVDA": {"date": "2026-11-09", "fetch_started_utc": "2026-11-09T22:42:42.353881+00:00", "market": "us"},
            "SPY": {"date": "2026-11-09", "fetch_started_utc": "2026-11-09T22:42:42.532163+00:00", "market": "us"},
            "BTC": {"date": "2026-11-09", "fetch_started_utc": "2026-11-09T20:06:55+00:00", "market": "crypto"}}
    good = {"outcome": "WAITING_DATA", "fills": 0, "hold_state": "HOLD", "blocked_versions": ["A", "B", "C", "NVDA_base", "SPY_trend"],
            "closes": {"NVDA": {"date": "2026-11-09", "value": 178.67}, "SPY": {"date": "2026-11-09", "value": 752.69}},
            "nasdaq_latest": {"NVDA": "2026-11-06", "SPY": "2026-11-06"}}
    assert BC.check_brief(good, run, bars)["consistent"] is True
    bad = json.loads(json.dumps(good))
    bad["closes"].update({"MSFT": {"date": "2026-11-09", "value": 547.31}, "QQQ": {"date": "2026-11-09", "value": 679.23},
                          "BTC": {"date": "2026-11-09", "value": 74885.32}})
    bad["nasdaq_latest"]["NVDA"] = "2026-11-02"  # 晨报误用静态快照日期
    r = BC.check_brief(bad, run, bars)
    assert r["consistent"] is False
    probs = " | ".join(r["problems"])
    assert "MSFT" in probs and "QQQ" in probs and "BTC" in probs and "intraday" in probs
    assert "NVDA" in probs and "2026-11-02" in probs
    wrong_outcome = dict(good, outcome="SUCCESS", fills=3)
    r2 = BC.check_brief(wrong_outcome, run, bars)
    assert r2["consistent"] is False and any("outcome" in p for p in r2["problems"]) and any("fills" in p for p in r2["problems"])


# =====================================================================================
# H. 守护：已登记的门禁代码未被修改；DSR 门槛未降低
# =====================================================================================

def test_h01_registered_gate_files_unchanged_from_baseline():
    for f in ("scripts/continuity_gate.py", "scripts/run_builder_gated.py", "src/paper/sched_data.py", "src/paper/run_gate.py",
              "src/paper/shadow_runner.py"):
        base = subprocess.run(["git", "show", f"9a4cb1d:{f}"], cwd=ROOT, capture_output=True, check=True).stdout
        assert (ROOT / f).read_bytes() == base, f


def test_h02_dsr_threshold_not_lowered():
    src = (ROOT / "scripts" / "nightly_quant_audit.py").read_text()
    assert '"min_dsr": 0.95,' in src
    assert 'dsr["dsr"] >= GATES["min_dsr"]' in src


# =====================================================================================
# I. 接线：采集器 / 夜间审计 / Scout / 晨报 实际使用 CC_v1
# =====================================================================================

def _iso_seq(monkeypatch, module, seq):
    it = iter(seq)
    monkeypatch.setattr(module, "utc_now_iso", lambda: next(it))


def test_w01_crypto_collector_records_fetch_start_and_annotates_without_dropping(tmp_path, monkeypatch):
    from collectors import crypto_daily as CD
    from common import atomic_io
    from common.paths import PATHS
    for k in ("data_raw_crypto", "data_processed_crypto", "data_metadata"):
        d = tmp_path / k; d.mkdir(); monkeypatch.setitem(PATHS, k, d)
    monkeypatch.setattr(atomic_io, "LOCK_DIR", tmp_path / "locks")
    monkeypatch.setattr(atomic_io, "ARCHIVE", tmp_path / "archive")
    monkeypatch.setattr(atomic_io, "DESK_ROOT", tmp_path)
    import common.metadata as MD
    monkeypatch.setattr(MD, "PATHS", PATHS, raising=False)
    df = _crypto_df(_days("2026-11-01", 6)).drop(columns=["Symbol"])  # ..11-06
    monkeypatch.setattr(CD, "fetch_binance_klines", lambda *a, **k: df.copy())
    monkeypatch.setattr(CD, "fetch_binance_funding", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no funding in test")))
    monkeypatch.setattr(CD, "fetch_okx_funding", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no funding in test")))
    # bars requested 08:06:11Z; metadata written later (after funding attempts) at 08:06:20Z
    _iso_seq(monkeypatch, CD, ["2026-11-06T08:06:11+00:00", "2026-11-06T08:06:20+00:00", "2026-11-06T08:06:21+00:00"])
    CD.collect_symbol("BTC", "BTCUSDT")
    meta = json.loads((PATHS["data_metadata"] / "crypto_BTC_1d.json").read_text())
    assert meta["extra"]["bars_fetch_started_utc"] == "2026-11-06T08:06:11+00:00"
    assert [x["date"] for x in meta["extra"]["closure"]["rejected"]] == ["2026-11-06"]
    assert meta["extra"]["closure"]["data_complete_through"] == "2026-11-05"
    raw = pd.read_csv(PATHS["data_raw_crypto"] / "BTC_1d.csv")
    assert raw["Date"].iloc[-1].startswith("2026-11-06")  # 原始证据按接收保存，未静默删除


def test_w02_nightly_closed_bars_uses_fetch_time_and_stops_on_error():
    sys.path.insert(0, str(ROOT / "scripts"))
    import importlib
    NQA = importlib.import_module("nightly_quant_audit")
    df = _crypto_df(_days("2026-10-28", 10)).drop(columns=["Symbol"])  # ..11-06
    meta = {"fetch_time_utc": "2026-11-06T08:06:20+00:00"}  # 真实 11-06 元数据形态（旧格式）
    kept, dropped, info = NQA.closed_bars(df, "crypto", _utc("2026-11-09T19:00:49Z"), meta)
    assert "2026-11-06" in dropped and pd.Timestamp("2026-11-06") not in kept.index
    assert info["fetch_basis"] == "legacy_meta_fetch_time_utc"
    with pytest.raises(RuntimeError):
        NQA.closed_bars(pd.concat([df, df.iloc[[-2]]]).sort_index(), "crypto", _utc("2026-11-09T19:00:49Z"), meta)
    with pytest.raises(RuntimeError):
        NQA.closed_bars(df, "crypto", _utc("2026-11-09T19:00:49Z"), {})  # 无抓取时间 → 无法证明收盘 → 停止


def test_w03_scout_volume_anomaly_ignores_unclosed_bar(tmp_path):
    from jobs import scout as SC
    days = _days("2026-10-01", 37)  # ..11-06
    df = _crypto_df(days, vol=10000.0)
    df.loc[pd.Timestamp("2026-11-06"), "Volume"] = 50000.0  # 正在形成的 K 线（假设量异常）
    p = tmp_path / "BTC_1d.csv"; df.to_csv(p, index_label="Date")
    meta = {"extra": {"bars_fetch_started_utc": "2026-11-06T08:06:11+00:00"}}
    # review2：_volume_anomaly 默认按真实时钟判断过期，这里显式给出与抓取同时的消费时刻
    assert SC._volume_anomaly("crypto", "BTC", p, meta, now_utc=_utc("2026-11-06T08:10:00Z")) is None
    closed_meta = {"extra": {"bars_fetch_started_utc": "2026-11-07T00:05:00+00:00"}}
    a = SC._volume_anomaly("crypto", "BTC", p, closed_meta, now_utc=_utc("2026-11-07T00:10:00Z"))
    assert a and a["category"] == "volume_anomaly" and "2026-11-06" in a["title"]
    bad = SC._volume_anomaly("crypto", "BTC", p, {})
    assert bad["category"] == "data_quality"


def test_w04_brief_data_status_shows_closed_through_not_raw_last_row(tmp_path, monkeypatch):
    from common.paths import PATHS
    from paper import morning_data_status as MDS
    for k in ("data_raw_us", "data_raw_crypto", "data_metadata", "data_raw_calendar"):
        d = tmp_path / k; d.mkdir(); monkeypatch.setitem(PATHS, k, d)
    _us_df(US_SESS).to_csv(PATHS["data_raw_us"] / "MSFT_1d.csv", index_label="Date")
    (PATHS["data_metadata"] / "us_MSFT_1d.json").write_text(json.dumps({"fetch_time_utc": "2026-11-09T20:06:52+00:00"}))
    cfg = {"markets": {"us": {"symbols": ["MSFT"]}, "crypto": {"symbols": []}}}
    lines = MDS.data_status_lines(cfg, now_utc=_utc("2026-11-09T23:10:00Z"), job_runs=[])
    msft = next(l for l in lines if "us/MSFT" in l)
    assert "已收盘至 2026-11-06" in msft and "2026-11-09" in msft and "not_closed_at_fetch" in msft
    assert any("不得声明" in l for l in lines)
    assert any("例行任务缺口" in l for l in lines)
