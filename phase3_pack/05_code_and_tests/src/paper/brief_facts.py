"""Morning-brief facts and closed-loop consistency check (morning-20261110, review 2).

Both formal brief paths go through this module:
  * src/jobs/morning_brief.py (code-generated brief) renders its price / run section from here and
    verifies the final text before writing;
  * scripts/save_brief.py (brief written by the routine agent) verifies the agent's text before saving.

Rules
  * A price may be labelled a close only when CC_v1 returned OK for that symbol and the value equals the
    last accepted (closed-at-fetch) bar.
  * Bars rejected by CC_v1 (still forming at fetch) may only be shown labelled 盘中 with the fetch time.
  * WAITING_DATA symbols show the last confirmed bar as a historical reference, never as the latest close.
  * Nasdaq latest dates come from the raw response bodies saved by this run (sha256 re-verified).
  * outcome / fills / HOLD / blocked versions must match the run artifacts and the hold registry.
  * Any failure, missing facts or a crash of the check itself puts a loud banner on top of the brief;
    nothing is silently dropped and the original text is preserved below the banner.
Read-only: never writes data, ledgers, the HOLD registry or the database.

Review 3 hardening
  * Final status has three states: INCONSISTENT (a fact conflicts), NOT_VERIFIED (something could not be verified,
    including any unresolved heuristic warning), CONSISTENT (every required fact verified and no warning left).
  * Visible prose is checked, not only the hidden BRIEF_FACTS_V1 block: every recognisable price statement about a
    watch-list symbol must bind to a CC_v1-verified value, date and state; unbound statements make it NOT_VERIFIED.
  * HOLD state is read only through the authoritative hash-chain verifier (paper.failstop.chain_verify).
  * Orders and fills are counted separately; fills come only from fill events with a fill_event_id.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

FACTS_TAG = "BRIEF_FACTS_V1"
BANNER_PREFIX = "# ⚠️ 晨报一致性检查未通过"
_FACTS_RE = re.compile(r"<!--\s*" + FACTS_TAG + r"\s*(\{.*?\})\s*-->", re.S)
_INTRADAY_MARK = "盘中"


# ----------------------------------------------------------------------------- data status
def dirs_for_root(root: Path) -> dict:
    root = Path(root)
    return {"us": root / "data" / "raw" / "us", "crypto": root / "data" / "raw" / "crypto", "meta": root / "data" / "metadata"}


def symbol_status(dirs: dict, market: str, sym: str, *, now_utc: datetime) -> dict:
    from common.candle_closure import fetch_basis_from_meta, filter_closed_bars
    base = {"market": market, "symbol": sym, "verdict": "DATA_ERROR", "issues": [], "rejected": [],
            "data_complete_through": None, "expected_last_closed": None, "expected_last_closed_at_now": None,
            "last_closed_close": None, "fetch_started_utc": None, "fetch_basis": None, "raw_last_row": None}
    try:
        meta = json.loads((Path(dirs["meta"]) / f"{market}_{sym}_1d.json").read_text())
        df = pd.read_csv(Path(dirs[market]) / f"{sym}_1d.csv", parse_dates=["Date"]).set_index("Date").sort_index()
    except Exception as e:
        return {**base, "issues": [f"unreadable: {e!r}"]}
    df = df.drop(columns=["Symbol"], errors="ignore")
    ft, basis = fetch_basis_from_meta(meta)
    r = filter_closed_bars(df, market, fetch_started_utc=ft, now_utc=now_utc, basis=basis)
    rejected = []
    for x in r["rejected"]:
        try:
            row = df.loc[pd.Timestamp(x["date"])]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[-1]
            rejected.append({**x, "close": float(row["Close"]), "volume": float(row.get("Volume", float("nan")))})
        except Exception:
            rejected.append({**x, "close": None, "volume": None})
    acc = r["accepted_frame"]
    last_close = float(acc["Close"].iloc[-1]) if acc is not None and len(acc) else None
    hist = {}
    if acc is not None and len(acc):
        for t, v in acc["Close"].items():
            try:
                hist[str(pd.Timestamp(t).date())] = float(v)
            except Exception:
                continue
    return {**base, "verdict": r["verdict"], "issues": list(r["issues"]), "rejected": rejected,
            "data_complete_through": r.get("data_complete_through"), "expected_last_closed": r.get("expected_last_closed"),
            "expected_last_closed_at_now": r.get("expected_last_closed_at_now"), "last_closed_close": last_close,
            "fetch_started_utc": r.get("fetch_started_utc"), "fetch_basis": basis,
            "raw_last_row": str(df.index[-1].date()) if len(df) else None,
            "raw_last_close": float(df["Close"].iloc[-1]) if len(df) else None, "closed_history": hist}


def symbol_statuses(dirs: dict, symbols: dict, *, now_utc: datetime) -> dict:
    out = {}
    for market in ("us", "crypto"):
        for sym in symbols.get(market, []):
            out[sym] = symbol_status(dirs, market, sym, now_utc=now_utc)
    return out


# ----------------------------------------------------------------------------- run record
def hold_state_checked(hold_registry: Path) -> tuple[str | None, str | None]:
    """(state, None) only when the whole registry verifies with the authoritative hash-chain verifier
    (paper.failstop.chain_verify: per-record sha256 + prev_hash link from genesis). Otherwise (None, reason).
    Read-only. Known limit: removal of the LAST record(s) leaves a valid shorter chain (no external anchor)."""
    from paper import failstop as FS
    p = Path(hold_registry)
    try:
        if not p.exists():
            return None, f"HOLD registry missing: {p.name}"
        lines = [l for l in p.read_text().splitlines() if l.strip()]
        if not lines:
            return None, "HOLD registry empty"
        v = FS.chain_verify(p)
        if not v.get("ok"):
            return None, f"HOLD registry hash chain verification failed (at seq {v.get('at_seq')})"
        if v.get("records") != len(lines):
            return None, f"HOLD registry: verified {v.get('records')} records but file has {len(lines)} lines"
        last = json.loads(lines[-1])
        if last.get("type") != "hold" or not last.get("state"):
            return None, "HOLD registry last record is not a hold record"
        return last["state"], None
    except Exception as e:  # corrupt JSON etc.
        return None, f"HOLD registry unreadable/corrupt: {e!r}"


def current_hold_state(hold_registry: Path) -> str | None:
    """HOLD state only if the hash chain verifies; None (= NOT_VERIFIED) otherwise."""
    return hold_state_checked(hold_registry)[0]


def _nasdaq_latest_from_body(body: bytes) -> str | None:
    d = json.loads(body.decode("utf-8"))
    rows = (((d.get("data") or {}).get("tradesTable") or {}).get("rows")) or []
    ds = [datetime.strptime(r["date"], "%m/%d/%Y").date() for r in rows if r.get("date")]
    return str(max(ds)) if ds else None


def run_record_from_artifacts(run_dir: Path, hold_registry: Path) -> dict:
    """Authoritative run facts, recomputed from machine-written artifacts of the run (not the operator note)."""
    run_dir = Path(run_dir)
    rec = {"run_id": run_dir.name, "outcome": {}, "nasdaq": {}, "problems": [], "not_verified": []}
    if not run_dir.is_dir():
        rec["not_verified"].append(f"run directory missing: {run_dir}")
        return rec
    oc = rec["outcome"]
    try:
        man = json.loads((run_dir / "run_manifest.json").read_text())
        vals = sorted(set((man.get("results") or {}).values()))
        oc["all_10_ledgers"] = vals[0] if len(vals) == 1 else ("MIXED:" + ",".join(vals) if vals else None)
        if man.get("run_id") and man["run_id"] != run_dir.name:
            rec["problems"].append(f"run_manifest run_id {man['run_id']} != run dir {run_dir.name}")
    except Exception as e:
        rec["not_verified"].append(f"run_manifest unreadable: {e!r}")
    try:
        _orders_and_fills(run_dir, oc, rec)
    except Exception as e:
        rec["not_verified"].append(f"成交统计无法读取（fills NOT VERIFIED）：{e!r}")
    cg = {}
    try:
        cg = json.loads((run_dir / "continuity_gate.json").read_text())
        oc["blocked_versions"] = cg.get("blocked_versions")
        oc["operator_hold_at_run"] = cg.get("operator_hold")
    except Exception as e:
        rec["not_verified"].append(f"continuity_gate.json unreadable: {e!r}")
    reg_state, why = hold_state_checked(hold_registry)
    oc["operator_hold"] = reg_state
    if reg_state is None:
        rec["not_verified"].append(f"HOLD 状态 NOT VERIFIED：{why}")
    elif "operator_hold_at_run" in oc and oc["operator_hold_at_run"] != reg_state:
        rec["problems"].append(f"hold: run recorded operator_hold={oc['operator_hold_at_run']} but registry state={reg_state}")
    for mp in sorted((run_dir / "continuity_gate").glob("nasdaq_*_meta.json")):
        try:
            m = json.loads(mp.read_text())
            sym = m.get("symbol") or mp.name.split("_")[1]
            body = (mp.parent / m.get("raw_file", f"nasdaq_{sym}_raw.body")).read_bytes()
            sha_ok = hashlib.sha256(body).hexdigest() == m.get("sha256")
            latest = _nasdaq_latest_from_body(body)
            rec["nasdaq"][sym] = {"latest_data_date": latest, "meta_latest_data_date": m.get("latest_data_date"),
                                  "sha256_ok": sha_ok, "http_status": m.get("http_status")}
            if not sha_ok:
                rec["problems"].append(f"Nasdaq {sym}: raw response sha256 mismatch with run metadata (file replaced?)")
            if m.get("latest_data_date") != latest:
                rec["problems"].append(f"Nasdaq {sym}: metadata latest {m.get('latest_data_date')} != raw response latest {latest}")
        except Exception as e:
            rec["problems"].append(f"Nasdaq {mp.name}: unreadable raw response: {e!r}")
    return rec


_ORDER_DONE = {"FILLED"}
_ORDER_CANCELLED = {"CANCELLED", "CANCELED"}
_ORDER_UNKNOWN = {"UNKNOWN"}


def fill_stats(orders: list, fill_events: list) -> dict:
    """Separate order and fill statistics. Fills are counted only from fill events with a fill_event_id
    (the paper engine's idempotency key); an identical repeated event is counted once, a repeated id with
    different content is a conflict. Order lifecycle states are only read, never changed; UNKNOWN orders make
    the fill count unprovable (their outcome is by definition unknown)."""
    out = {"orders_submitted": len(orders), "fill_events": 0, "filled_qty": 0.0, "partially_filled_orders": 0,
           "fully_filled_orders": 0, "unfilled_orders": 0, "cancelled_orders": 0, "unknown_orders": 0,
           "duplicate_fill_event_ids": 0, "conflicting_fill_event_ids": [], "fills_without_event_id": 0,
           "fills_for_unknown_order": 0,
           # phase 3 acceptance (DEF-F1..F4): consistency between order records and fill events
           "invalid_qty_fill_events": 0, "overfilled_orders": 0, "filled_status_short_orders": 0,
           "status_vs_fills_unclear_orders": 0, "duplicate_order_ids": 0, "orders_without_id": 0, "orders_invalid_qty": 0}
    seen: dict = {}
    per_order: dict = {}
    for f in fill_events:
        fid = (f or {}).get("fill_event_id")
        if not fid or not str(fid).strip():
            out["fills_without_event_id"] += 1
            continue
        key = {k: f.get(k) for k in ("order_id", "qty", "price")}
        if fid in seen:
            if seen[fid] == key:
                out["duplicate_fill_event_ids"] += 1
            else:
                out["conflicting_fill_event_ids"].append(fid)
            continue
        seen[fid] = key
        out["fill_events"] += 1
        q = float(f.get("qty") or 0)
        if not (0 < q < float("inf")):  # DEF-F3: zero / negative / NaN / inf quantities are not fills
            out["invalid_qty_fill_events"] += 1
        out["filled_qty"] += q
        per_order[f.get("order_id")] = per_order.get(f.get("order_id"), 0.0) + q
    ids = set()
    for o in orders:
        oid, st = o.get("order_id"), str(o.get("status") or "").upper()
        if oid is None or not str(oid).strip():
            out["orders_without_id"] += 1  # DEF-F4
        elif oid in ids:
            out["duplicate_order_ids"] += 1  # DEF-F4
        ids.add(oid)
        filled, want = per_order.get(oid, 0.0), float(o.get("qty") or 0)
        if not (0 < want < float("inf")):
            out["orders_invalid_qty"] += 1
        elif filled > want + 1e-9:
            out["overfilled_orders"] += 1  # DEF-F2
        elif st in _ORDER_DONE and filled + 1e-9 < want:
            out["filled_status_short_orders"] += 1  # DEF-F1: FILLED but fill events do not add up
        elif st not in _ORDER_DONE and st not in _ORDER_UNKNOWN and filled + 1e-9 >= want:
            out["status_vs_fills_unclear_orders"] += 1  # DEF-F1: events fill it completely, status says otherwise
        if st in _ORDER_UNKNOWN:
            out["unknown_orders"] += 1
        if st in _ORDER_CANCELLED:
            out["cancelled_orders"] += 1
        if filled <= 0:
            if st not in _ORDER_UNKNOWN and st not in _ORDER_CANCELLED:
                out["unfilled_orders"] += 1
        elif want > 0 and filled + 1e-9 >= want:
            out["fully_filled_orders"] += 1
        else:
            out["partially_filled_orders"] += 1
    out["fills_for_unknown_order"] = sum(1 for oid in per_order if oid not in ids)
    return out


def _orders_and_fills(run_dir: Path, oc: dict, rec: dict) -> None:
    """orders_placed (orders, NOT fills) from builder_status.json; fill events from builder_status.json
    ("fill_events") and ledger_records.jsonl ("fill_events" or processed_bars entries carrying a fill).
    fills is set ONLY when the count is provable; otherwise it is absent and the reason is NOT_VERIFIED."""
    try:
        bs = json.loads((run_dir / "builder_status.json").read_text())
    except FileNotFoundError:
        bs = None
    orders_placed = int(bs.get("orders_placed") or 0) if bs else None
    oc["orders_placed"] = orders_placed
    orders = list((bs or {}).get("orders") or []) if bs and "orders" in bs else None
    events: list = list((bs or {}).get("fill_events") or []) if bs and "fill_events" in bs else []
    has_event_source = bool(bs and "fill_events" in bs)
    processed_any = False
    for line in (run_dir / "ledger_records.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if "fill_events" in r:
            has_event_source = True
            events += list(r.get("fill_events") or [])
        for b in r.get("processed_bars") or []:
            processed_any = True
            if isinstance(b, dict):
                for f in ([b["fill"]] if isinstance(b.get("fill"), dict) else []) + list(b.get("fills") or []):
                    has_event_source = True
                    events.append({"order_id": f.get("order_id"), "qty": f.get("qty"), "price": f.get("price"),
                                   "fill_event_id": f.get("fill_event_id")})
    st = fill_stats(orders or [], events)
    oc["fill_stats"] = st
    why = []
    if bs is None:
        why.append("builder_status.json 缺失：订单数无法确认")
    if st["fills_without_event_id"]:
        why.append(f"{st['fills_without_event_id']} 条成交记录缺少 fill_event_id")
    if st["unknown_orders"]:
        why.append(f"{st['unknown_orders']} 笔订单状态 UNKNOWN，成交结果未知")
    if st["fills_for_unknown_order"]:
        why.append(f"{st['fills_for_unknown_order']} 个成交事件找不到对应订单记录")
    if st["conflicting_fill_event_ids"]:
        rec["problems"].append(f"fill_event_id 重复但内容不同：{st['conflicting_fill_event_ids']}")
        why.append("fill_event_id 冲突")
    # phase 3 acceptance (DEF-F1..F4). Conflicts are only asserted when the fill-event source is complete enough to
    # judge (an event source exists and every event has a fill_event_id); otherwise they stay NOT_VERIFIED.
    judge = has_event_source and not st["fills_without_event_id"]
    for k, msg in (("invalid_qty_fill_events", "条成交事件数量不是正数"), ("duplicate_order_ids", "个 order_id 重复")):
        if st[k]:
            rec["problems"].append(f"{st[k]} {msg}")
            why.append(f"{st[k]} {msg}")
    for k, msg in (("overfilled_orders", "笔订单的成交数量超过订单数量"),
                   ("filled_status_short_orders", "笔订单状态为 FILLED 但成交事件数量不足")):
        if st[k]:
            (rec["problems"] if judge else why).append(f"{st[k]} {msg}")
            if judge:
                why.append(f"{st[k]} {msg}")
    for k, msg in (("orders_without_id", "笔订单记录缺少 order_id，无法与成交事件对应"),
                   ("orders_invalid_qty", "笔订单数量缺失或不是正数"),
                   ("status_vs_fills_unclear_orders", "笔订单的状态（未成交/撤单）与成交事件（已全部成交）不一致")):
        if st[k]:
            why.append(f"{st[k]} {msg}")
    if orders_placed and orders is None:
        why.append(f"orders_placed={orders_placed} 但运行目录没有订单记录：成交数无法由成交事件证明（orders_placed 不是成交数）")
    if orders is not None and orders_placed is not None and len(orders) != orders_placed:
        rec["problems"].append(f"orders_placed={orders_placed} 与订单记录 {len(orders)} 笔不一致")
    if orders and not has_event_source:
        why.append("有订单记录但运行目录没有成交事件记录：成交数无法证明")
    if processed_any and not has_event_source:
        why.append("账本本次处理了K线，但运行目录没有成交事件记录：成交数无法证明")
    if why:
        rec["not_verified"].append("成交统计 NOT VERIFIED（fills 不能由成交事件证明）：" + "；".join(why))
    else:
        oc["fills"] = st["fill_events"]


# ----------------------------------------------------------------------------- rendering
def _fmt(v) -> str:
    return "—" if v is None else f"{v:.2f}"


def price_lines(statuses: dict) -> list[str]:
    L = []
    for sym, s in statuses.items():
        m = s["market"]
        if s["verdict"] == "OK":
            L.append(f"- {m}/{sym}：收盘 {s['data_complete_through']} = {_fmt(s['last_closed_close'])}"
                     f"（CC_v1=OK，抓取 {s['fetch_started_utc']}）")
        elif s["verdict"] == "WAITING_DATA":
            L.append(f"- ⚠️ {m}/{sym}：WAITING_DATA（{'; '.join(s['issues'])}）；数据完整至 {s['data_complete_through']}，"
                     f"应有 {s.get('expected_last_closed_at_now') or s.get('expected_last_closed')}；"
                     f"历史参考值 {s['data_complete_through']} = {_fmt(s['last_closed_close'])}（非最新收盘）")
        else:
            L.append(f"- ❌ {m}/{sym}：DATA_ERROR（{'; '.join(s['issues'])}）；不显示价格")
        for x in s.get("rejected") or []:
            L.append(f"  - {sym} {x['date']} = {_fmt(x.get('close'))}（{_INTRADAY_MARK}数据/未收盘，抓取时间 "
                     f"{x['fetch_started_utc']}，非收盘价；原因 {x['reason']}）")
    return L


def facts_from_statuses(statuses: dict, *, run_id, outcome, fills, hold_state, blocked_versions, nasdaq_latest,
                        orders_placed=None) -> dict:
    closes = {s: {"date": st["data_complete_through"], "value": round(st["last_closed_close"], 2)}
              for s, st in statuses.items() if st["verdict"] == "OK" and st["last_closed_close"] is not None}
    f = {"run_id": run_id, "outcome": outcome, "fills": fills, "hold_state": hold_state,
         "blocked_versions": blocked_versions, "closes": closes, "nasdaq_latest": nasdaq_latest}
    if orders_placed is not None:
        f["orders_placed"] = orders_placed
    return f


def render_facts_block(facts: dict) -> str:
    return f"<!-- {FACTS_TAG} {json.dumps(facts, ensure_ascii=False, sort_keys=True)} -->"


def extract_facts_block(text: str) -> dict | None:
    m = _FACTS_RE.findall(text or "")
    return json.loads(m[-1]) if m else None


# ----------------------------------------------------------------------------- verification
def _num_variants(v: float) -> set[str]:
    return {f"{v:.2f}", f"{v:.4f}"}


# Free-text price statements (review 3, P1). Conservative by design: a number next to a watch-list symbol is a
# price statement unless it is clearly something else (percent, volume suffix, part of an identifier, a date or
# a timestamp). Each statement must bind to a CC_v1-verified value of THAT symbol with the right date and state.
_SYM_ALIASES = {"比特币": "BTC", "以太坊": "ETH", "英伟达": "NVDA", "微软": "MSFT"}
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")
_DATE_RE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_TIME_RE = re.compile(r"(?<![\d.])\d{1,2}:\d{2}(?::\d{2})?(?![\d])")
_NUM_RE = re.compile(r"(?<![A-Za-z0-9_.\-])\$?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\d+(?=\s*(?:美元|USD|USDT)))"
                     r"(?![A-Za-z0-9_]|\.\d|\s*(?:%|％|M\b|K\b|B\b|万|亿|倍|bp|x\b|e-?\d))")
# phase 3 acceptance (DEF-T4): price words other than 收盘 also mark a price statement
_CLOSE_WORD = re.compile(r"收盘|收于|收\s*[:：=]?\s*\$?\d|[Cc]lose|最新价|现价|报价|价格|股价|币价|(?<![A-Za-z_])[Pp]rice(?![A-Za-z_])")
# phase 3 acceptance (DEF-T1): integer prices without a currency marker right after a price word or "="
_INT_PRICE_RE = re.compile(r"(?:收盘价?|收于|收|[Cc]lose|价格?|报价|=)\s*[:=]?\s*\$?(\d{2,})"
                           r"(?!\d|[.,]\d|\s*(?:%|个|笔|次|天|日|年|月|股|手|只|回合|bp|倍|万|亿|美元|USD|USDT|[KMBx]\b))")
# phase 3 acceptance (DEF-T2): trading-pair spellings BTCUSDT / ETH-USD / BNB/USDT name the base asset
_SYM_SUFFIX = r"(?:[-/]?(?:USDT|USDC|BUSD|USD))?"
_METRIC_BEFORE = re.compile(r"(夏普|DSR|[Ss]harpe|回撤|胜率|相对差约?|收益率|波动率|PSR|PF)\s*[:：=]?\s*$")
_LATEST_WORD = re.compile(r"最新|今日|今天|latest|最近")
_HIST_WORD = re.compile(r"历史参考|非最新")


def _sym_pattern(statuses: dict) -> re.Pattern | None:
    names = sorted(set(statuses) | {a for a, t in _SYM_ALIASES.items() if t in statuses}, key=len, reverse=True)
    if not names:
        return None
    return re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(n) for n in names) + r")" + _SYM_SUFFIX + r"(?![A-Za-z0-9_])",
                      re.I)  # DEF-T2: case-insensitive (spy / Spy)


def _segments(line: str, pat: re.Pattern):
    hits = [(m.start(), m.end(), _SYM_ALIASES.get(m.group(1), m.group(1).upper())) for m in pat.finditer(line)]
    for i, (a, b, sym) in enumerate(hits):
        start = 0 if i == 0 else a
        end = hits[i + 1][0] if i + 1 < len(hits) else len(line)
        yield sym, line[start:end]


def _near(a: float, b: float | None) -> bool:
    return b is not None and abs(a - b) <= max(0.006, abs(b) * 1e-7)


def _int_prices(clean: str, taken: list) -> list[float]:
    """DEF-T1: integer prices without a currency marker that follow a price word or '=' (statistics excluded)."""
    out = []
    for m in _INT_PRICE_RE.finditer(clean):
        a = m.start(1)
        if any(x <= a < y for x, y in taken) or _METRIC_BEFORE.search(clean[max(0, a - 12):a]):
            continue
        out.append(float(m.group(1)))
    return out


def check_free_text_prices(body: str, statuses: dict) -> tuple[list[str], list[str], int]:
    """Returns (problems, not_verified, n_statements) for every recognisable price statement in the visible text."""
    problems: list[str] = []; nv: list[str] = []; n = 0
    body = unicodedata.normalize("NFKC", body or "")  # DEF-T3: full-width digits / symbols / punctuation
    pat = _sym_pattern(statuses)
    if pat is None:
        return problems, nv, n
    for raw_line in body.splitlines():
        if not pat.search(raw_line):
            # a close/price statement that names no recognisable watch-list asset cannot be bound → NOT_VERIFIED
            if _CLOSE_WORD.search(raw_line):
                cl = _TIME_RE.sub(" ", _DATE_RE.sub(" ", _TS_RE.sub(" ", raw_line)))
                ns = [m.group(1) for m in _NUM_RE.finditer(cl)]
                ns += [f"{v:g}" for v in _int_prices(cl, [m.span(1) for m in _NUM_RE.finditer(cl)])]
                if ns:
                    n += len(ns)
                    nv.append(f"未能识别资产的价格/收盘声明 {ns[:3]}，无法核验：『{raw_line.strip()[:110]}』")
            continue
        for sym, seg in _segments(raw_line, pat):
            st = statuses.get(sym) or {}
            ts_found = [t for t in _TS_RE.findall(seg)]
            no_ts = _TS_RE.sub(" ", seg)
            dates = set(_DATE_RE.findall(no_ts))
            clean = _TIME_RE.sub(" ", _DATE_RE.sub(" ", no_ts))
            # statistics labelled as such right before the number (夏普 0.92, DSR 0.684, 相对差 0.0) are not prices
            nums = [float(m.group(1).replace(",", "")) for m in _NUM_RE.finditer(clean)
                    if not _METRIC_BEFORE.search(clean[max(0, m.start() - 12):m.start()])]
            nums += _int_prices(clean, [m.span(1) for m in _NUM_RE.finditer(clean)])
            if not nums:
                continue
            q = f"『{seg.strip()[:110]}』"
            hist = st.get("closed_history") or {}
            D, last = st.get("data_complete_through"), st.get("last_closed_close")
            for v in nums:
                n += 1
                rej = [x for x in st.get("rejected") or [] if x.get("close") is not None and _near(v, float(x["close"]))]
                if rej:
                    x = rej[0]; ft = str(x.get("fetch_started_utc") or "")
                    if _INTRADAY_MARK not in seg:
                        problems.append(f"{sym} {x['date']}: 值 {v:.2f} 是抓取时尚未收盘的K线，正文未标注“盘中”：{q}")
                    elif not ft or not any(t[:16] == ft[:16] for t in ts_found):
                        problems.append(f"{sym} {x['date']}: 盘中值 {v:.2f} 未写明抓取时间 {ft}：{q}")
                    elif dates and x["date"] not in dates and not any(t[:10] == x["date"] for t in ts_found):
                        problems.append(f"{sym}: 盘中值 {v:.2f} 属于 {x['date']} 的K线，正文日期 {sorted(dates)} 不符：{q}")
                    continue
                if last is not None and _near(v, last) and D:
                    verdict = st.get("verdict")
                    if verdict == "WAITING_DATA" and not _HIST_WORD.search(seg):
                        problems.append(f"{sym}: {v:.2f}（{D}）是 WAITING_DATA 下的历史参考值，正文未标注“历史参考/非最新”而写成价格/收盘：{q}")
                    elif verdict not in ("OK", "WAITING_DATA"):
                        problems.append(f"{sym}: CC_v1={verdict}，不得显示价格 {v:.2f}：{q}")
                    elif D in dates:
                        pass
                    elif dates:
                        problems.append(f"{sym}: 价格 {v:.2f} 对应已验证K线日期 {D}，正文日期 {sorted(dates)} 错误：{q}")
                    else:
                        nv.append(f"{sym}: 价格 {v:.2f} 未写明日期，无法绑定到已验证的 {D} 收盘：{q}")
                    continue
                old = [d for d, c in hist.items() if d != D and _near(v, c)]
                if old:
                    od = sorted(old)[-1]
                    if _LATEST_WORD.search(seg):
                        problems.append(f"{sym}: {v:.2f} 是 {od} 的旧收盘价，正文写成最新价格（已验证最新为 {D}={last}）：{q}")
                    elif od in dates:
                        pass  # historical value stated with its own date
                    elif dates:
                        problems.append(f"{sym}: 旧收盘价 {v:.2f} 属于 {od}，正文日期 {sorted(dates)} 不符：{q}")
                    else:
                        nv.append(f"{sym}: {v:.2f} 等于 {od} 的旧收盘价，但正文未写日期，可能被误读为最新：{q}")
                    continue
                known_dates = [d for d in dates if d in hist]
                if _CLOSE_WORD.search(seg) and known_dates:
                    problems.append(f"{sym}: 正文价格 {v:.2f} 与 CC_v1 已验证收盘不符"
                                    f"（{', '.join(f'{d}={hist[d]:.2f}' for d in sorted(known_dates))}）：{q}")
                elif _CLOSE_WORD.search(seg) and _LATEST_WORD.search(seg) and last is not None:
                    problems.append(f"{sym}: 正文“最新”价格 {v:.2f} 与已验证 {D}={last:.2f} 不符：{q}")
                else:
                    nv.append(f"{sym}: 价格声明 {v:.2f} 无法绑定到 CC_v1 已验证事实：{q}")
    return problems, nv, n


def verify_brief_text(text: str, *, run_record: dict, statuses: dict) -> dict:
    from paper.brief_consistency import check_brief
    problems: list[str] = list(run_record.get("problems") or [])
    not_verified: list[str] = list(run_record.get("not_verified") or [])
    warnings: list[str] = []
    facts = extract_facts_block(text)
    body = _FACTS_RE.sub("", text or "")
    if facts is None:
        not_verified.append(f"晨报缺少结构化事实块 {FACTS_TAG}：outcome/fills/HOLD/收盘价/Nasdaq 日期无法逐项核对")
    else:
        if facts.get("run_id") != run_record.get("run_id"):
            problems.append(f"run_id: brief={facts.get('run_id')} run={run_record.get('run_id')}")
        bars = {s: {"date": st.get("data_complete_through"), "fetch_started_utc": st.get("fetch_started_utc"), "market": st["market"]}
                for s, st in statuses.items()}
        for s, c in (facts.get("closes") or {}).items():  # close claims: only from CC_v1 OK + exact last accepted bar
            st = statuses.get(s)
            if st is None:
                problems.append(f"{s}: close claim {c} but symbol has no CC_v1 status")
                continue
            bars[s] = {"date": c.get("date"), "fetch_started_utc": st.get("fetch_started_utc"), "market": st["market"]}
            if st["verdict"] != "OK":
                problems.append(f"{s}: close {c} claimed but CC_v1 verdict={st['verdict']} (only OK may be called a close)")
            elif c.get("date") != st["data_complete_through"] or st["last_closed_close"] is None or \
                    abs(float(c.get("value")) - st["last_closed_close"]) > 0.006:
                problems.append(f"{s}: close {c} != CC_v1 last closed {st['data_complete_through']}={st['last_closed_close']}")
        problems += check_brief(facts, run_record, bars)["problems"]
    # prose scan: any value of a bar rejected at fetch (still forming) must be labelled 盘中 on the same line
    for s, st in statuses.items():
        for x in st.get("rejected") or []:
            if x.get("close") is None:
                continue
            vs = _num_variants(float(x["close"]))
            for line in body.splitlines():
                if re.search(rf"(?<![A-Za-z]){re.escape(s)}(?![A-Za-z])", line) and any(v in line for v in vs) \
                        and _INTRADAY_MARK not in line:
                    problems.append(f"{s} {x['date']}: 值 {x['close']:.2f} 是抓取时（{x['fetch_started_utc']}）尚未收盘的K线，"
                                    f"晨报未标注“盘中”及抓取时间：『{line.strip()[:120]}』")
    # review 3: every recognisable price statement in the visible text must bind to verified facts
    fp, fnv, n_prices = check_free_text_prices(body, statuses)
    problems += [p for p in fp if p not in problems]
    not_verified += fnv
    # prose Nasdaq date claims (heuristic → warnings; review 3: an unresolved warning is NOT_VERIFIED, never CONSISTENT)
    nq = run_record.get("nasdaq") or {}
    latest = {v.get("latest_data_date") for v in nq.values() if v.get("latest_data_date")}
    for line in body.splitlines():
        for clause in re.split(r"[，。；;]", line):
            if "Nasdaq" in clause and re.search(r"最新|最后|latest|截至", clause):
                for d in re.findall(r"\d{4}-\d{2}-\d{2}", _TS_RE.sub(" ", clause)):
                    if not latest:
                        warnings.append(f"Nasdaq 日期声明 {d} 无法核对：本次运行没有可用的 Nasdaq 原始响应（需人工核对）：『{clause.strip()[:100]}』")
                    elif d not in latest:
                        warnings.append(f"Nasdaq 日期声明 {d} 与本次运行原始响应最新日期 {sorted(latest)} 不一致（需人工核对）：『{clause.strip()[:100]}』")
    return {"status": final_status(problems, not_verified, warnings), "problems": problems,
            "not_verified": not_verified, "warnings": warnings, "price_statements_checked": n_prices}


def final_status(problems: list, not_verified: list, warnings: list) -> str:
    """INCONSISTENT: a conflict was found. NOT_VERIFIED: something could not be verified, or a warning that needs
    a human is still open. CONSISTENT: all required facts verified and nothing left open."""
    if problems:
        return "INCONSISTENT"
    if not_verified or warnings:
        return "NOT_VERIFIED"
    return "CONSISTENT"


def banner_lines(result: dict) -> list[str]:
    if result["status"] == "CONSISTENT":
        return []
    L = [f"{BANNER_PREFIX}（{result['status']}）", "",
         "> 本晨报未通过与运行记录 / CC_v1 收盘判定的一致性检查。以下原文保留，但其中的价格、运行结论、成交、HOLD 状态"
         "**不得**按已核实使用。", ""]
    L += [f"- ❌ {p}" for p in result.get("problems") or []]
    L += [f"- ❓ 尚未验证：{p}" for p in result.get("not_verified") or []]
    L += [f"- ⚠️ 需人工核对：{p}" for p in result.get("warnings") or []]
    return L + ["", "---", ""]


def apply_banner(text: str, result: dict) -> str:
    b = banner_lines(result)
    return ("\n".join(b) + "\n" + text) if b else text


def verify_and_mark(text: str, *, run_record: dict, statuses: dict) -> tuple[str, dict]:
    """Never raises: a crash of the check itself is reported as NOT_VERIFIED on top of the brief."""
    try:
        res = verify_brief_text(text, run_record=run_record, statuses=statuses)
    except Exception as e:  # noqa: BLE001
        res = {"status": "NOT_VERIFIED", "problems": [], "warnings": [],
               "not_verified": [f"一致性检查自身失败：{e!r}"]}
    return apply_banner(text, res), res

