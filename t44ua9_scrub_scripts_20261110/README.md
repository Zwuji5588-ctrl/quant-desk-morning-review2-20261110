# Quant Desk (Phase 1) — Paper-only personal AI research desk

**Root:** `/workspace/quant-desk`  
**Timezone for schedules:** `Asia/Shanghai` (Beijing time)  
**Absolute mode:** PAPER ONLY. Read `RULES.md` before every job.

## Layout

```
RULES.md                 # desk rules every job must honor
config/watchlist.yaml    # symbols, capital, costs, risk
data/raw|{processed}/    # OHLCV + calendar; metadata in data/metadata/
db/desk.sqlite           # findings, hypotheses, backtests, audits, paper, jobs
findings/                # Scout JSONL mirrors
strategies/{us,crypto,graveyard}/
paper/{us,crypto}/       # reserved for artifacts; live state in SQLite
real_holdings/           # tracking-only snapshot (NOT paper capital)
logs/jobs/               # per-job logs
reports/                 # briefs + sanity outputs
src/collectors|backtest|paper|common|jobs/
scripts/                 # init, collect, sanity, paper smoke
```

## Setup

```bash
cd /workspace/quant-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_desk.py
python scripts/run_collectors.py
python scripts/sanity_backtest.py   # toy only — forced 淘汰
python scripts/paper_smoke.py
```

## How scheduled jobs should use this desk

All times **Asia/Shanghai**. External scheduler (routines) should `cd /workspace/quant-desk && source .venv/bin/activate` then run:

| Beijing time | Job | Command / behavior |
|---|---|---|
| every 4h | **Scout** | `python -m jobs.scout` (from `src/` on `PYTHONPATH`, or `python src/jobs/scout.py`) — refreshes data, volume anomalies, writes `findings` |
| 03:00 | **Quant + Risk Auditor** | Propose ≤10 hypotheses into `hypotheses`; backtest with `backtest.engine` (fees, 1-bar delay, OOS, walk-forward); audit with `backtest.audit.score_and_verdict` + Monte Carlo ≥1000; verdicts `通过`/`待验证`/`淘汰`; graveyard rejects |
| 05:00 | **Builder + Paper Trader** | Only strategies with score ≥18 **and** verdict `通过`; implement signals; submit via `paper.engine.PaperEngine` (separate US/crypto 10k accounts); enforce kill switches |
| 07:10–07:30 | **Morning brief** | Read DB + latest metadata; write `reports/brief_YYYYMMDD.md` covering market, research, audits, paper fills, risk, anomalies, decisions needed |
| Sun 20:00 | **Weekly review** | Champion vs Challenger stats; costs impact; retired strategies; next-week plan → `reports/weekly_YYYYMMDD.md` |

### Import path

```bash
export PYTHONPATH=/workspace/quant-desk/src:$PYTHONPATH
```

### Data collectors

- **US daily:** `collectors.us_daily` — yfinance primary, Stooq fallback. Delayed free data; metadata flags `delayed=true`.
- **Crypto daily + funding:** `collectors.crypto_daily` — Binance public klines/funding; OKX fallback if Binance geo-blocked. No credentials.
- **Calendar:** `collectors.calendar` — US public holidays via nager.at; earnings/macro left for Scout enrichment with provenance (never invent dates).

### Paper vs real

- Paper: `paper_accounts` / `paper_orders` in SQLite — $10k US + $10k crypto.
- Real holdings: none stored in this repository (removed in t44ua9); the `real_holdings` table is kept empty for schema compatibility. **Never** use real holdings as paper capital.
- Never request API secrets, seeds, or connect Binance / Agentic Wallet for trading.

### Audit bar

Score 1–5 × {OOS Sharpe, max DD, trade count, edge after costs, WF stability}. Keep only **≥18/25** with **通过**. Monte Carlo uses **block bootstrap** (not iid shuffle) to respect loss streaks / vol clustering.

### Phase 1 status

Collectors + toolkit + paper skeleton + DB are built. No Champion strategies yet (expected). Morning briefs will mostly be data + hypotheses until audits pass.
