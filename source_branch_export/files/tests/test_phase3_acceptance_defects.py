"""Phase 3 engineering acceptance (independent audit of review3 tip 3a079d7): defects found by the audit.

Each test demonstrates one defect found in the review3 code. Tests without a marker were RED on 3a079d7 and are fixed on
sprint/morning-20261110-phase3-acceptance (see reports/phase3/). Tests marked xfail(strict=True) are defects that are NOT
fixed here (outside review3 scope or need the user's approval); strict=True makes the suite fail the moment one of them
starts passing, so the marker cannot hide a silent change. Run with --runxfail to see them fail.
Synthetic data in tmp directories only; never touches the formal desk.sqlite, ledgers or the HOLD registry.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_morning1110_review3 as R3  # noqa: E402  (production-entry helpers of the review3 suite)
from test_morning1110_review2 import brief_env  # noqa: E402,F401


# ------------------------------------------------------------------ P1-T free-text prices (fail-open cases)
def _st(tmp_path, monkeypatch, prose):
    c, *_ = R3._status_of(tmp_path, monkeypatch, prose)
    return c


def test_a01_integer_close_with_date_not_consistent(tmp_path, monkeypatch):
    """DEF-T1: '收盘 2026-11-09 = 999' (integer, no currency marker) was ignored → CONSISTENT. Verified close is 752.69."""
    c = _st(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = 999。\n")
    assert c["status"] == "INCONSISTENT", c


def test_a02_integer_crypto_close_not_consistent(tmp_path, monkeypatch):
    """DEF-T1: crypto prices are often written as integers ('BTC 收盘 2026-11-08 = 104523')."""
    c = _st(tmp_path, monkeypatch, "- BTC 收盘 2026-11-08 = 104523。\n")
    assert c["status"] == "INCONSISTENT", c


def test_a03_lowercase_symbol_price_not_consistent(tmp_path, monkeypatch):
    """DEF-T2: symbol matching was case-sensitive; 'spy 最新价 999.99' was ignored → CONSISTENT."""
    c = _st(tmp_path, monkeypatch, "- spy 最新价 999.99。\n")
    assert c["status"] != "CONSISTENT", c


def test_a04_trading_pair_symbol_price_not_consistent(tmp_path, monkeypatch):
    """DEF-T2: 'BTCUSDT' / 'ETH-USD' were not recognised as BTC / ETH → price ignored → CONSISTENT."""
    c = _st(tmp_path, monkeypatch, "- BTCUSDT 最新价 104523.50。\n")
    assert c["status"] != "CONSISTENT", c
    (tmp_path / "b").mkdir()
    c2 = _st(tmp_path / "b", monkeypatch, "- ETH-USD 收盘 2026-11-08 = 1.23。\n")
    assert c2["status"] == "INCONSISTENT", c2


def test_a05_fullwidth_digits_not_consistent(tmp_path, monkeypatch):
    """DEF-T3: full-width digits '９９９．９９' were not parsed → CONSISTENT."""
    c = _st(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = ９９９．９９。\n")
    assert c["status"] == "INCONSISTENT", c


def test_a06_unrecognised_asset_with_price_word_not_verified(tmp_path, monkeypatch):
    """DEF-T4: a line with no recognised symbol was only checked when it contained a close word; '最新价/报价/价格'
    lines ('标普500 最新价 999.99', '纳指ETF 今日报价 999.99') passed silently → CONSISTENT."""
    c = _st(tmp_path, monkeypatch, "- 标普500 最新价 999.99。\n")
    assert c["status"] == "NOT_VERIFIED", c
    (tmp_path / "b").mkdir()
    c2 = _st(tmp_path / "b", monkeypatch, "- 纳指ETF 今日报价 999.99。\n")
    assert c2["status"] == "NOT_VERIFIED", c2


def test_a07_controls_still_consistent(tmp_path, monkeypatch):
    """Positive controls: the fix must not flag correct prices, counts or statistics."""
    c = _st(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = 752.69；us_trend_sma_20_50@SPY：夏普 0.74，DSR 0.537，12 个回合，交易 15 笔。\n")
    assert c["status"] == "CONSISTENT", c
    (tmp_path / "b").mkdir()
    c2 = _st(tmp_path / "b", monkeypatch, "- spy 收盘 2026-11-09 = 752.69。\n")
    assert c2["status"] == "CONSISTENT", c2


def test_a08_trading_pair_wrong_close_is_inconsistent(tmp_path, monkeypatch):
    """Mutation gap P04: 'BTCUSDT' must bind to BTC, so a wrong close for a known date is a conflict (not only NOT_VERIFIED)."""
    c = _st(tmp_path, monkeypatch, "- BTCUSDT 收盘 2026-11-08 = 104523.50。\n")
    assert c["status"] == "INCONSISTENT", c


def test_a09_fullwidth_symbol_letters_bind(tmp_path, monkeypatch):
    """Mutation gap P05: full-width letters 'ＳＰＹ' are SPY after NFKC; wrong close → conflict."""
    c = _st(tmp_path, monkeypatch, "- ＳＰＹ 收盘 2026-11-09 = 999.99。\n")
    assert c["status"] == "INCONSISTENT", c


def test_a10_integer_on_line_without_symbol_not_verified(tmp_path, monkeypatch):
    """Mutation gap P02: an integer close on a line with no recognised symbol must be NOT_VERIFIED."""
    c = _st(tmp_path, monkeypatch, "- 标普500 收盘 = 6800。\n")
    assert c["status"] == "NOT_VERIFIED", c


def test_a11_integer_statistics_and_counts_after_equals_are_not_prices(tmp_path, monkeypatch):
    """Mutation gaps P07/P08: '胜率 = 55' (statistic) and '成交 = 15 笔' (count) are not price statements."""
    c = _st(tmp_path, monkeypatch, "- us_trend_sma_20_50@SPY：胜率 = 55，成交 = 15 笔。\n")
    assert c["status"] == "CONSISTENT", c


def test_a12_integer_close_followed_by_punctuation_not_consistent(tmp_path, monkeypatch):
    """Found while closing P07: an integer followed by a comma / full-width comma ('= 999，') was excluded as if it were
    a thousands separator → CONSISTENT. Only ',ddd' / '.d' continue a number."""
    c = _st(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = 999，随后回落。\n")
    assert c["status"] == "INCONSISTENT", c


# ------------------------------------------------------------------ P1-F order / fill consistency
def _rr(tmp_path, **kw):
    return R3._rr(tmp_path, **kw)


def test_f01_filled_status_without_fill_events_is_conflict(tmp_path):
    """DEF-F1: order status FILLED but the run's fill-event source has no event for it → was fills=0 'proven'."""
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "FILLED"}], fill_events=[])
    assert rr["problems"] and "fills" not in rr["outcome"], rr


def test_f02_overfill_is_conflict(tmp_path):
    """DEF-F2: fill events total 15 for an order of 10 → was counted as a normal full fill."""
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "FILLED"}],
             fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": 15}])
    assert rr["problems"] and "fills" not in rr["outcome"], rr


def test_f03_non_positive_fill_qty_is_conflict(tmp_path):
    """DEF-F3: negative / zero fill quantities were accepted (filled_qty could go negative)."""
    for i, q in enumerate((-4, 0)):
        rr = _rr(tmp_path / str(i), orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "PARTIALLY_FILLED"}],
                 fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": q}])
        assert rr["problems"] and "fills" not in rr["outcome"], (q, rr)


def test_f04_duplicate_order_id_is_conflict(tmp_path):
    """DEF-F4: two order records with the same order_id were silently merged."""
    rr = _rr(tmp_path, orders_placed=2, orders=[{"order_id": "o1", "qty": 10, "status": "SUBMITTED"},
                                                 {"order_id": "o1", "qty": 10, "status": "SUBMITTED"}], fill_events=[])
    assert rr["problems"] and "fills" not in rr["outcome"], rr


def test_f05_order_without_id_not_verified(tmp_path):
    """DEF-F4: an order record without order_id cannot be matched to fill events → must not be 'proven'."""
    rr = _rr(tmp_path, orders_placed=1, orders=[{"qty": 10, "status": "SUBMITTED"}], fill_events=[])
    assert rr["not_verified"] and "fills" not in rr["outcome"], rr


def test_f06_status_lags_fill_events_not_verified(tmp_path):
    """DEF-F1: SUBMITTED / CANCELLED order whose fill events already fill it completely: status and events disagree.
    The audit does not decide which one is right (lifecycle unchanged) → NOT_VERIFIED, never 'proven'."""
    for i, st in enumerate(("SUBMITTED", "CANCELLED")):
        rr = _rr(tmp_path / str(i), orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": st}],
                 fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": 10}])
        assert (rr["not_verified"] or rr["problems"]) and "fills" not in rr["outcome"], (st, rr)


def test_f07_controls_partial_then_cancel_and_normal_fills_verified(tmp_path):
    """Positive controls: partial fill then cancel of the remainder, and a normal full fill, stay verified."""
    rr = _rr(tmp_path / "a", orders_placed=2, orders=[{"order_id": "o1", "qty": 10, "status": "CANCELLED"},
                                                       {"order_id": "o2", "qty": 5, "status": "FILLED"}],
             fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": 4}, {"fill_event_id": "e2", "order_id": "o2", "qty": 5}])
    assert not rr["problems"] and not rr["not_verified"] and rr["outcome"]["fills"] == 2, rr
    fs = rr["outcome"]["fill_stats"]
    assert fs["filled_qty"] == 9 and fs["cancelled_orders"] == 1 and fs["fully_filled_orders"] == 1 and fs["partially_filled_orders"] == 1


def test_f09_events_without_id_do_not_produce_a_false_conflict(tmp_path):
    """Mutation gap P15: when a fill event lacks fill_event_id the event set is not judgeable; a FILLED order then stays
    NOT_VERIFIED and must not be reported as a status/fill conflict."""
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "FILLED"}],
             fill_events=[{"order_id": "o1", "qty": 10}])
    assert not rr["problems"] and rr["not_verified"] and "fills" not in rr["outcome"], rr


def test_f08_brief_reports_fill_quantity_separately(brief_env, monkeypatch):
    """DEF-F5: the brief showed order count / fill-event count but not the filled quantity, so 'number of fills' and
    'quantity filled' could not be told apart by a reader. The run-facts line must show filled quantity explicitly."""
    e = brief_env
    R3._mb_setup(e)
    text, row = e.run()
    assert "成交数量" in text, text[:2000]


# ------------------------------------------------------------------ P0-A save_brief loads checker code from --root
def test_r01_save_brief_checker_code_not_taken_from_root(tmp_path):
    """DEF-A1: save_brief put <--root>/src first on sys.path, so a data root could ship its own brief_facts /
    candle_closure (e.g. one that ignores the real clock) and get CONSISTENT. The checker must come from the
    script's own repository; --root selects data only."""
    root = R3._save_root(tmp_path)
    (root / "src").unlink()
    shutil.copytree(ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    bf = root / "src/paper/brief_facts.py"
    bf.write_text(bf.read_text() + "\n\ndef verify_and_mark(text, *, run_record, statuses):\n"
                  "    return text, {'status': 'CONSISTENT', 'problems': [], 'not_verified': [], 'warnings': []}\n")
    p = R3._subprocess_save(root, "# 研究晨报\n- SPY 收盘 2026-11-09 = 999.99。\n", tmp_path)   # no facts block, wrong price
    assert p.returncode == 0, p.stderr
    rec = json.loads(p.stdout.strip().splitlines()[-1])
    assert rec["consistency"]["status"] != "CONSISTENT", rec


# ------------------------------------------------------------------ NOT fixed here (strict xfail = documented, cannot hide)
@pytest.mark.xfail(strict=True, reason="DEF-B1 (open, BLOCKED: downstream CLI contract change needs approval): "
                                       "brief_lookup.py reports 通过/exit 0 for an INCONSISTENT brief (checks sha256 only)")
def test_x01_brief_lookup_ignores_consistency_status(tmp_path, monkeypatch):
    c, saved, body, root = R3._status_of(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = 760.00（CC_v1=OK）。\n")
    assert c["status"] == "INCONSISTENT"
    p = subprocess.run([sys.executable, str(ROOT / "scripts/brief_lookup.py"), "--root", str(root), "--run-id", R3.RUN_ID],
                       capture_output=True, text=True)
    out = json.loads(p.stdout)
    assert p.returncode != 0 and out.get("status") != "通过", out


@pytest.mark.xfail(strict=True, reason="DEF-H1 (open, known R3-3, BLOCKED: needs an external anchor written by the "
                                       "HOLD writer): removing the last HOLD record leaves a valid shorter chain")
def test_x02_hold_tail_truncation_detected(tmp_path):
    import paper.brief_facts as BF
    p = R3._hold_chain(tmp_path / "h.jsonl", n=3); r = R3._rows(p); R3._rewrite(p, r[:-1])
    assert BF.current_hold_state(p) is None


@pytest.mark.xfail(strict=True, reason="DEF-H2 (open, BLOCKED: same root cause as DEF-H1): the chain has no key or "
                                       "anchor, so a completely regenerated registry with another state verifies")
def test_x03_hold_registry_regenerated_from_scratch_detected(tmp_path):
    import paper.brief_facts as BF
    p = R3._hold_chain(tmp_path / "h.jsonl", n=2)
    p.unlink()
    from paper import failstop as FS
    FS.chain_append(p, {"type": "hold", "state": "TEST_STATE_CHANGED", "by": "TEST FIXTURE (tmp)"})
    assert BF.current_hold_state(p) is None
