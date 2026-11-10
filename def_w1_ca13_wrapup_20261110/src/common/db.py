"""SQLite schema for strategies, findings, paper accounts, orders, real holdings, job runs."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from .paths import PATHS, ensure_layout

DB_PATH = PATHS["db"] / "desk.sqlite"

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at_utc TEXT NOT NULL,
    market TEXT,                 -- us | crypto | macro | both
    symbol TEXT,
    category TEXT,               -- volume_anomaly | news | earnings | funding | risk | other
    title TEXT NOT NULL,
    body TEXT,
    source TEXT,
    source_time TEXT,
    confidence TEXT,             -- confirmed | rumor | model
    actionable INTEGER DEFAULT 0,
    job_run_id INTEGER
);

CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at_utc TEXT NOT NULL,
    market TEXT NOT NULL,        -- us | crypto
    name TEXT NOT NULL,
    logic TEXT,
    entry_rules TEXT,
    exit_rules TEXT,
    holding_period TEXT,
    regime TEXT,
    data_requirements TEXT,
    cost_assumptions TEXT,
    failure_modes TEXT,
    status TEXT DEFAULT 'proposed',  -- proposed | backtested | audited | paper | retired
    code_version TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS backtests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hypothesis_id INTEGER NOT NULL,
    run_at_utc TEXT NOT NULL,
    market TEXT NOT NULL,
    params_json TEXT,
    data_version TEXT,
    is_oos INTEGER DEFAULT 0,
    sharpe REAL,
    max_drawdown REAL,
    trade_count INTEGER,
    edge_after_costs REAL,
    total_return REAL,
    buy_hold_return REAL,
    metrics_json TEXT,
    artifact_path TEXT,
    FOREIGN KEY(hypothesis_id) REFERENCES hypotheses(id)
);

CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hypothesis_id INTEGER NOT NULL,
    backtest_id INTEGER,
    audited_at_utc TEXT NOT NULL,
    score_oos_sharpe INTEGER,
    score_max_dd INTEGER,
    score_trade_count INTEGER,
    score_edge_after_costs INTEGER,
    score_walk_forward INTEGER,
    score_total INTEGER,
    verdict TEXT NOT NULL,       -- 通过 | 待验证 | 淘汰
    issues_json TEXT,
    monte_carlo_json TEXT,
    notes TEXT,
    FOREIGN KEY(hypothesis_id) REFERENCES hypotheses(id),
    FOREIGN KEY(backtest_id) REFERENCES backtests(id)
);

CREATE TABLE IF NOT EXISTS graveyard (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hypothesis_id INTEGER NOT NULL,
    retired_at_utc TEXT NOT NULL,
    reason TEXT,
    audit_id INTEGER,
    FOREIGN KEY(hypothesis_id) REFERENCES hypotheses(id)
);

CREATE TABLE IF NOT EXISTS paper_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL,         -- us | crypto
    account_id TEXT NOT NULL,     -- independent book within a market
    currency TEXT NOT NULL,
    initial_capital REAL NOT NULL,
    cash REAL NOT NULL,
    reserved_cash REAL NOT NULL DEFAULT 0,
    equity REAL NOT NULL,
    peak_equity REAL NOT NULL,
    status TEXT DEFAULT 'active', -- active | paused_daily_loss | stopped_drawdown | kill_switch
    updated_at_utc TEXT NOT NULL,
    notes TEXT,
    UNIQUE(market, account_id)
);

CREATE TABLE IF NOT EXISTS paper_positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL,
    account_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    qty REAL NOT NULL,
    avg_price REAL NOT NULL,
    opened_at_utc TEXT,
    strategy_id INTEGER,
    UNIQUE(market, account_id, symbol)
);

CREATE TABLE IF NOT EXISTS paper_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,           -- buy | sell
    order_type TEXT NOT NULL,     -- market | limit
    qty REAL NOT NULL,
    limit_price REAL,
    fill_price REAL,
    filled_qty REAL DEFAULT 0,
    status TEXT NOT NULL,         -- pending | filled | partial | rejected | canceled
    fee REAL DEFAULT 0,
    spread_cost REAL DEFAULT 0,
    slippage_cost REAL DEFAULT 0,
    strategy_id INTEGER,
    reason TEXT,
    created_at_utc TEXT NOT NULL,
    filled_at_utc TEXT,
    meta_json TEXT
);

CREATE TABLE IF NOT EXISTS paper_equity_curve (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL,
    account_id TEXT NOT NULL,
    ts_utc TEXT NOT NULL,
    cash REAL,
    equity REAL,
    drawdown_pct REAL
);

CREATE TABLE IF NOT EXISTS real_holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    captured_at_utc TEXT NOT NULL,
    asset TEXT NOT NULL,
    quantity REAL NOT NULL,
    approx_cny REAL,
    venue TEXT,                   -- binance_spot | binance_stocks | other
    notes TEXT
);

CREATE TABLE IF NOT EXISTS job_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_name TEXT NOT NULL,
    started_at_utc TEXT NOT NULL,
    finished_at_utc TEXT,
    status TEXT,                  -- running | ok | error
    message TEXT,
    details_json TEXT
);

CREATE TABLE IF NOT EXISTS data_conflicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at_utc TEXT NOT NULL,
    market TEXT,
    symbol TEXT,
    source_a TEXT,
    source_b TEXT,
    description TEXT
);
"""


def get_conn(
    db_path: Optional[Path] = None,
    *,
    timeout: float = 30.0,
    check_same_thread: bool = True,
) -> sqlite3.Connection:
    ensure_layout()
    path = Path(db_path) if db_path else DB_PATH
    conn = sqlite3.connect(str(path), timeout=timeout, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db(db_path: Optional[Path] = None) -> Path:
    path = Path(db_path) if db_path else DB_PATH
    ensure_layout()
    conn = get_conn(path)
    try:
        # DEF-W1 CA-1: refuse the official desk.sqlite (path / hardlink alias / sidecars / uncertain identity)
        # before executescript(SCHEMA) (CREATE ..., PRAGMA journal_mode=WAL) or any migration writes.
        # Not wrapped in ``except ImportError``: if the guard cannot be imported, init_db fails closed.
        from paper.account_isolation import refuse_official_db
        refuse_official_db(conn)
        conn.executescript(SCHEMA)
        try:
            from paper.idempotency import migrate_paper_idempotency
            migrate_paper_idempotency(conn)
        except ImportError:
            pass
        try:
            from paper.account_isolation import migrate_account_isolation
            migrate_account_isolation(conn)
        except ImportError:
            pass
        conn.commit()
    finally:
        conn.close()
    return path


def seed_paper_accounts(conn: sqlite3.Connection, us_capital: float = 10000.0, crypto_capital: float = 10000.0) -> None:
    from datetime import datetime, timezone

    try:
        from paper.account_isolation import migrate_account_isolation
        migrate_account_isolation(conn)
    except ImportError:
        pass
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    for market, cap in (("us", us_capital), ("crypto", crypto_capital)):
        existing = conn.execute(
            "SELECT id FROM paper_accounts WHERE market=? AND account_id=?",
            (market, market),
        ).fetchone()
        if existing:
            continue
        conn.execute(
            """INSERT INTO paper_accounts
               (market, account_id, currency, initial_capital, cash, reserved_cash,
                equity, peak_equity, status, updated_at_utc, notes)
               VALUES (?, ?, 'USD', ?, ?, 0, ?, ?, 'active', ?, 'Phase-1 seed; paper only')""",
            (market, market, cap, cap, cap, cap, now),
        )
    conn.commit()


class RealHoldingsSeedRemoved(RuntimeError):
    """seed_real_holdings no longer contains or writes any holdings data (t44ua8)."""


def seed_real_holdings(conn: sqlite3.Connection) -> None:
    """Removed (t44ua8): the hard-coded real-holdings snapshot was deleted from the source.

    Fails closed: raises RealHoldingsSeedRemoved and writes nothing (no statement is executed on ``conn``).
    No replacement or placeholder data is provided. The ``real_holdings`` table stays in SCHEMA; tracking
    data, if ever needed, must come from an explicitly authorised, user-provided source - never from code.
    """
    raise RealHoldingsSeedRemoved(
        "seed_real_holdings was removed: no hard-coded holdings exist in the source; nothing was written"
    )
