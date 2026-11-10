#!/usr/bin/env python3
"""Morning brief — ~07:10–07:30 Asia/Shanghai.
Labels each item: real-time | delayed | historical | inference.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import read_rules_text, load_config
from common.db import get_conn, init_db
from common.logging_util import job_logger
from common.metadata import utc_now_iso, read_metadata
from common.paths import PATHS, ensure_layout
from paper.forward_ledger import status_summary as forward_status, verify_chain
from paper.builder_result import (
    brief_builder_section,
    interpret_builder_run,
    load_builder_jobs,
    record_brief_failure,
)

log = job_logger("morning_brief")
BJ = ZoneInfo("Asia/Shanghai")


def tag(label: str, text: str) -> str:
    return f"**[{label}]** {text}"



def refresh_us_bars_if_closed() -> dict:
    """After US cash session close, refresh 1d bars before the brief. Never label as real-time."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    import subprocess, sys
    et = datetime.now(ZoneInfo("America/New_York"))
    # Rough: after 16:15 ET Mon-Fri
    closed = et.weekday() < 5 and (et.hour > 16 or (et.hour == 16 and et.minute >= 15))
    out = {"attempted": False, "reason": "session_not_closed_or_weekend"}
    if closed or et.weekday() >= 5:
        out["attempted"] = True
        out["reason"] = "post_close_or_weekend_refresh"
        script = ROOT / "scripts" / "run_collectors.py"
        if script.exists():
            proc = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), capture_output=True, text=True)
            out["returncode"] = proc.returncode
            out["stdout_tail"] = (proc.stdout or "")[-1500:]
            out["stderr_tail"] = (proc.stderr or "")[-800:]
            out["label"] = "delayed"
    return out


def _data_status_lines_safe(cfg, conn, now_utc=None) -> list[str]:
    """morning-20261110: per-symbol closed-bar status, calendar status, routine gaps. Failure is shown, not hidden."""
    try:
        from paper.morning_data_status import data_status_lines
        jr = [dict(r) for r in conn.execute(
            "SELECT id, job_name, started_at_utc, finished_at_utc, status, message, details_json FROM job_runs ORDER BY id")]
        return data_status_lines(cfg, now_utc=now_utc, job_runs=jr)
    except Exception as e:
        return ["## 数据门禁状态", "", f"- 数据门禁状态生成失败：{e!r}（尚未验证）", ""]


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _uniform(results: dict | None) -> str | None:
    vals = sorted(set((results or {}).values()))
    return vals[0] if len(vals) == 1 else ("MIXED:" + ",".join(vals) if vals else None)


def _brief_facts_context(cfg, conn, now_utc: datetime) -> dict:
    """morning-20261110 review 2: everything the brief states about prices and the latest run comes from here.
    Prices: CC_v1 per symbol. Run: claims are what job_runs says (what the brief displays); the run record is
    recomputed from the run directory artifacts + hold registry, so the two can be cross-checked."""
    from paper import brief_facts as BF
    from paper.builder_result import load_builder_jobs as _lbj
    syms = {"us": cfg["markets"]["us"]["symbols"], "crypto": cfg["markets"]["crypto"]["symbols"]}
    statuses = BF.symbol_statuses({"us": PATHS["data_raw_us"], "crypto": PATHS["data_raw_crypto"], "meta": PATHS["data_metadata"]},
                                  syms, now_utc=now_utc)
    hold_path = PATHS["reports"] / "phase3k" / "hold_registry.jsonl"
    rows = _lbj(conn, limit=1)
    det = {}
    if rows:
        try:
            det = json.loads(rows[0].get("details_json") or "{}") or {}
        except Exception:
            det = {}
    man = det.get("run_manifest") or {}
    run_id = det.get("run_id") or man.get("run_id")
    if run_id:
        run_record = BF.run_record_from_artifacts(PATHS["reports"] / "phase3e" / "runs" / run_id, hold_path)
    else:
        run_record = {"run_id": None, "outcome": {}, "nasdaq": {}, "problems": [],
                      "not_verified": ["no builder_paper run with run_id in job_runs; run facts cannot be verified"]}
    nasdaq_latest = {s: v.get("latest_data_date") for s, v in (run_record.get("nasdaq") or {}).items()}
    facts = BF.facts_from_statuses(
        statuses, run_id=run_id, outcome=_uniform(man.get("results")),
        # review 3: orders_placed are orders, never fills. fills = fill events: the job_runs claim if it has one,
        # otherwise the count proven from the run artifacts (None when unprovable → NOT_VERIFIED).
        fills=(int(det["fills"]) if det.get("fills") is not None else (run_record.get("outcome") or {}).get("fills")) if det else None,
        orders_placed=(int(det["orders_placed"]) if det.get("orders_placed") is not None else None) if det else None,
        hold_state=BF.current_hold_state(hold_path),
        blocked_versions=((det.get("gated_run") or {}).get("continuity_gate") or {}).get("blocked_versions"),
        nasdaq_latest=nasdaq_latest)
    return {"statuses": statuses, "run_record": run_record, "facts": facts}


def _brief_facts_lines(ctx: dict) -> list[str]:
    from paper import brief_facts as BF
    f, rr = ctx["facts"], ctx["run_record"]
    L = ["## 价格与运行事实（CC_v1 收盘判定 / 本次运行原始记录）", "",
         f"- 最新 Builder 运行 {f['run_id']}：outcome={f['outcome']}（运行目录记录 {(rr.get('outcome') or {}).get('all_10_ledgers')}），"
         f"orders_placed={f.get('orders_placed')}（订单数，不是成交），"
         f"fill_events={'NOT_VERIFIED' if f['fills'] is None else f['fills']}（成交事件数），"
         f"HOLD={'NOT_VERIFIED' if f['hold_state'] is None else f['hold_state']}，被挡版本={f['blocked_versions']}"]
    fs = (rr.get("outcome") or {}).get("fill_stats")
    if fs:
        L.append(f"- 成交统计（运行目录成交事件）：订单 {fs['orders_submitted']}，成交事件 {fs['fill_events']}，"
                 f"成交数量 {fs['filled_qty']:g}，部分成交订单 {fs['partially_filled_orders']}，完全成交订单 {fs['fully_filled_orders']}，"
                 f"未成交订单 {fs['unfilled_orders']}，撤单 {fs['cancelled_orders']}，UNKNOWN {fs['unknown_orders']}，"
                 f"重复 fill_event_id {fs['duplicate_fill_event_ids']}")
    for sym, v in sorted((rr.get("nasdaq") or {}).items()):
        L.append(f"- Nasdaq {sym} 最新数据日期（本次运行原始响应）：{v.get('latest_data_date')}"
                 f"（sha256 校验 {'通过' if v.get('sha256_ok') else '失败'}，HTTP {v.get('http_status')}）")
    L += BF.price_lines(ctx["statuses"])
    return L + [""]


def _waiting_summary(ctx: dict | None) -> str:
    if not ctx:
        return "**数据状态：未知（事实上下文生成失败，见顶部）**"
    bad = [f"{s['market']}/{k}={s['verdict']}" for k, s in ctx["statuses"].items() if s["verdict"] != "OK"]
    return ("**⚠️ 数据状态：" + "，".join(bad) + "（非 OK 的价格不是最新收盘）**") if bad else "**数据状态：全部 OK（CC_v1）**"


def main() -> None:
    ensure_layout()
    refresh_us = refresh_us_bars_if_closed()
    log.info("US bar refresh: %s", refresh_us)
    read_rules_text()
    init_db()
    cfg = load_config()
    now_utc = _now_utc()
    now_bj = now_utc.astimezone(BJ)
    day = now_bj.strftime("%Y-%m-%d")
    conn = get_conn()
    started = utc_now_iso()
    cur = conn.execute(
        "INSERT INTO job_runs (job_name, started_at_utc, status) VALUES ('morning_brief', ?, 'running')",
        (started,),
    )
    conn.commit()
    run_id = cur.lastrowid
    builder_cap = None
    try:
        _jobs = load_builder_jobs(conn, limit=1)
        if _jobs:
            builder_cap = interpret_builder_run(exit_code=None, job_row=_jobs[0])
    except Exception as _be:
        log.error("unable to load builder_paper job_runs: %r", _be)

    try:
        _fwd = forward_status()
        _fwd_chain = verify_chain()
    except Exception as _e:
        _fwd, _fwd_chain = {"error": str(_e)}, {"ok": False}

    findings = conn.execute(
        "SELECT created_at_utc, market, symbol, category, title FROM findings ORDER BY id DESC LIMIT 30"
    ).fetchall()
    audits = conn.execute(
        "SELECT hypothesis_id, verdict, score_total, audited_at_utc, notes FROM audits ORDER BY id DESC LIMIT 40"
    ).fetchall()
    accounts = conn.execute("SELECT market, cash, equity, peak_equity, status FROM paper_accounts").fetchall()
    orders = conn.execute(
        "SELECT created_at_utc, market, symbol, side, status, fill_price, qty, fee, slippage_cost, reason FROM paper_orders ORDER BY id DESC LIMIT 20"
    ).fetchall()
    job_errs = conn.execute(
        "SELECT job_name, started_at_utc, message FROM job_runs WHERE status='error' ORDER BY id DESC LIMIT 10"
    ).fetchall()
    conflicts = conn.execute(
        "SELECT created_at_utc, market, symbol, source_a, source_b, substr(description,1,160) d FROM data_conflicts ORDER BY id DESC LIMIT 10"
    ).fetchall()

    try:
        _ctx = _brief_facts_context(cfg, conn, now_utc)
        _ctx_err = None
    except Exception as _ce:  # shown loudly, never hidden
        _ctx, _ctx_err = None, repr(_ce)
        log.error("brief facts context failed: %r", _ce)

    lines = [
        f"# Morning Brief — {day} (Asia/Shanghai)",
        f"Generated: {now_bj.isoformat()}",
        _waiting_summary(_ctx),
        "",
        *(_brief_facts_lines(_ctx) if _ctx else ["## 价格与运行事实", "", f"- ❌ 事实上下文生成失败：{_ctx_err}（不显示价格）", ""]),
        *__import__("paper.challenger_section", fromlist=["x"]).halt_banner(),
        *__import__("paper.run_gate", fromlist=["x"]).acceptance_lines(),
        *brief_builder_section(conn, latest_capture=builder_cap),
        *_data_status_lines_safe(cfg, conn, now_utc),
        "Label key: **[real-time]** live feed · **[delayed]** free delayed market data · "
        "**[historical]** stored series / past results · **[inference]** model judgment / hypothesis",
        "",
        "## 1. Data update times & sources",
    ]
    for market, symbols in (("us", cfg["markets"]["us"]["symbols"]), ("crypto", cfg["markets"]["crypto"]["symbols"])):
        for sym in symbols:
            m = read_metadata(market, sym, "1d")
            if not m:
                lines.append(tag("inference", f"{market}/{sym}: metadata missing — Scout should refresh."))
                continue
            label = "delayed" if m.get("delayed") else "historical"
            # crypto daily from exchange public is near-real for prior completed day; still not tick real-time
            if market == "crypto" and not m.get("delayed"):
                label = "historical"  # completed daily bars
            lines.append(
                tag(
                    label,
                    f"{market}/{sym}: market_end={m.get('market_time_end')} source={m.get('source')} "
                    f"fetch_utc={m.get('fetch_time_utc')} rows={m.get('rows')} adjusted={m.get('adjusted')}",
                )
            )
    # funding
    for sym in cfg["markets"]["crypto"]["symbols"]:
        m = read_metadata("crypto", sym, "8h")
        if m:
            lines.append(
                tag(
                    "historical",
                    f"funding {sym}: {m.get('market_time_start')}→{m.get('market_time_end')} "
                    f"source={m.get('source')} rows={m.get('rows')} (NOT long-horizon validated)",
                )
            )

    lines += ["", "## 2. Market state", ""]
    lines.append(tag("inference", "No intraday real-time book. Daily swing desk — see latest closes in metadata above."))
    lines.append(tag("historical", "Crash windows of interest for audits: 2020-02/04, 2022 full year."))

    lines += ["", "## 3. Strategy signals / research", ""]
    n_h = conn.execute("SELECT COUNT(*) c FROM hypotheses").fetchone()["c"]
    lines.append(tag("historical", f"Hypotheses in DB: {n_h}"))
    passed = [r for r in audits if r["verdict"] == "通过"]
    if passed:
        for r in passed[:10]:
            lines.append(tag("inference", f"通过 hypothesis_id={r['hypothesis_id']} score={r['score_total']} @ {r['audited_at_utc']}"))
    else:
        lines.append(tag("inference", "No strategies with verdict 通过 — flat is correct; do not force trades."))

    lines += ["", "## 4. Audits (recent)", ""]
    if not audits:
        lines.append(tag("historical", "No audits yet."))
    else:
        for r in audits[:15]:
            lines.append(
                tag("historical", f"{r['verdict']} id={r['hypothesis_id']} score={r['score_total']} @ {r['audited_at_utc']}")
            )

    lines += ["", "## 5. Paper trades", ""]
    for a in accounts:
        peak = a["peak_equity"] or 1
        dd = (peak - a["equity"]) / peak
        lines.append(
            tag(
                "historical",
                f"paper {a['market']}: equity={a['equity']:.2f} cash={a['cash']:.2f} status={a['status']} dd={dd:.2%}",
            )
        )
    if not orders:
        lines.append(tag("historical", "No paper orders — empty book allowed."))
    else:
        for o in orders:
            lines.append(
                tag(
                    "historical",
                    f"{o['created_at_utc']} {o['market']} {o['side']} {o['symbol']} {o['status']} "
                    f"qty={o['qty']} fill={o['fill_price']} fee={o['fee']} slip={o['slippage_cost']} ({o['reason']})",
                )
            )

    lines += ["", "## 6. Risk", ""]
    lines.append(tag("inference", "Gates: 1% risk/trade, 2% daily pause, 10% DD stop, 3-loss kill, no leverage/avg-down."))
    lines.append(tag("historical", "Agents must not loosen risk params."))

    lines += ["", "## 7. Data conflicts / system errors", ""]
    if conflicts:
        for c in conflicts:
            lines.append(tag("historical", f"conflict {c['market']}/{c['symbol']} {c['source_a']} vs {c['source_b']}: {c['d']}"))
    else:
        lines.append(tag("historical", "No data_conflicts rows."))
    if job_errs:
        for e in job_errs:
            lines.append(tag("historical", f"job error {e['job_name']} @ {e['started_at_utc']}: {e['message']}"))
    else:
        lines.append(tag("historical", "No recent job_runs with status=error."))
        if builder_cap is not None and builder_cap.outcome != "SUCCESS":
            lines.append(
                tag(
                    "historical",
                    f"Latest builder outcome={builder_cap.outcome} "
                    f"(job_runs.status={builder_cap.job_runs_status}); not a successful trade run.",
                )
            )

    lines += ["", "## 8. Decisions needed", ""]
    lines.append(tag("inference", "None required for paper research. Real account / payment actions still forbidden without explicit chat approval."))

    lines += ["", "## 9. Recent Scout findings", ""]
    if not findings:
        lines.append(tag("historical", "No findings yet."))
    else:
        for f in findings:
            lines.append(tag("historical", f"[{f['category']}] {f['market']}/{f['symbol']}: {f['title']}"))

    lines += ["", "## Forward shadow ledger (not the 10k accounts)",
              f"- Chain ok: {_fwd_chain.get('ok')}",
              f"- Frozen versions: {len((_fwd.get('frozen_versions') or []))}",
              f"- Tip: {((_fwd.get('chain') or {}).get('tip_hash') or '')[:16]}…",
              "- Label: **[delayed]** / historical paper shadow — not real profit, not 10k fills."]
    try:
        from paper.challenger_section import section_lines as _chl, risk1_lines as _r1
        lines += _chl()
        lines += _r1()
    except Exception as e:
        lines += ["", f"## Bear-filter Challengers — unavailable ({e})"]

    path = PATHS["reports"] / f"brief_{day}.md"
    try:
        from paper import brief_facts as BF
        text = "\n".join(lines) + "\n"
        if _ctx:
            text += BF.render_facts_block(_ctx["facts"]) + "\n"
            rr, st = _ctx["run_record"], _ctx["statuses"]
        else:
            rr, st = {"run_id": None, "problems": [], "not_verified": [f"facts context failed: {_ctx_err}"]}, {}
        text, _res = BF.verify_and_mark(text, run_record=rr, statuses=st)
        _tl = text.split("\n")
        _at = 2 + (len(BF.banner_lines(_res)))
        _tl.insert(_at, f"一致性检查：{_res['status']}")
        text = "\n".join(_tl)
        path.write_text(text, encoding="utf-8")
        _ok = _res["status"] == "CONSISTENT"
        conn.execute(
            "UPDATE job_runs SET finished_at_utc=?, status=?, message=?, details_json=? WHERE id=?",
            (utc_now_iso(), "ok" if _ok else "error",
             str(path) if _ok else f"brief consistency {_res['status']}: {path}",
             json.dumps({"consistency": _res}, ensure_ascii=False), run_id),
        )
        conn.commit()
        log.info("Wrote %s", path)
    except Exception as e:
        try:
            record_brief_failure(
                conn,
                run_id,
                finished_at=utc_now_iso(),
                error=repr(e),
                builder_capture=builder_cap,
            )
        except Exception as e2:
            log.error("failed to record morning_brief error without touching builder rows: %r", e2)
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
