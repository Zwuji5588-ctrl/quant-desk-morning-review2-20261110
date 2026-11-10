"""morning-20261110 review 2 — tests added after mutation round 1 (survivors R15, R25, R26).
R02 (Scout uses accepted_frame instead of frame) is an equivalent mutant: frame is set only when verdict == OK,
and then frame is accepted_frame; the guard above makes them indistinguishable."""
from __future__ import annotations

from test_morning1110_review2 import (  # noqa: F401  (fixture re-export)
    CR_SYMS, _lines_with, _write_market, _write_run, brief_env)


def test_m01_nasdaq_body_line_uses_raw_response_not_metadata(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-08")
    _write_run(e.reports, meta_latest="2026-11-09")  # metadata claims 11-09; raw body only has through 11-06
    text, _ = e.run()
    body = [l for l in text.splitlines() if l.startswith("- Nasdaq NVDA 最新数据日期")]
    assert body and "2026-11-06" in body[0] and "2026-11-09" not in body[0]


def test_m02_data_status_section_never_calls_waiting_value_a_close(brief_env):
    e = brief_env
    _write_market(e.data_root, us_fetch={"MSFT": "2026-11-09T20:06:52+00:00"}, cr_last="2026-11-08")
    _write_run(e.reports)
    text, _ = e.run()
    sec = [l for l in text.splitlines() if l.startswith("- us/MSFT: WAITING_DATA")]
    assert sec and "收盘价" not in sec[0] and "历史参考值" in sec[0]
    ok = [l for l in text.splitlines() if l.startswith("- us/SPY: OK")]
    assert ok and "收盘价" in ok[0]  # positive control


def test_m03_data_status_section_uses_brief_time_not_wall_clock(brief_env):
    e = brief_env
    _write_market(e.data_root, cr_last="2026-11-06", cr_fetch={s: "2026-11-06T08:06:14+00:00" for s in CR_SYMS})
    _write_run(e.reports)
    text, _ = e.run()
    sec = [l for l in text.splitlines() if l.startswith("- crypto/BTC: WAITING_DATA")]
    assert sec and "at 2026-11-09T23:13:19" in sec[0]
