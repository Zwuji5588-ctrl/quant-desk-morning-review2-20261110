"""morning-20261110 第三轮专项加固（ChatGPT 独立审计 review3 发现）。

P0-A save_brief：删除 --now；生产入口只用真实当前 UTC；无参数/环境变量/配置回拨；测试经 monkeypatch 注入时钟。
P0-B verify_brief_text：warnings 计入最终状态（INCONSISTENT / NOT_VERIFIED / CONSISTENT）；
     morning_brief 仅 CONSISTENT 记 ok；save_brief registry 状态与核验一致。
P1-T 代理自由文本价格核验：可见正文中每个可识别价格声明须绑定 CC_v1 已验证的价格/日期/状态。
P1-H HOLD 哈希链：复用 failstop.chain_verify；任何失败 → NOT_VERIFIED；只读。
P1-F 订单与成交统计分离：orders_placed ≠ fills；成交以 fill_event_id 成交事件为据；无法证明 → NOT_VERIFIED。
全部使用合成数据与 tmp 目录；不读写正式 desk.sqlite / 账本 / HOLD。所有核心用例经生产入口
（scripts/save_brief.py 子进程或 main()、jobs.morning_brief.main()、brief_facts.run_record_from_artifacts）。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_morning1110_review2 as R2  # noqa: E402  (synthetic market / run helpers)
from test_morning1110_review2 import brief_env  # noqa: E402,F401  (fixture: morning_brief.main on tmp paths)

UTC = timezone.utc
RUN_ID = R2.RUN_ID
NOW_BRIEF = R2.NOW_BRIEF                 # 2026-11-09T23:13:19Z
PAST_NOW = "2026-10-31T01:00:00Z"        # data below is fresh at this time, stale at the real clock
BLOCKED = ["A", "B", "C", "NVDA_base", "SPY_trend"]


def _utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ HOLD registry (authoritative chain format)
def _hold_chain(path: Path, n=3):
    from paper import failstop as FS
    if path.exists():
        path.unlink()
    for i in range(n):
        FS.chain_append(path, {"type": "hold", "state": "HOLD", "by": "TEST FIXTURE (tmp)", "note": f"hold record {i}"})
    return path


def _rewrite(path: Path, rows: list):
    path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))


def _rows(path: Path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


# ------------------------------------------------------------------ save_brief harness
def _save_root(tmp_path, *, fresh_past=False):
    root = tmp_path / "desk"
    (root / "reports").mkdir(parents=True)
    (root / "src").symlink_to(ROOT / "src")
    (root / "config").symlink_to(ROOT / "config")
    if fresh_past:
        _write_market_past(root / "data")
        R2._write_run(root / "reports", nasdaq_dates=R2._xnys("2026-10-26", "2026-10-30"))
    else:
        R2._write_market(root / "data", us_fetch={"MSFT": "2026-11-09T20:06:52+00:00", "QQQ": "2026-11-09T20:06:52+00:00"},
                         cr_fetch={s: "2026-11-09T20:06:55+00:00" for s in R2.CR_SYMS})
        R2._write_run(root / "reports")
    _hold_chain(root / "reports/phase3k/hold_registry.jsonl")
    return root


def _write_market_past(data_root: Path):
    """All bars end 2026-10-30, fetched after close: OK at PAST_NOW, WAITING_DATA (stale_vs_now) at the real clock."""
    for sub in ("raw/us", "raw/crypto", "metadata", "raw/calendar"):
        (data_root / sub).mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(R2.US_SYMS):
        f = R2._frame(R2._xnys("2026-08-03", "2026-10-30"), base=500, seed=i + 1)
        f.to_csv(data_root / "raw/us" / f"{s}_1d.csv", index_label="Date")
        (data_root / "metadata" / f"us_{s}_1d.json").write_text(json.dumps(R2._meta("2026-10-30T22:00:00+00:00")))
    for i, s in enumerate(R2.CR_SYMS):
        f = R2._frame(R2._crypto_days("2026-08-01", "2026-10-30"), base=70000 / (i + 1), seed=20 + i, sym=s)
        f.to_csv(data_root / "raw/crypto" / f"{s}_1d.csv", index_label="Date")
        (data_root / "metadata" / f"crypto_{s}_1d.json").write_text(json.dumps(R2._meta("2026-10-31T00:30:00+00:00")))


def _last_close(root, market, sym, d):
    df = pd.read_csv(root / "data/raw" / market / f"{sym}_1d.csv", parse_dates=["Date"]).set_index("Date")
    return float(df.loc[pd.Timestamp(d), "Close"])


def _facts(**over):
    f = {"run_id": RUN_ID, "outcome": "WAITING_DATA", "fills": 0, "hold_state": "HOLD", "blocked_versions": BLOCKED,
         "closes": {"SPY": {"date": "2026-11-09", "value": 752.69}}, "nasdaq_latest": {"NVDA": "2026-11-06", "SPY": "2026-11-06"}}
    f.update(over)
    return f


def _past_brief(root):
    v = round(_last_close(root, "us", "SPY", "2026-10-30"), 2)
    import paper.brief_facts as BF
    facts = _facts(closes={"SPY": {"date": "2026-10-30", "value": v}}, nasdaq_latest={"NVDA": "2026-10-30", "SPY": "2026-10-30"})
    return f"# 研究晨报\n- SPY 收盘 2026-10-30 = {v:.2f}（CC_v1=OK）。\n" + BF.render_facts_block(facts) + "\n"


def _subprocess_save(root, body, tmp_path, *extra, env=None):
    f = tmp_path / "in.md"; f.write_text(body)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "save_brief.py"), "--root", str(root), "--run-id", RUN_ID,
                           "--data-date", "2026-11-09", "--file", str(f), *extra], capture_output=True, text=True, env=env)


def _registry(root):
    p = root / "reports/brief_registry.jsonl"
    return _rows(p) if p.exists() else []


def _save_inproc(root, body, tmp_path, monkeypatch, now=NOW_BRIEF):
    """Production main() of save_brief with the clock replaced by monkeypatch (not a CLI / env feature)."""
    import importlib
    try:
        SB = importlib.import_module("save_brief")
        has_main = hasattr(SB, "main") and hasattr(SB, "_utcnow")
    except SystemExit:  # round-2 save_brief ran argparse at import time (no main / no injectable clock)
        sys.modules.pop("save_brief", None); has_main = False
    f = tmp_path / "in.md"; f.write_text(body)
    if not has_main:
        # RED-phase compatibility only: drive the round-2 CLI (which still had --now) so the semantic checks
        # below run against the old verifier. After the fix this branch is unreachable.
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "save_brief.py"), "--root", str(root), "--run-id", RUN_ID,
                            "--data-date", "2026-11-09", "--file", str(f), "--now", now], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    else:
        monkeypatch.setattr(SB, "_utcnow", lambda: _utc(now))
        rc = SB.main(["--root", str(root), "--run-id", RUN_ID, "--data-date", "2026-11-09", "--file", str(f)])
        assert rc in (0, None)
    rec = _registry(root)[-1]
    return rec, (root / rec["path"]).read_text()


BANNER = "# ⚠️ 晨报一致性检查未通过"


# =====================================================================================
# P0-A save_brief：生产入口不能回拨时间
# =====================================================================================

def test_p0a01_cli_rejects_now_argument_nothing_saved(tmp_path):
    root = _save_root(tmp_path, fresh_past=True)
    p = _subprocess_save(root, _past_brief(root), tmp_path, "--now", PAST_NOW)
    assert p.returncode == 2 and "unrecognized arguments" in p.stderr and "--now" in p.stderr
    assert not list((root / "reports").glob("brief_*.md")) and _registry(root) == []


def test_p0a02_no_time_override_surface_in_source_or_help(tmp_path):
    src = (ROOT / "scripts/save_brief.py").read_text()
    assert "--now" not in src and "add_argument(\"--now\"" not in src
    assert "environ" not in src and "getenv" not in src
    h = subprocess.run([sys.executable, str(ROOT / "scripts/save_brief.py"), "--help"], capture_output=True, text=True)
    assert h.returncode == 0
    opts = {t.strip("[],") for t in h.stdout.split() if t.startswith("--") or t.startswith("[--")}
    opts = {o.lstrip("[") for o in opts}
    assert opts <= {"--help", "--run-id", "--data-date", "--file", "--root"}, opts


def test_p0a03_stale_at_real_clock_never_consistent_even_with_past_time_attempts(tmp_path):
    """Regression: data fresh only at a past time; the production entry uses the real clock → not CONSISTENT."""
    root = _save_root(tmp_path, fresh_past=True)
    body = _past_brief(root)
    env = dict(os.environ, QD_NOW=PAST_NOW, SAVE_BRIEF_NOW=PAST_NOW, BRIEF_NOW=PAST_NOW, NOW=PAST_NOW, FAKETIME=PAST_NOW,
               QD_CONSUMER_NOW=PAST_NOW, QD_NOW_UTC=PAST_NOW.replace("Z", "+00:00"))
    p = _subprocess_save(root, body, tmp_path, env=env)
    assert p.returncode == 0, p.stderr
    rec = json.loads(p.stdout.strip().splitlines()[-1])
    saved = (root / rec["path"]).read_text()
    assert rec["consistency"]["status"] != "CONSISTENT"
    assert rec["consistency"]["status"] == "INCONSISTENT"
    assert saved.splitlines()[0].startswith(BANNER) and saved.endswith(body)
    assert any("SPY" in x and "WAITING_DATA" in x for x in rec["consistency"]["problems"]), rec["consistency"]
    assert _registry(root)[-1]["consistency"]["status"] == "INCONSISTENT"


def test_p0a04_positive_control_same_brief_consistent_only_when_clock_injected_in_test(tmp_path, monkeypatch):
    root = _save_root(tmp_path, fresh_past=True)
    body = _past_brief(root)
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch, now=PAST_NOW)
    assert rec["consistency"]["status"] == "CONSISTENT", rec["consistency"]
    assert saved == body


def test_p0a05_failure_keeps_original_body_under_not_verified_banner_subprocess(tmp_path):
    root = _save_root(tmp_path)
    body = "# 研究晨报\n- 今日无价格声明。\n"
    p = _subprocess_save(root, body, tmp_path)
    assert p.returncode == 0, p.stderr
    rec = json.loads(p.stdout.strip().splitlines()[-1])
    saved = (root / rec["path"]).read_text()
    assert saved.splitlines()[0].startswith(BANNER) and "NOT_VERIFIED" in saved.splitlines()[0]
    assert saved.endswith(body) and rec["consistency"]["status"] == "NOT_VERIFIED"
    assert rec["sha256"] == hashlib.sha256(saved.encode()).hexdigest()


# =====================================================================================
# P0-B warnings 必须进入最终状态
# =====================================================================================

def _nq_prose(d):
    return f"- Nasdaq 最新数据日期 {d}。\n"


def test_p0b01_nasdaq_prose_date_mismatch_only_is_not_verified_save_brief(tmp_path, monkeypatch):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    body = ("# 研究晨报\n- SPY 收盘 2026-11-09 = 752.69（CC_v1=OK）。\n" + _nq_prose("2026-11-02")
            + BF.render_facts_block(_facts()) + "\n")
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    c = rec["consistency"]
    assert c["status"] == "NOT_VERIFIED" and not c["problems"] and c["warnings"], c
    assert saved.splitlines()[0].startswith(BANNER) and "NOT_VERIFIED" in saved.splitlines()[0]
    assert "2026-11-02" in saved.split(body[:8])[0] and saved.endswith(body)


def test_p0b02_positive_control_matching_nasdaq_prose_date_consistent(tmp_path, monkeypatch):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    body = ("# 研究晨报\n- SPY 收盘 2026-11-09 = 752.69（CC_v1=OK）。\n" + _nq_prose("2026-11-06")
            + BF.render_facts_block(_facts()) + "\n")
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    assert rec["consistency"]["status"] == "CONSISTENT", rec["consistency"]
    assert saved == body


def _mb_setup(e, *, nasdaq_to="2026-11-09"):
    R2._write_market(e.data_root, cr_last="2026-11-08")
    R2._write_run(e.reports, nasdaq_dates=R2._xnys("2026-11-02", nasdaq_to))
    _hold_chain(e.reports / "phase3k/hold_registry.jsonl")


def _inject_lines(monkeypatch, MB, extra):
    orig = MB._brief_facts_lines
    monkeypatch.setattr(MB, "_brief_facts_lines", lambda ctx: orig(ctx) + extra)


def test_p0b03_morning_brief_nasdaq_prose_mismatch_only_not_ok(brief_env, monkeypatch):
    e = brief_env
    _mb_setup(e)
    _inject_lines(monkeypatch, e.MB, ["- Nasdaq 最新数据日期 2026-11-02（运营备注）。"])
    text, row = e.run()
    assert text.splitlines()[0].startswith(BANNER) and "NOT_VERIFIED" in text.splitlines()[0]
    assert row[0] == "error" and "NOT_VERIFIED" in row[1]
    det = json.loads(sqlite3.connect(e.dbp).execute(
        "SELECT details_json FROM job_runs WHERE job_name='morning_brief' ORDER BY id DESC").fetchone()[0])
    assert det["consistency"]["status"] == "NOT_VERIFIED" and det["consistency"]["warnings"]


def test_p0b04_morning_brief_positive_control_matching_nasdaq_prose_ok(brief_env, monkeypatch):
    e = brief_env
    _mb_setup(e)
    _inject_lines(monkeypatch, e.MB, ["- Nasdaq 最新数据日期 2026-11-09（运营备注）。"])
    text, row = e.run()
    assert "一致性检查：CONSISTENT" in text and BANNER not in text
    assert row[0] == "ok"


def test_p0b05_status_three_states_warning_only_is_not_verified():
    import paper.brief_facts as BF
    rr = {"run_id": RUN_ID, "outcome": {"all_10_ledgers": "WAITING_DATA", "fills": 0, "orders_placed": 0, "operator_hold": "HOLD",
                                        "blocked_versions": BLOCKED},
          "nasdaq": {"NVDA": {"latest_data_date": "2026-11-06"}}, "problems": [], "not_verified": []}
    facts = {"run_id": RUN_ID, "outcome": "WAITING_DATA", "fills": 0, "hold_state": "HOLD", "blocked_versions": BLOCKED,
             "closes": {}, "nasdaq_latest": {"NVDA": "2026-11-06"}}
    ok = BF.verify_brief_text("x\n" + _nq_prose("2026-11-06") + BF.render_facts_block(facts), run_record=rr, statuses={})
    assert ok["status"] == "CONSISTENT", ok
    r = BF.verify_brief_text("x\n" + _nq_prose("2026-11-02") + BF.render_facts_block(facts), run_record=rr, statuses={})
    assert r["status"] == "NOT_VERIFIED" and r["warnings"] and not r["problems"], r
    assert BF.banner_lines(r)[0].startswith(BANNER) and "NOT_VERIFIED" in BF.banner_lines(r)[0]
    bad = BF.verify_brief_text("x\n" + BF.render_facts_block({**facts, "outcome": "SUCCESS"}), run_record=rr, statuses={})
    assert bad["status"] == "INCONSISTENT"


# =====================================================================================
# P1-T 自由文本价格核验（save_brief 生产入口，正确事实块 + 可见正文）
# =====================================================================================

def _tbody(prose: str, **facts_over):
    import paper.brief_facts as BF
    return "# 研究晨报\n" + prose + BF.render_facts_block(_facts(**facts_over)) + "\n"


def _status_of(tmp_path, monkeypatch, prose):
    root = _save_root(tmp_path)
    body = _tbody(prose)
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    return rec["consistency"], saved, body, root


def test_p1t01_correct_facts_wrong_prose_price(tmp_path, monkeypatch):
    c, saved, body, _ = _status_of(tmp_path, monkeypatch, "- SPY 收盘 2026-11-09 = 760.00（CC_v1=OK）。\n")
    assert c["status"] == "INCONSISTENT", c
    assert saved.splitlines()[0].startswith(BANNER) and "760.00" in saved.split(body[:8])[0] and saved.endswith(body)


def test_p1t02_correct_facts_stale_history_as_latest_close(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- SPY 最新收盘 735.29。\n")   # 735.29 = 11-06 close; latest OK close is 11-09
    assert c["status"] == "INCONSISTENT", c


def test_p1t02b_waiting_data_history_written_as_latest_close(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- MSFT 最新收盘 2026-11-06 = 530.61。\n")  # MSFT is WAITING_DATA
    assert c["status"] == "INCONSISTENT", c
    assert any("MSFT" in p and "WAITING_DATA" in p for p in c["problems"]), c


def test_p1t03_correct_facts_wrong_date(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- SPY 收盘 2026-11-06 = 752.69（CC_v1=OK）。\n")
    assert c["status"] == "INCONSISTENT", c


def test_p1t04_correct_facts_unlabelled_intraday(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- MSFT 547.31（抓取时间 2026-11-09T20:06:52+00:00）。\n")
    assert c["status"] == "INCONSISTENT", c


def test_p1t04b_intraday_labelled_but_no_fetch_time(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- MSFT 盘中 547.31。\n")
    assert c["status"] == "INCONSISTENT", c
    assert any("抓取时间" in p for p in c["problems"]), c


def test_p1t05_positive_control_fully_correct_prose_and_facts(tmp_path, monkeypatch):
    root = _save_root(tmp_path)
    btc = _last_close(root, "crypto", "BTC", "2026-11-08")
    prose = ("- SPY 收盘 2026-11-09 = 752.69（CC_v1=OK）。\n"
             "- MSFT 547.31（盘中数据，抓取时间 2026-11-09T20:06:52+00:00，非收盘价）。\n"
             "- MSFT 历史参考值 2026-11-06 = 530.61（WAITING_DATA，非最新收盘）。\n"
             f"- BTC 历史参考值 2026-11-08 = {btc:.2f}（非最新收盘）。\n"
             "- Nasdaq 最新数据日期 2026-11-06。\n")
    body = _tbody(prose)
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    assert rec["consistency"]["status"] == "CONSISTENT", rec["consistency"]
    assert saved == body


def test_p1t06_unbound_or_dateless_price_is_not_verified(tmp_path, monkeypatch):
    c, *_ = _status_of(tmp_path, monkeypatch, "- NVDA 目标价 999.99。\n")
    assert c["status"] == "NOT_VERIFIED" and not c["problems"], c
    c2, *_ = _status_of(tmp_path / "b", monkeypatch, "- SPY 收盘 752.69。\n") if (tmp_path / "b").mkdir() is None else (None,)
    assert c2["status"] == "NOT_VERIFIED", c2


def test_p1t09_close_statement_for_unrecognised_asset_not_verified(tmp_path, monkeypatch):
    """Added in the green phase (not part of the red run): a price statement whose asset cannot be recognised."""
    c, *_ = _status_of(tmp_path, monkeypatch, "- 标普500 收盘 2026-11-09 = 752.69。\n")
    assert c["status"] == "NOT_VERIFIED" and not c["problems"], c


def test_p1t10_labelled_statistics_are_not_prices_but_prices_still_checked(tmp_path, monkeypatch):
    """Added in the green phase: 夏普/DSR numbers next to a symbol are statistics, not price statements."""
    c, *_ = _status_of(tmp_path, monkeypatch, "- us_trend_sma_20_50@SPY：夏普 0.74，DSR 0.537，5 个回合。\n")
    assert c["status"] == "CONSISTENT", c
    (tmp_path / "b").mkdir()
    c2, *_ = _status_of(tmp_path / "b", monkeypatch, "- SPY：夏普 0.74，收盘 2026-11-09 = 999.99。\n")
    assert c2["status"] == "INCONSISTENT", c2


def test_p1t07_morning_brief_visible_text_checked_not_only_facts_block(brief_env, monkeypatch):
    e = brief_env
    _mb_setup(e)
    _inject_lines(monkeypatch, e.MB, ["- SPY 收盘 2026-11-09 = 999.99（运营备注）。"])
    text, row = e.run()
    assert text.splitlines()[0].startswith(BANNER) and "INCONSISTENT" in text.splitlines()[0]
    assert row[0] == "error"


def test_p1t08_morning_brief_machine_text_passes_free_text_scan(brief_env):
    e = brief_env
    _mb_setup(e)
    text, row = e.run()
    assert "一致性检查：CONSISTENT" in text and row[0] == "ok"


# =====================================================================================
# P1-H HOLD 哈希链
# =====================================================================================

def _hold_tmp(tmp_path):
    return _hold_chain(tmp_path / "hold_registry.jsonl")


def test_p1h01_intact_chain_verified(tmp_path):
    import paper.brief_facts as BF
    p = _hold_tmp(tmp_path)
    assert BF.current_hold_state(p) == "HOLD"


def test_p1h02_tampered_middle_line(tmp_path):
    import paper.brief_facts as BF
    p = _hold_tmp(tmp_path); r = _rows(p); r[1]["note"] = "edited"; _rewrite(p, r)
    assert BF.current_hold_state(p) is None


def test_p1h03_tampered_last_line(tmp_path):
    import paper.brief_facts as BF
    p = _hold_tmp(tmp_path); r = _rows(p); r[-1]["state"] = "NONE"; _rewrite(p, r)
    assert BF.current_hold_state(p) is None


def test_p1h04_deleted_middle_and_first_record(tmp_path):
    import paper.brief_facts as BF
    p = _hold_tmp(tmp_path); r = _rows(p); _rewrite(p, [r[0], r[2]])
    assert BF.current_hold_state(p) is None
    p2 = _hold_chain(tmp_path / "h2.jsonl"); r = _rows(p2); _rewrite(p2, r[1:])
    assert BF.current_hold_state(p2) is None


def test_p1h05_invalid_prev_hash_even_with_valid_own_hash(tmp_path):
    import paper.brief_facts as BF
    from paper import failstop as FS
    p = _hold_tmp(tmp_path); r = _rows(p)
    r[-1]["prev_hash"] = "f" * 64
    r[-1]["hash"] = FS._sha({k: v for k, v in r[-1].items() if k != "hash"})
    _rewrite(p, r)
    assert BF.current_hold_state(p) is None


def test_p1h06_missing_empty_corrupt_and_unchained(tmp_path):
    import paper.brief_facts as BF
    assert BF.current_hold_state(tmp_path / "nope.jsonl") is None
    e = tmp_path / "empty.jsonl"; e.write_text("")
    assert BF.current_hold_state(e) is None
    p = _hold_tmp(tmp_path); p.write_text(p.read_text() + "{not json\n")
    assert BF.current_hold_state(p) is None
    u = tmp_path / "unchained.jsonl"; u.write_text(json.dumps({"type": "hold", "state": "HOLD", "seq": 0}) + "\n")
    assert BF.current_hold_state(u) is None


def test_p1h07_reuses_authoritative_failstop_chain_verify(tmp_path, monkeypatch):
    import paper.brief_facts as BF
    from paper import failstop as FS
    p = _hold_tmp(tmp_path)
    calls = []
    monkeypatch.setattr(FS, "chain_verify", lambda path: calls.append(path) or {"ok": False, "at_seq": 1})
    assert BF.current_hold_state(p) is None and calls


def test_p1h08_run_record_and_morning_brief_not_verified_on_tamper_readonly(brief_env):
    e = brief_env
    _mb_setup(e)
    hp = e.reports / "phase3k/hold_registry.jsonl"
    r = _rows(hp); r[1]["note"] = "edited"; _rewrite(hp, r)
    before, mt = _sha(hp), hp.stat().st_mtime_ns
    text, row = e.run()
    assert text.splitlines()[0].startswith(BANNER) and "HOLD" in text.split("\n## ")[0]
    assert row[0] == "error"
    assert _sha(hp) == before and hp.stat().st_mtime_ns == mt


def test_p1h09_save_brief_registry_not_verified_on_tampered_hold(tmp_path, monkeypatch):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    hp = root / "reports/phase3k/hold_registry.jsonl"
    r = _rows(hp); r[-1]["state"] = "NONE"; _rewrite(hp, r)
    body = "# 研究晨报\n- SPY 收盘 2026-11-09 = 752.69（CC_v1=OK）。\n" + BF.render_facts_block(_facts()) + "\n"
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    assert rec["consistency"]["status"] in ("NOT_VERIFIED", "INCONSISTENT")
    assert rec["consistency"]["status"] != "CONSISTENT"
    assert any("HOLD" in x or "hold" in x for x in rec["consistency"]["not_verified"] + rec["consistency"]["problems"])


# =====================================================================================
# P1-F 订单 vs 成交
# =====================================================================================

def _run_dir(tmp_path, *, orders_placed=0, orders=None, fill_events=None, processed=None):
    reports = tmp_path / "reports"
    rd = R2._write_run(reports)
    st = {"run_id": RUN_ID, "orders_placed": orders_placed}
    if orders is not None:
        st["orders"] = orders
    if fill_events is not None:
        st["fill_events"] = fill_events
    (rd / "builder_status.json").write_text(json.dumps(st))
    if processed is not None:
        recs = _rows(rd / "ledger_records.jsonl")
        for r in recs:
            r["processed_bars"] = processed
        _rewrite(rd / "ledger_records.jsonl", recs)
    hp = _hold_chain(reports / "phase3k/hold_registry.jsonl")
    return rd, hp


def _rr(tmp_path, **kw):
    import paper.brief_facts as BF
    rd, hp = _run_dir(tmp_path, **kw)
    return BF.run_record_from_artifacts(rd, hp)


def test_p1f01_orders_placed_are_not_fills(tmp_path):
    rr = _rr(tmp_path, orders_placed=3)
    oc = rr["outcome"]
    assert oc["orders_placed"] == 3
    assert oc.get("fills") != 3 and "fills" not in oc
    assert any("fill" in x.lower() or "成交" in x for x in rr["not_verified"]), rr


def test_p1f02_partial_fill(tmp_path):
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "PARTIALLY_FILLED"}],
             fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": 4}])
    fs = rr["outcome"]["fill_stats"]
    assert rr["outcome"]["fills"] == 1 and fs["filled_qty"] == 4 and fs["partially_filled_orders"] == 1 and fs["fully_filled_orders"] == 0
    assert not rr["not_verified"] and not rr["problems"]


def test_p1f03_consecutive_fills_complete_order(tmp_path):
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "FILLED"}],
             fill_events=[{"fill_event_id": "e1", "order_id": "o1", "qty": 4}, {"fill_event_id": "e2", "order_id": "o1", "qty": 6}])
    fs = rr["outcome"]["fill_stats"]
    assert rr["outcome"]["fills"] == 2 and fs["filled_qty"] == 10 and fs["fully_filled_orders"] == 1 and fs["partially_filled_orders"] == 0


def test_p1f04_duplicate_fill_event_id(tmp_path):
    ev = {"fill_event_id": "e1", "order_id": "o1", "qty": 4}
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "PARTIALLY_FILLED"}], fill_events=[ev, dict(ev)])
    fs = rr["outcome"]["fill_stats"]
    assert rr["outcome"]["fills"] == 1 and fs["filled_qty"] == 4 and fs["duplicate_fill_event_ids"] == 1
    rr2 = _rr(tmp_path / "x", orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "PARTIALLY_FILLED"}],
              fill_events=[ev, {**ev, "qty": 5}])
    assert rr2["problems"] and "fills" not in rr2["outcome"]


def test_p1f05_order_submitted_not_filled(tmp_path):
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "SUBMITTED"}], fill_events=[])
    fs = rr["outcome"]["fill_stats"]
    assert rr["outcome"]["fills"] == 0 and rr["outcome"]["orders_placed"] == 1 and fs["unfilled_orders"] == 1


def test_p1f06_cancelled_and_partial_then_cancelled(tmp_path):
    rr = _rr(tmp_path, orders_placed=2, orders=[{"order_id": "o1", "qty": 10, "status": "CANCELLED"},
                                                {"order_id": "o2", "qty": 10, "status": "CANCELLED"}],
             fill_events=[{"fill_event_id": "e9", "order_id": "o2", "qty": 3}])
    fs = rr["outcome"]["fill_stats"]
    assert rr["outcome"]["fills"] == 1 and fs["cancelled_orders"] == 2 and fs["partially_filled_orders"] == 1 and fs["filled_qty"] == 3


def test_p1f07_unknown_order_keeps_fills_not_verified(tmp_path):
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "UNKNOWN"}], fill_events=[])
    assert "fills" not in rr["outcome"] and rr["outcome"]["fill_stats"]["unknown_orders"] == 1 and rr["not_verified"]


def test_p1f08_fill_without_event_id_not_verified(tmp_path):
    rr = _rr(tmp_path, orders_placed=1, orders=[{"order_id": "o1", "qty": 10, "status": "FILLED"}],
             fill_events=[{"order_id": "o1", "qty": 10}])
    assert "fills" not in rr["outcome"] and rr["not_verified"]


def test_p1f09_zero_activity_run_fills_zero_verified(tmp_path):
    rr = _rr(tmp_path, orders_placed=0)
    assert rr["outcome"]["fills"] == 0 and rr["outcome"]["orders_placed"] == 0 and not rr["not_verified"]


def test_p1f10_processed_bars_without_fill_records_not_verified(tmp_path):
    rr = _rr(tmp_path, orders_placed=0, processed=["2026-11-09"])
    assert "fills" not in rr["outcome"] and any("fill" in x.lower() or "成交" in x for x in rr["not_verified"])


def test_p1f11_brief_claiming_orders_as_fills_is_inconsistent_save_brief(tmp_path, monkeypatch):
    import paper.brief_facts as BF
    root = _save_root(tmp_path)
    rd = root / "reports/phase3e/runs" / RUN_ID
    (rd / "builder_status.json").write_text(json.dumps({"run_id": RUN_ID, "orders_placed": 2,
                                                        "orders": [{"order_id": "o1", "qty": 1, "status": "SUBMITTED"},
                                                                   {"order_id": "o2", "qty": 1, "status": "SUBMITTED"}],
                                                        "fill_events": []}))
    body = "# 研究晨报\n- SPY 收盘 2026-11-09 = 752.69（CC_v1=OK）。\n" + BF.render_facts_block(_facts(fills=2)) + "\n"
    rec, saved = _save_inproc(root, body, tmp_path, monkeypatch)
    assert rec["consistency"]["status"] == "INCONSISTENT" and any("fills" in p for p in rec["consistency"]["problems"])


def test_p1f12_morning_brief_shows_orders_and_fills_separately(brief_env):
    e = brief_env
    _mb_setup(e)
    rd = e.reports / "phase3e/runs" / RUN_ID
    (rd / "builder_status.json").write_text(json.dumps({"run_id": RUN_ID, "orders_placed": 0, "orders": [], "fill_events": []}))
    text, row = e.run()
    line = [l for l in text.splitlines() if "最新 Builder 运行" in l][0]
    assert "orders_placed=0" in line and "fill_events=0" in line
    assert row[0] == "ok"


# ---------------------------------------------------------------------------------------------------------
# P1-F13 versioned freeze (migration t44ua8; see design/def_w1_ca13_wrapup_20261110/P1F13_MIGRATION.md).
# Original (round-2 .. t44ua7) rule, kept verbatim as evidence in _p1f13_legacy_strict_round2_check: the four
# order-lifecycle modules had to be byte-identical to round-2 commit c194df06. t44ua7 (81e4be5) and t44ua8 changed
# some of them under explicit DEF-W1 CA-1/CA-3 authorisation, so the rule is now a *versioned* freeze: every module
# has an approved version chain that starts at round 2; the current bytes must equal the LAST approved version.
# A module with no approved later version is strictly frozen at round 2. Fails closed on an unknown module, a
# missing module/entry/file, a malformed or mismatched sha, or a chain not anchored on the real round-2 blob.
# ---------------------------------------------------------------------------------------------------------
P1F13_ROUND2_COMMIT = "c194df06db9febd04367423198268ed0d2e8270a"
P1F13_MODULES = ("src/paper/order_txn.py", "src/paper/partial_fills.py", "src/paper/engine.py",
                 "src/paper/idempotency.py")
_R2 = lambda sha: {"version": "round2", "commit": P1F13_ROUND2_COMMIT, "sha256": sha}  # noqa: E731
_UA7 = lambda sha: {"version": "t44ua7", "commit": "81e4be5", "approval": "t44ua7 DEF-W1 CA-1/CA-3", "sha256": sha}  # noqa: E731
_UA8 = lambda sha: {"version": "t44ua8", "approval": "t44ua8 DEF-W1 CA-1/CA-3 wrap-up", "sha256": sha}  # noqa: E731
P1F13_VERSIONS = {
    "src/paper/order_txn.py": (
        _R2("b691042c551efb713b984ae80a3960245da90a2c35014caada1fa43a3dd49056"),
        _UA7("1800c1773f2c9ee583e8b69d84ea63bf47b113a53fc861069c09383b0316293c"),
        _UA8("1097389a27cd0978424c6d0fd27312b9ceaebfaad625739726b9c2139342a959"),
    ),
    "src/paper/partial_fills.py": (
        _R2("a262c449e6dd577ce531f6e99213f2837f96b3906ce91f33ae9a852039b31169"),
        _UA8("bd89c4f1055cbe4eabf0aa75f56b308e82423d3dce67fc8f9e4e9fb7da8f86ca"),
    ),
    "src/paper/engine.py": (
        _R2("c84bc5a32fbfa81aff0b67fc82405ea7b28d82799b6dafe9371a1b99a92e7ed2"),
        _UA7("5b5ed7fdf1411729c46e55215c1133e0a4ae0517fdd754f5edc223e9ca0c7f2b"),
    ),
    "src/paper/idempotency.py": (
        _R2("622a1fd946b86c949e63d2af1ddc35a190c35075d1ae24512f630332841bb55d"),
        _UA7("35e6df4144bb4cefc778f7a6c0c8ad3a8c880a6108314215831408ca05822773"),
        _UA8("f75ca5262756f5d30cccc090d9343bf8792f51a8dfbb945cb805b43f37869fe1"),
    ),
}


def _p1f13_git_blob(commit, f):
    r = subprocess.run(["git", "show", f"{commit}:{f}"], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _p1f13_current(f):
    q = ROOT / f
    return q.read_bytes() if q.is_file() else None


def _p1f13_errors(versions, modules=P1F13_MODULES, read_current=_p1f13_current, read_git=_p1f13_git_blob):
    """Return a list of violations (empty == OK). Fail closed: anything unknown or unverifiable is an error."""
    import re as _re
    errs = []
    if not isinstance(versions, dict) or not modules:
        return ["manifest/modules malformed"]
    for m in sorted(set(versions) - set(modules)):
        errs.append(f"unknown module in manifest: {m}")
    for m in modules:
        chain = versions.get(m)
        if not chain:
            errs.append(f"missing/empty version chain: {m}"); continue
        seen = set()
        for i, e in enumerate(chain):
            if not isinstance(e, dict) or not e.get("version") or not _re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256", ""))):
                errs.append(f"malformed entry {i} for {m}: {e!r}"); continue
            if e["version"] in seen:
                errs.append(f"duplicate version {e['version']} for {m}")
            seen.add(e["version"])
            if i > 0 and not e.get("approval"):
                errs.append(f"later version without approval for {m}: {e['version']}")
        first = chain[0] if isinstance(chain[0], dict) else {}
        if first.get("version") != "round2" or first.get("commit") != P1F13_ROUND2_COMMIT:
            errs.append(f"chain not anchored at round2 {P1F13_ROUND2_COMMIT[:8]}: {m}")
        else:
            blob = read_git(P1F13_ROUND2_COMMIT, m)
            if blob is None or hashlib.sha256(blob).hexdigest() != first.get("sha256"):
                errs.append(f"round2 sha does not match git blob: {m}")
        cur = read_current(m)
        if cur is None:
            errs.append(f"current file missing: {m}")
        else:
            last = chain[-1] if isinstance(chain[-1], dict) else {}
            if hashlib.sha256(cur).hexdigest() != last.get("sha256"):
                errs.append(f"current bytes != last approved version ({last.get('version', '?')}): {m}")
    return errs


def _p1f13_legacy_strict_round2_check():
    """Original P1-F13 body (unchanged, kept as evidence; not collected). Raises AssertionError on drift."""
    for f in ("src/paper/order_txn.py", "src/paper/partial_fills.py", "src/paper/engine.py", "src/paper/idempotency.py"):
        base = subprocess.run(["git", "show", f"c194df06db9febd04367423198268ed0d2e8270a:{f}"], cwd=ROOT,
                              capture_output=True, check=True).stdout
        assert (ROOT / f).read_bytes() == base, f


def test_p1f13_order_lifecycle_modules_unchanged_from_round2():
    """Name kept for continuity. Now: versioned freeze (round2 anchor + approved versions only)."""
    errs = _p1f13_errors(P1F13_VERSIONS)
    assert errs == [], errs


def test_p1f13_legacy_rule_still_detects_the_recorded_drift():
    """Evidence: the original strict rule still fails, and only modules that have an approved later version differ."""
    with pytest.raises(AssertionError):
        _p1f13_legacy_strict_round2_check()
    for m in P1F13_MODULES:
        same = _p1f13_current(m) == _p1f13_git_blob(P1F13_ROUND2_COMMIT, m)
        assert same == (len(P1F13_VERSIONS[m]) == 1), m


def test_p1f13_versioned_freeze_fails_closed_on_synthetic_bad_manifests():
    import copy
    good = P1F13_VERSIONS
    assert _p1f13_errors(good) == []
    m0 = P1F13_MODULES[0]

    def bad(mut):
        v = copy.deepcopy({k: list(c) for k, c in good.items()})
        mut(v)
        return _p1f13_errors(v)

    assert any("unknown module" in e for e in bad(lambda v: v.__setitem__("src/paper/new.py", v[m0])))
    assert any("missing/empty" in e for e in bad(lambda v: v.pop(m0)))
    assert any("missing/empty" in e for e in bad(lambda v: v.__setitem__(m0, [])))
    assert any("current bytes" in e for e in bad(lambda v: v[m0].__setitem__(-1, {**v[m0][-1], "sha256": "0" * 64})))
    assert any("malformed" in e for e in bad(lambda v: v[m0].__setitem__(-1, {**v[m0][-1], "sha256": "xyz"})))
    assert any("not anchored" in e for e in bad(lambda v: v[m0].pop(0)))
    assert any("round2 sha" in e for e in bad(lambda v: v[m0].__setitem__(0, {**v[m0][0], "sha256": "1" * 64})))
    assert any("without approval" in e for e in bad(lambda v: v[m0].__setitem__(-1, {k: x for k, x in v[m0][-1].items() if k != "approval"})))
    assert any("duplicate" in e for e in bad(lambda v: v[m0].append(dict(v[m0][-1]))))
    # strict freeze for an unapproved module: only the round2 entry left, but current bytes differ from round 2
    changed = next(m for m in P1F13_MODULES if len(good[m]) > 1)
    assert any("current bytes" in e for e in bad(lambda v: v.__setitem__(changed, v[changed][:1])))
    # roll-back to an earlier approved version (e.g. round-2 bytes for a module with a later approved version) fails
    rb = _p1f13_errors(good, read_current=lambda f: _p1f13_git_blob(P1F13_ROUND2_COMMIT, f))
    assert any("current bytes" in e and changed in e for e in rb), rb
    # missing current file / unreadable git blob
    assert any("current file missing" in e for e in _p1f13_errors(good, read_current=lambda f: None))
    assert any("round2 sha" in e for e in _p1f13_errors(good, read_git=lambda c, f: None))
    assert _p1f13_errors(good, modules=()) == ["manifest/modules malformed"]
