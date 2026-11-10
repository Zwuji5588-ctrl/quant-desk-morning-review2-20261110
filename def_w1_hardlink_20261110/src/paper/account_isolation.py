"""Per-account cash, positions, reserved funds, and ledger isolation (WP-O).

The WP-N finding: multiple account_id values on the same market shared one
paper_accounts row (UNIQUE(market)) and one paper_positions row
(UNIQUE(market, symbol)). This module rebuilds those tables to
(market, account_id) and applies cash/reserve mutations only to that pair.

Official /workspace/quant-desk/db/desk.sqlite is never migrated.
Ambiguous historical rows abort the migration; nothing is guessed.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Optional

from paper.idempotency import (
    GENESIS_HASH,
    InvalidIdempotencyKey,
    canonical_dumps,
    ledger_hash,
    _utc,
)

OFFICIAL_DESK_DB = Path("/workspace/quant-desk/db/desk.sqlite")


class OfficialDatabaseForbidden(RuntimeError):
    """Refuses to migrate or mutate the formal desk.sqlite."""

    error_type = "OfficialDatabaseForbidden"


class IsolationMigrationBlocked(RuntimeError):
    """Pre-scan found rows that cannot be attributed to an account."""

    error_type = "IsolationMigrationBlocked"


class InvalidAccountId(ValueError):
    """NULL, empty, or whitespace-only account_id."""

    error_type = "InvalidAccountId"


class AccountNotFound(LookupError):
    """No paper_accounts row for (market, account_id). Never auto-creates capital."""

    error_type = "AccountNotFound"


def normalize_account_id(value: Any) -> str:
    if value is None:
        raise InvalidAccountId("account_id is required")
    text = str(value).strip()
    if not text:
        raise InvalidAccountId("account_id must be non-empty")
    return text


def connection_db_path(conn: sqlite3.Connection) -> Optional[Path]:
    rows = conn.execute("PRAGMA database_list").fetchall()
    for r in rows:
        name = r[1] if not isinstance(r, sqlite3.Row) else r["name"]
        file = r[2] if not isinstance(r, sqlite3.Row) else r["file"]
        if name == "main" and file:
            return Path(file).resolve()
    return None


# DEF-W1: identity-based protection of the official desk.sqlite.
# A path comparison alone (resolve()) is defeated by hardlinks: a second directory entry for the same inode
# resolves to a different path. Protection therefore compares the *file identity* (st_dev, st_ino) of every file
# SQLite reports as open on the connection (PRAGMA database_list: main, temp-on-disk and ATTACHed databases)
# with the identity of the official file and of its -wal / -shm sidecars. Whenever identity cannot be
# established, the check fails closed (refuses). There is deliberately no switch, parameter or environment
# variable that allows migrating the official database.
_SIDECARS = ("-wal", "-shm")


def _file_identity(path) -> tuple[int, int]:
    st = os.stat(path)
    return (st.st_dev, st.st_ino)


def _official_identities() -> dict[str, Optional[tuple[int, int]]]:
    """Identity of the official main file and its sidecars. ``None`` = does not exist.

    Any error other than "does not exist" means the identity is uncertain -> OfficialDatabaseForbidden.
    """
    out: dict[str, Optional[tuple[int, int]]] = {}
    for suffix in ("",) + _SIDECARS:
        target = str(OFFICIAL_DESK_DB) + suffix
        try:
            out[suffix] = _file_identity(target)
        except FileNotFoundError:
            out[suffix] = None
        except OSError as exc:
            raise OfficialDatabaseForbidden(
                f"cannot establish identity of official desk.sqlite{suffix} ({exc!r}); failing closed"
            ) from exc
    return out


def _same_identity(a: Optional[tuple[int, int]], b: Optional[tuple[int, int]]) -> bool:
    return a is not None and b is not None and a[0] == b[0] and a[1] == b[1]


def _same_official_path(path) -> bool:
    return Path(path).resolve() == OFFICIAL_DESK_DB.resolve()


def _connection_db_files(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    """(schema name, file) for every on-disk database of the connection. Failure -> fail closed."""
    try:
        rows = conn.execute("PRAGMA database_list").fetchall()
    except Exception as exc:  # noqa: BLE001 - any failure makes the identity uncertain
        raise OfficialDatabaseForbidden(
            f"cannot list databases of the connection ({exc!r}); failing closed"
        ) from exc
    files = []
    for r in rows:
        name, file = r[1], r[2]
        if file:
            files.append((str(name), str(file)))
    return files


def _process_holds_official(official: dict[str, Optional[tuple[int, int]]]) -> bool:
    """TOCTOU mitigation: does this process hold an fd on the official inode (main/-wal/-shm)?

    A connection may have opened the official inode through a path that was renamed/replaced afterwards, in which
    case ``database_list`` no longer leads to the official file. SQLite keeps the original fd, so scanning
    /proc/self/fd catches it. On systems without /proc this mitigation is unavailable (documented limitation).
    """
    targets = {v for v in official.values() if v is not None}
    if not targets:
        return False
    fd_dir = "/proc/self/fd"
    try:
        fds = os.listdir(fd_dir)
    except OSError:
        return False
    for fd in fds:
        try:
            ident = _file_identity(f"{fd_dir}/{fd}")
        except OSError:
            continue
        if ident in targets:
            return True
    return False


def is_official_desk_db(path: Optional[Path]) -> bool:
    """True if ``path`` is (an alias of) the official desk.sqlite; fails closed (True) when uncertain."""
    if path is None:
        return False
    try:
        official = _official_identities()
    except OfficialDatabaseForbidden:
        return True
    if official[""] is None:
        return False
    try:
        if _same_official_path(path):
            return True
    except (OSError, RuntimeError):
        return True
    try:
        ident = _file_identity(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return _same_identity(ident, official[""])


def refuse_official_db(conn: sqlite3.Connection) -> None:
    """Raise OfficialDatabaseForbidden if any database file of ``conn`` is (an alias of) the official desk.sqlite.

    Executes exactly one SQL statement (PRAGMA database_list); everything else is file-system metadata (os.stat).
    """
    official = _official_identities()
    files = _connection_db_files(conn)
    if official[""] is None:
        return
    for name, file in files:
        try:
            ident = _file_identity(file)
        except OSError as exc:
            raise OfficialDatabaseForbidden(
                f"cannot establish identity of database {name!r} ({file}): {exc!r}; failing closed"
            ) from exc
        try:
            same_path = _same_official_path(file)
        except (OSError, RuntimeError) as exc:
            raise OfficialDatabaseForbidden(
                f"cannot resolve database {name!r} ({file}): {exc!r}; failing closed"
            ) from exc
        if same_path or _same_identity(ident, official[""]):
            raise OfficialDatabaseForbidden(
                f"refusing to migrate or mutate official desk.sqlite (database {name!r} = {file})"
            )
        for suffix in _SIDECARS:
            if official[suffix] is None:
                continue
            try:
                side = _file_identity(file + suffix)
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise OfficialDatabaseForbidden(
                    f"cannot establish identity of {file}{suffix}: {exc!r}; failing closed"
                ) from exc
            if _same_identity(side, official[suffix]):
                raise OfficialDatabaseForbidden(
                    f"refusing: {file}{suffix} is the official desk.sqlite{suffix} (database {name!r})"
                )
    if _process_holds_official(official):
        raise OfficialDatabaseForbidden(
            "refusing: this process holds an open descriptor on the official desk.sqlite (or its sidecars); "
            "the identity of the connection cannot be proven; failing closed"
        )


def cols_of(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return row is not None


def unique_index_columns(conn: sqlite3.Connection, table: str) -> list[list[str]]:
    found: list[list[str]] = []
    for idx in conn.execute(f"PRAGMA index_list({table})").fetchall():
        name = idx[1] if not isinstance(idx, sqlite3.Row) else idx["name"]
        uniq = idx[2] if not isinstance(idx, sqlite3.Row) else idx["unique"]
        if not uniq:
            continue
        cols = [
            r[2] if not isinstance(r, sqlite3.Row) else r["name"]
            for r in conn.execute(f"PRAGMA index_info({name})").fetchall()
        ]
        found.append(cols)
    # PRIMARY KEY of WITHOUT ROWID / implicit PK
    pk = [
        r[1]
        for r in conn.execute(f"PRAGMA table_info({table})").fetchall()
        if (r[5] if not isinstance(r, sqlite3.Row) else r["pk"])
    ]
    if pk:
        found.append(pk)
    return found


def has_unique(conn: sqlite3.Connection, table: str, cols: list[str]) -> bool:
    target = list(cols)
    return any(c == target for c in unique_index_columns(conn, table))


def inspect_account_isolation(conn: sqlite3.Connection) -> dict[str, Any]:
    issues: list[str] = []
    report: dict[str, Any] = {"issues": issues, "can_migrate": True, "official": False}
    path = connection_db_path(conn)
    report["db_path"] = str(path) if path else ""
    if is_official_desk_db(path):
        report["official"] = True
        report["can_migrate"] = False
        issues.append("official_desk_sqlite")
        return report
    if not table_exists(conn, "paper_accounts"):
        report["can_migrate"] = False
        issues.append("no_paper_accounts")
        return report

    acct_cols = cols_of(conn, "paper_accounts")
    report["account_columns"] = sorted(acct_cols)
    rows = [dict(r) for r in conn.execute("SELECT * FROM paper_accounts").fetchall()]
    report["n_accounts"] = len(rows)

    if "account_id" not in acct_cols:
        by_m: dict[str, int] = {}
        for r in rows:
            by_m[r["market"]] = by_m.get(r["market"], 0) + 1
        report["accounts_per_market"] = by_m
        extra = {m: n for m, n in by_m.items() if n > 1}
        if extra:
            issues.append("multiple_unattributed_account_rows:" + json.dumps(extra))
            report["can_migrate"] = False
    else:
        empty = [r for r in rows if r.get("account_id") is None or not str(r.get("account_id")).strip()]
        report["n_empty_account_id"] = len(empty)
        if empty:
            # Only safe if each such market has exactly one account row total
            # and no other row already occupies account_id == market.
            for r in empty:
                market = r["market"]
                siblings = [x for x in rows if x["market"] == market]
                occupied = {
                    str(x.get("account_id") or "").strip()
                    for x in siblings
                    if x.get("account_id") is not None and str(x.get("account_id")).strip()
                }
                if len(siblings) != 1 or market in occupied:
                    issues.append(f"ambiguous_empty_account_id:market={market}")
                    report["can_migrate"] = False

    if table_exists(conn, "paper_positions"):
        pos_cols = cols_of(conn, "paper_positions")
        poses = [dict(r) for r in conn.execute("SELECT * FROM paper_positions").fetchall()]
        report["n_positions"] = len(poses)
        if "account_id" not in pos_cols and poses:
            # Attributable only when each position's market has exactly one account
            # (or will have exactly one after assigning account_id = market).
            markets = {p["market"] for p in poses}
            for m in markets:
                if "account_id" in acct_cols:
                    ids = {
                        str(r.get("account_id") or "").strip()
                        for r in rows
                        if r["market"] == m and str(r.get("account_id") or "").strip()
                    }
                    # empty will become market only if exactly one row
                    empty_m = [
                        r for r in rows
                        if r["market"] == m and not str(r.get("account_id") or "").strip()
                    ]
                    if len(ids) > 1 or (len(ids) == 1 and empty_m) or (not ids and len([r for r in rows if r["market"] == m]) > 1):
                        issues.append(f"unattributable_positions:market={m}")
                        report["can_migrate"] = False
                else:
                    n = sum(1 for r in rows if r["market"] == m)
                    if n > 1:
                        issues.append(f"unattributable_positions:market={m}")
                        report["can_migrate"] = False

    report["issues"] = issues
    return report


def _ensure_trigger(conn: sqlite3.Connection, name: str, sql: str) -> None:
    try:
        conn.execute(f"DROP TRIGGER IF EXISTS {name}")
        conn.execute(sql)
    except sqlite3.OperationalError as e:
        if "already exists" not in str(e):
            raise


def _legacy_account_id_for_market(conn: sqlite3.Connection, market: str) -> str:
    """Return the single attributable account_id for a market. Raise if ambiguous."""
    cols = cols_of(conn, "paper_accounts")
    if "account_id" not in cols:
        n = conn.execute("SELECT COUNT(*) AS c FROM paper_accounts WHERE market=?", (market,)).fetchone()
        count = n["c"] if isinstance(n, sqlite3.Row) else n[0]
        if count > 1:
            raise IsolationMigrationBlocked(f"multiple paper_accounts rows for market={market}")
        return market
    rows = [
        dict(r)
        for r in conn.execute("SELECT * FROM paper_accounts WHERE market=?", (market,)).fetchall()
    ]
    nonempty = [str(r["account_id"]).strip() for r in rows if r.get("account_id") and str(r["account_id"]).strip()]
    empty = [r for r in rows if not r.get("account_id") or not str(r["account_id"]).strip()]
    uniq = set(nonempty)
    if len(uniq) == 1 and not empty:
        return next(iter(uniq))
    if len(uniq) == 0 and len(rows) == 1:
        return market
    if len(uniq) == 0 and not rows:
        return market
    raise IsolationMigrationBlocked(f"cannot attribute account_id for market={market}")


def migrate_account_isolation(conn: sqlite3.Connection) -> dict[str, Any]:
    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""
    refuse_official_db(conn)
    result: dict[str, Any] = {"status": "ok", "rebuilt": [], "issues": []}
    inspect = inspect_account_isolation(conn)
    result["inspect"] = inspect
    result["issues"] = inspect["issues"]
    if not inspect["can_migrate"]:
        result["status"] = "blocked"
        raise IsolationMigrationBlocked("isolation migration blocked: " + "; ".join(inspect["issues"]))

    started = False
    fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    # SQLite ignores foreign_keys changes inside a transaction.
    if not conn.in_transaction:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN IMMEDIATE")
        started = True
    try:
        # DEF-W1: re-check identity while holding the write lock, before the first write (TOCTOU).
        refuse_official_db(conn)
        _migrate_accounts_table(conn, result)
        _migrate_positions_table(conn, result)
        _migrate_equity_curve(conn, result)
        _migrate_ledger_tips(conn, result)
        _ensure_order_reserved_column(conn)
        _ensure_account_events(conn)
        _install_isolation_triggers(conn)
        if started and conn.in_transaction:
            conn.commit()
        if not conn.in_transaction:
            conn.execute(f"PRAGMA foreign_keys={'ON' if fk else 'OFF'}")
    except Exception:
        if started and conn.in_transaction:
            try:
                conn.rollback()
            except Exception:
                pass
        if not conn.in_transaction:
            try:
                conn.execute(f"PRAGMA foreign_keys={'ON' if fk else 'OFF'}")
            except Exception:
                pass
        raise
    return result


def _migrate_accounts_table(conn: sqlite3.Connection, result: dict) -> None:
    cols = cols_of(conn, "paper_accounts")
    need_rebuild = ("account_id" not in cols) or (not has_unique(conn, "paper_accounts", ["market", "account_id"]))
    if "reserved_cash" not in cols and not need_rebuild:
        conn.execute("ALTER TABLE paper_accounts ADD COLUMN reserved_cash REAL NOT NULL DEFAULT 0")
        cols = cols_of(conn, "paper_accounts")
    if not need_rebuild:
        return
    conn.execute(
        """CREATE TABLE paper_accounts_wpo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            market TEXT NOT NULL,
            account_id TEXT NOT NULL,
            currency TEXT NOT NULL,
            initial_capital REAL NOT NULL,
            cash REAL NOT NULL,
            reserved_cash REAL NOT NULL DEFAULT 0,
            equity REAL NOT NULL,
            peak_equity REAL NOT NULL,
            status TEXT DEFAULT 'active',
            updated_at_utc TEXT NOT NULL,
            notes TEXT,
            UNIQUE(market, account_id)
        )"""
    )
    old = [dict(r) for r in conn.execute("SELECT * FROM paper_accounts").fetchall()]
    for r in old:
        aid = r.get("account_id")
        if aid is None or not str(aid).strip():
            aid = r["market"]
        else:
            aid = str(aid).strip()
        reserved = float(r["reserved_cash"]) if "reserved_cash" in r and r["reserved_cash"] is not None else 0.0
        conn.execute(
            """INSERT INTO paper_accounts_wpo
               (id, market, account_id, currency, initial_capital, cash, reserved_cash,
                equity, peak_equity, status, updated_at_utc, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                r["id"], r["market"], aid, r["currency"], r["initial_capital"], r["cash"],
                reserved, r["equity"], r["peak_equity"], r.get("status") or "active",
                r["updated_at_utc"], r.get("notes"),
            ),
        )
    conn.execute("DROP TABLE paper_accounts")
    conn.execute("ALTER TABLE paper_accounts_wpo RENAME TO paper_accounts")
    result["rebuilt"].append("paper_accounts")


def _migrate_positions_table(conn: sqlite3.Connection, result: dict) -> None:
    if not table_exists(conn, "paper_positions"):
        return
    cols = cols_of(conn, "paper_positions")
    need = ("account_id" not in cols) or (not has_unique(conn, "paper_positions", ["market", "account_id", "symbol"]))
    if not need:
        return
    conn.execute(
        """CREATE TABLE paper_positions_wpo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            market TEXT NOT NULL,
            account_id TEXT NOT NULL,
            symbol TEXT NOT NULL,
            qty REAL NOT NULL,
            avg_price REAL NOT NULL,
            opened_at_utc TEXT,
            strategy_id INTEGER,
            UNIQUE(market, account_id, symbol)
        )"""
    )
    for r in conn.execute("SELECT * FROM paper_positions").fetchall():
        d = dict(r)
        if d.get("account_id") and str(d["account_id"]).strip():
            aid = str(d["account_id"]).strip()
        else:
            aid = _legacy_account_id_for_market(conn, d["market"])
        conn.execute(
            """INSERT INTO paper_positions_wpo
               (id, market, account_id, symbol, qty, avg_price, opened_at_utc, strategy_id)
               VALUES (?,?,?,?,?,?,?,?)""",
            (d["id"], d["market"], aid, d["symbol"], d["qty"], d["avg_price"],
             d.get("opened_at_utc"), d.get("strategy_id")),
        )
    conn.execute("DROP TABLE paper_positions")
    conn.execute("ALTER TABLE paper_positions_wpo RENAME TO paper_positions")
    result["rebuilt"].append("paper_positions")


def _migrate_equity_curve(conn: sqlite3.Connection, result: dict) -> None:
    if not table_exists(conn, "paper_equity_curve"):
        return
    cols = cols_of(conn, "paper_equity_curve")
    if "account_id" in cols:
        return
    conn.execute(
        """CREATE TABLE paper_equity_curve_wpo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            market TEXT NOT NULL,
            account_id TEXT NOT NULL,
            ts_utc TEXT NOT NULL,
            cash REAL,
            equity REAL,
            drawdown_pct REAL
        )"""
    )
    for r in conn.execute("SELECT * FROM paper_equity_curve").fetchall():
        d = dict(r)
        aid = _legacy_account_id_for_market(conn, d["market"])
        conn.execute(
            """INSERT INTO paper_equity_curve_wpo
               (id, market, account_id, ts_utc, cash, equity, drawdown_pct)
               VALUES (?,?,?,?,?,?,?)""",
            (d["id"], d["market"], aid, d["ts_utc"], d.get("cash"), d.get("equity"), d.get("drawdown_pct")),
        )
    conn.execute("DROP TABLE paper_equity_curve")
    conn.execute("ALTER TABLE paper_equity_curve_wpo RENAME TO paper_equity_curve")
    result["rebuilt"].append("paper_equity_curve")


def _migrate_ledger_tips(conn: sqlite3.Connection, result: dict) -> None:
    if not table_exists(conn, "paper_ledger_tips"):
        conn.execute(
            """CREATE TABLE paper_ledger_tips (
                   market TEXT NOT NULL,
                   account_id TEXT NOT NULL,
                   tip_hash TEXT NOT NULL,
                   updated_at_utc TEXT NOT NULL,
                   PRIMARY KEY(market, account_id)
               )"""
        )
        result["rebuilt"].append("paper_ledger_tips")
        return
    cols = cols_of(conn, "paper_ledger_tips")
    if "account_id" in cols and has_unique(conn, "paper_ledger_tips", ["market", "account_id"]):
        return
    conn.execute(
        """CREATE TABLE paper_ledger_tips_wpo (
               market TEXT NOT NULL,
               account_id TEXT NOT NULL,
               tip_hash TEXT NOT NULL,
               updated_at_utc TEXT NOT NULL,
               PRIMARY KEY(market, account_id)
           )"""
    )
    for r in conn.execute("SELECT * FROM paper_ledger_tips").fetchall():
        d = dict(r)
        aid = str(d["account_id"]).strip() if d.get("account_id") and str(d.get("account_id")).strip() else d["market"]
        conn.execute(
            """INSERT OR IGNORE INTO paper_ledger_tips_wpo(market, account_id, tip_hash, updated_at_utc)
               VALUES (?,?,?,?)""",
            (d["market"], aid, d["tip_hash"], d["updated_at_utc"]),
        )
    conn.execute("DROP TABLE paper_ledger_tips")
    conn.execute("ALTER TABLE paper_ledger_tips_wpo RENAME TO paper_ledger_tips")
    result["rebuilt"].append("paper_ledger_tips")


def _ensure_order_reserved_column(conn: sqlite3.Connection) -> None:
    if table_exists(conn, "paper_orders") and "reserved_cash" not in cols_of(conn, "paper_orders"):
        conn.execute("ALTER TABLE paper_orders ADD COLUMN reserved_cash REAL NOT NULL DEFAULT 0")


def _ensure_account_events(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS paper_account_events (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               created_at_utc TEXT NOT NULL,
               market TEXT NOT NULL,
               account_id TEXT NOT NULL,
               order_id INTEGER,
               event_type TEXT NOT NULL,
               cash_delta REAL NOT NULL,
               reserved_delta REAL NOT NULL,
               cash_after REAL NOT NULL,
               reserved_after REAL NOT NULL,
               prev_hash TEXT NOT NULL,
               event_hash TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE INDEX IF NOT EXISTS idx_paper_account_events_acct
           ON paper_account_events(market, account_id, id)"""
    )


def _install_isolation_triggers(conn: sqlite3.Connection) -> None:
    _ensure_trigger(
        conn,
        "trg_paper_accounts_id_ins",
        """CREATE TRIGGER trg_paper_accounts_id_ins
           BEFORE INSERT ON paper_accounts
           BEGIN
             SELECT CASE
               WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                 THEN RAISE(ABORT, 'account_id must be non-empty')
               WHEN NEW.reserved_cash < 0
                 THEN RAISE(ABORT, 'reserved_cash must be >= 0')
               WHEN NEW.cash < -1e-9
                 THEN RAISE(ABORT, 'cash must be >= 0')
               WHEN NEW.reserved_cash > NEW.cash + 1e-9
                 THEN RAISE(ABORT, 'reserved_cash cannot exceed cash')
             END;
           END""",
    )
    _ensure_trigger(
        conn,
        "trg_paper_accounts_id_upd",
        """CREATE TRIGGER trg_paper_accounts_id_upd
           BEFORE UPDATE ON paper_accounts
           BEGIN
             SELECT CASE
               WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                 THEN RAISE(ABORT, 'account_id must be non-empty')
               WHEN NEW.reserved_cash < 0
                 THEN RAISE(ABORT, 'reserved_cash must be >= 0')
               WHEN NEW.cash < -1e-9
                 THEN RAISE(ABORT, 'cash must be >= 0')
               WHEN NEW.reserved_cash > NEW.cash + 1e-9
                 THEN RAISE(ABORT, 'reserved_cash cannot exceed cash')
             END;
           END""",
    )
    if table_exists(conn, "paper_positions"):
        _ensure_trigger(
            conn,
            "trg_paper_positions_acct_ins",
            """CREATE TRIGGER trg_paper_positions_acct_ins
               BEFORE INSERT ON paper_positions
               BEGIN
                 SELECT CASE
                   WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                     THEN RAISE(ABORT, 'account_id must be non-empty')
                   WHEN NOT EXISTS (
                     SELECT 1 FROM paper_accounts
                     WHERE market=NEW.market AND account_id=NEW.account_id
                   ) THEN RAISE(ABORT, 'position account does not exist')
                 END;
               END""",
        )
        _ensure_trigger(
            conn,
            "trg_paper_positions_acct_upd",
            """CREATE TRIGGER trg_paper_positions_acct_upd
               BEFORE UPDATE ON paper_positions
               BEGIN
                 SELECT CASE
                   WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                     THEN RAISE(ABORT, 'account_id must be non-empty')
                   WHEN NOT EXISTS (
                     SELECT 1 FROM paper_accounts
                     WHERE market=NEW.market AND account_id=NEW.account_id
                   ) THEN RAISE(ABORT, 'position account does not exist')
                 END;
               END""",
        )
    if table_exists(conn, "paper_orders") and "account_id" in cols_of(conn, "paper_orders"):
        _ensure_trigger(
            conn,
            "trg_paper_orders_acct_exists_ins",
            """CREATE TRIGGER trg_paper_orders_acct_exists_ins
               BEFORE INSERT ON paper_orders
               BEGIN
                 SELECT CASE
                   WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                     THEN RAISE(ABORT, 'account_id must be non-empty')
                   WHEN NOT EXISTS (
                     SELECT 1 FROM paper_accounts
                     WHERE market=NEW.market AND account_id=NEW.account_id
                   ) THEN RAISE(ABORT, 'order account does not exist')
                 END;
               END""",
        )
        _ensure_trigger(
            conn,
            "trg_paper_orders_acct_exists_upd",
            """CREATE TRIGGER trg_paper_orders_acct_exists_upd
               BEFORE UPDATE ON paper_orders
               BEGIN
                 SELECT CASE
                   WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                     THEN RAISE(ABORT, 'account_id must be non-empty')
                   WHEN NOT EXISTS (
                     SELECT 1 FROM paper_accounts
                     WHERE market=NEW.market AND account_id=NEW.account_id
                   ) THEN RAISE(ABORT, 'order account does not exist')
                 END;
               END""",
        )
    if table_exists(conn, "paper_equity_curve"):
        _ensure_trigger(
            conn,
            "trg_paper_equity_acct_ins",
            """CREATE TRIGGER trg_paper_equity_acct_ins
               BEFORE INSERT ON paper_equity_curve
               BEGIN
                 SELECT CASE
                   WHEN NEW.account_id IS NULL OR trim(NEW.account_id) = ''
                     THEN RAISE(ABORT, 'account_id must be non-empty')
                 END;
               END""",
        )


def fetch_account(conn: sqlite3.Connection, market: str, account_id: str) -> dict[str, Any]:
    aid = normalize_account_id(account_id)
    row = conn.execute(
        "SELECT * FROM paper_accounts WHERE market=? AND account_id=?",
        (market, aid),
    ).fetchone()
    if not row:
        raise AccountNotFound(f"no paper account for market={market} account_id={aid}")
    return dict(row)


def available_cash(acct: dict[str, Any]) -> float:
    return float(acct["cash"]) - float(acct.get("reserved_cash") or 0)


def ensure_paper_account(
    conn: sqlite3.Connection,
    market: str,
    account_id: str,
    capital: float,
    *,
    currency: str = "USD",
    notes: str = "WP-O isolated simulated account; not transferred from any other book",
) -> dict[str, Any]:
    """Create an independent book with its own capital. Never debits another account."""
    refuse_official_db(conn)
    in_txn = conn.in_transaction
    migrate_account_isolation(conn)
    aid = normalize_account_id(account_id)
    existing = conn.execute(
        "SELECT * FROM paper_accounts WHERE market=? AND account_id=?",
        (market, aid),
    ).fetchone()
    if existing:
        return dict(existing)
    now = _utc()
    conn.execute(
        """INSERT INTO paper_accounts
           (market, account_id, currency, initial_capital, cash, reserved_cash,
            equity, peak_equity, status, updated_at_utc, notes)
           VALUES (?,?,?,?,?,?,?,?, 'active', ?, ?)""",
        (market, aid, currency, float(capital), float(capital), 0.0,
         float(capital), float(capital), now, notes),
    )
    acct = fetch_account(conn, market, aid)
    record_account_event(
        conn, market, aid, None, "seed",
        cash_delta=float(capital), reserved_delta=0.0, acct=acct,
    )
    if not in_txn and conn.in_transaction:
        conn.commit()
    return acct


def account_event_tip(conn: sqlite3.Connection, market: str, account_id: str) -> str:
    row = conn.execute(
        """SELECT event_hash FROM paper_account_events
           WHERE market=? AND account_id=? ORDER BY id DESC LIMIT 1""",
        (market, account_id),
    ).fetchone()
    return row["event_hash"] if row else GENESIS_HASH


def record_account_event(
    conn: sqlite3.Connection,
    market: str,
    account_id: str,
    order_id: Optional[int],
    event_type: str,
    *,
    cash_delta: float,
    reserved_delta: float,
    acct: dict[str, Any],
) -> dict[str, Any]:
    prev = account_event_tip(conn, market, account_id)
    rec = {
        "market": market,
        "account_id": account_id,
        "order_id": order_id,
        "event_type": event_type,
        "cash_delta": float(cash_delta),
        "reserved_delta": float(reserved_delta),
        "cash_after": float(acct["cash"]),
        "reserved_after": float(acct.get("reserved_cash") or 0),
    }
    h = ledger_hash(prev, rec)
    now = _utc()
    conn.execute(
        """INSERT INTO paper_account_events
           (created_at_utc, market, account_id, order_id, event_type,
            cash_delta, reserved_delta, cash_after, reserved_after, prev_hash, event_hash)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (now, market, account_id, order_id, event_type,
         rec["cash_delta"], rec["reserved_delta"], rec["cash_after"], rec["reserved_after"],
         prev, h),
    )
    rec.update({"prev_hash": prev, "event_hash": h, "created_at_utc": now})
    return rec


def adjust_reserved(
    conn: sqlite3.Connection,
    market: str,
    account_id: str,
    delta: float,
    *,
    order_id: Optional[int] = None,
    event_type: str = "reserve",
) -> dict[str, Any]:
    if abs(float(delta)) < 1e-15:
        return fetch_account(conn, market, account_id)
    acct = fetch_account(conn, market, account_id)
    new_reserved = float(acct["reserved_cash"]) + float(delta)
    if new_reserved < -1e-9:
        raise sqlite3.IntegrityError("reserved_cash would go negative")
    if new_reserved > float(acct["cash"]) + 1e-9:
        raise sqlite3.IntegrityError("reserved_cash would exceed cash")
    now = _utc()
    conn.execute(
        """UPDATE paper_accounts SET reserved_cash=?, updated_at_utc=?
           WHERE market=? AND account_id=?""",
        (max(0.0, new_reserved), now, market, account_id),
    )
    acct = fetch_account(conn, market, account_id)
    record_account_event(
        conn, market, account_id, order_id, event_type,
        cash_delta=0.0, reserved_delta=float(delta), acct=acct,
    )
    return acct


def apply_settled_cash(
    conn: sqlite3.Connection,
    market: str,
    account_id: str,
    cash_delta: float,
    *,
    order_id: Optional[int] = None,
    event_type: str = "fill",
    equity: Optional[float] = None,
    peak_equity: Optional[float] = None,
) -> dict[str, Any]:
    acct = fetch_account(conn, market, account_id)
    new_cash = float(acct["cash"]) + float(cash_delta)
    if new_cash < -1e-9:
        raise sqlite3.IntegrityError("cash would go negative")
    reserved = float(acct["reserved_cash"])
    if reserved > new_cash + 1e-9:
        # Should have released reserve before reducing cash below it.
        raise sqlite3.IntegrityError("cash would fall below reserved_cash")
    now = _utc()
    new_equity = float(equity) if equity is not None else float(acct["equity"]) + float(cash_delta)
    new_peak = max(float(acct["peak_equity"]), new_equity if peak_equity is None else float(peak_equity))
    conn.execute(
        """UPDATE paper_accounts
           SET cash=?, equity=?, peak_equity=?, updated_at_utc=?
           WHERE market=? AND account_id=?""",
        (new_cash, new_equity, new_peak, now, market, account_id),
    )
    acct = fetch_account(conn, market, account_id)
    record_account_event(
        conn, market, account_id, order_id, event_type,
        cash_delta=float(cash_delta), reserved_delta=0.0, acct=acct,
    )
    return acct
