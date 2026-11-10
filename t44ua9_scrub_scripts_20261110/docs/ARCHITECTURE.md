# Quant Desk architecture

- Generated: **2026-11-05 17:00:59 PST** (`2026-11-06T01:00:59+00:00`)
- Authorization: t24u handoff (documentation only)
- Desk root: `/workspace/quant-desk`
- Git HEAD at generation: `5eed9eeed856da3a1a667b36de1e741db421aa98`

This document describes the **as-built** paper-only research desk. It does not change trading logic, gates, locks, or ledgers.

## 1. Purpose and hard boundary

Personal AI research + paper simulation desk for US equities (NVDA, SPY, QQQ, MSFT) and crypto spot (BTC, ETH, BNB).

**PAPER ONLY.** Real trading permissions, deposits, transfers, swaps, and live orders are forbidden unless the owner gives a later explicit approval. Never request seed phrases, private keys, OTPs, or API secrets.

Two paper accounts are seeded at **10,000 USD** each (US and crypto) and are kept **flat** until an audited `通过` signal exists. Owner's real holdings are **not** stored in this repository (removed in t44ua9) and are **not** paper capital.

## 2. Roles (data flow)

```
Scout (collect + findings)
    -> Quant (hypotheses, backtests, DSR/PBO)
        -> Risk Auditor (independent score/verdict, Monte Carlo)
            -> Builder (gated paper execution)   [CURRENTLY ON operator HOLD]
                -> Paper Trader / hash-chained ledgers
                    -> Morning brief / weekly review
```

| Role | Typical Beijing time | Code | Allowed writes |
|---|---|---|---|
| Scout | every 4h (04:00 / 08:00 highlighted) | `src/jobs/scout.py`, `scripts/run_collectors.py` | market data under flock + atomic replace; findings JSONL; not formal ledgers |
| Quant + Risk Auditor | 03:00 | `src/jobs/quant_auditor.py`, `scripts/nightly_quant_audit.py`, `src/backtest/*` | hypotheses, backtests, audits, graveyard; no live fills |
| Builder + Paper | 06:30 (`sched_v2_0630`) | **only** `.venv/bin/python scripts/run_builder_gated.py` | formal ledgers **if and only if** CG_v1 passes **and** HOLD is not blocking. **Currently HOLD.** |
| Morning brief | 07:10–07:30 | `src/jobs/morning_brief.py`, `scripts/save_brief.py` | `reports/brief_*.md` |
| Weekly review | Sun 20:00 | `src/jobs/weekly_review.py` | `reports/weekly_*.md` |

External product routines (Grok Bot) invoke these commands. The exact routine list is **not fully enumerable from git alone** (WP-A).

## 3. Directory layout

- `RULES.md` — standing desk rules (read before any job)
- `config/watchlist.yaml` — symbols, capital, costs, risk
- `data/raw|processed|metadata|raw_archive|snapshots` — OHLCV + calendar + provenance
- `db/desk.sqlite` — findings, hypotheses, backtests, audits, paper accounts, jobs
- `findings/` — Scout JSONL mirrors
- `strategies/` — research artifacts / graveyard
- `paper/` — reserved artifact dirs; live paper state is in SQLite
- `real_holdings/` — tracking snapshot only
- `src/collectors|backtest|paper|common|jobs|strategies`
- `scripts/` — gated entry, gates, tests, collectors
- `reports/` — briefs, phase3 ledgers, ISS registry, handoff
- `docs/` — this file, QUICKSTART, RUNBOOK, RECOVERY

Write ownership for US OHLCV is documented in `docs/DATA_WRITE_OWNERSHIP.md`.

## 4. Data plane

- **US daily primary:** yfinance (delayed free data; metadata `delayed=true`).
- **US second source:** Nasdaq public historical API; SPY must use `assetclass=etf` (stocks asset class can return null — WP-C finding).
- **Session calendar:** `exchange_calendars==4.13.2` (XNYS). Pin this version.
- **Dual-source fill rule:** Nasdaq vs yfinance open/close tolerance **0.10%**. Missing / null / discontinuous / out-of-tolerance => `WAITING_DATA`. Volume for Nov-4 readiness required two live samples ≥30 minutes apart.
- **Crypto:** Binance public spot klines/funding; this box often receives HTTP 451, then OKX public candles are the free fallback. No credentials.
- **Writes:** `src/common/atomic_io.py` — flock, archive raw bytes + sha256, temp+fsync+replace.

## 5. Research / risk plane

- Promotion bar: audit score ≥18/25 **and** verdict `通过`, **and** DSR gate **≥ 0.95**. Do not lower DSR to pass a strategy. Do not pick filters after seeing forward results.
- Multiple-testing toolkit: DSR, PBO/CSCV, walk-forward, block bootstrap, Holm/BH (see `src/backtest/multiple_testing.py`).
- 1% risk sizing with **2×ATR(14)** initial stop estimate. Wording required: this is an **initial estimated price risk, not a guaranteed maximum loss** (gaps can exceed it — 2026-11-05 stress audit).
- Additional paper limits: 2% daily-loss pause, 10% drawdown stop, kill switch.
- A/B/C bear-market filter versions are **Challengers**, never declared winners from a single event or small sample.

## 6. Execution / integrity plane

- **CG_v1** (`scripts/continuity_gate.py`) — mandatory pre-run continuity gate, registered outside locked strategy code. Latest registered `gate_code_hash` = `523e1694e663f787a8b50acd9f1e09c9dc257142ad196eda6aae6bf5b7c5fc42`.
- **ER_v1** — allowed formal Builder entry is `.venv/bin/python scripts/run_builder_gated.py`. Guard: `scripts/qd_ledger_guard.py` installed as a venv `.pth`. Ledger files may be chmod'd read-only by `scripts/ledger_perms.py`.
- **operator HOLD** — `reports/phase3k/hold_registry.jsonl`. A single `HOLD` row (pt12u). Only the owner may later append `RELEASED` in chat-approved process. Code hard-stop is **not** complete by itself (HOLD is process + registry + gated wrapper).
- **Execution lock** — `execution_lock_hash()` over `src/strategies/signals.py`, `src/backtest/engine.py`, `src/backtest/costs.py` using `relpath + NUL + raw bytes + NUL`. Registered value `2e6d0bbd6654922d6433feaef61fbafec20060f5d66938fb64c110b35194bb77` **matches** official recompute (ISS-0011 false-alarm on a wrong algorithm is preserved, not described as source drift).
- **Ledgers** — hash-chained JSONL. Ten logical versions (Line-1 NVDA/SPY full share `forward_chain.jsonl`; Challenger full + five risk1 chains). Phase 3k 28-file snapshot is the integrity baseline.
- Known local limits (ISS-0004 / ISS-0012): `python -S` skips site `.pth` (proven on TEMP copies); same OS user can chmod or remove the guard. **Not OS isolation.** Do not re-test bypasses on real ledgers.

## 7. Current operating state (at handoff generation)

- HOLD = **HOLD** (RELEASE count = 0)
- Formal scheduled success (all-10 PROCESSED) = **0**
- Formal scheduled runs = 2, both `WAITING_DATA` ×10
- 8 pending Nov-3 signal / Nov-4 open buys still `pending_next_open`
- Paper accounts: cash = equity = 10000 USD, positions empty, paper_orders = 0
- First auditable formal paper-sim success has **not** occurred

See `reports/phase3_handoff/FINAL_HANDOFF_20261105T170059.md` for the catalog of evidence.
