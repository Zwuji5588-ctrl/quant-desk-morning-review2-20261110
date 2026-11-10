#!/usr/bin/env python3
"""t44ua6 independent 16-thread stress (synthetic DB only; stdlib + system under test; no helper of the fix).

16 threads, each: own PaperEngine (own connection) on ONE shared synthetic desk DB in a new /tmp dir, own account
(created beforehand through ensure_paper_account), N submits with unique keys + one consistency report.
Every call into migrate_account_isolation is timed by wrapping the name bound in paper.engine and paper.order_txn.
Any OfficialDatabaseForbidden here is a FALSE refusal (independent DB, no caller transaction, no hardlinks).
usage: ca_stress16.py SRC_ROOT LABEL OUT_JSON [ROUNDS] [N_PER_THREAD]
"""
import json, os, shutil, statistics, sys, tempfile, threading, time, traceback
from pathlib import Path

SRC_ROOT, LABEL, OUT = sys.argv[1:4]
ROUNDS = int(sys.argv[4]) if len(sys.argv) > 4 else 3
N = int(sys.argv[5]) if len(sys.argv) > 5 else 10
THREADS = 16
sys.path.insert(0, str(Path(SRC_ROOT) / "src"))
import paper.account_isolation as AI                       # noqa: E402
import paper.engine as ENG                                 # noqa: E402
import paper.order_txn as OT                               # noqa: E402
from common.db import get_conn, init_db, seed_paper_accounts   # noqa: E402

real_migrate = AI.migrate_account_isolation
lat, lock = [], threading.Lock()
outcomes = {"migrate_calls": 0, "migrate_refused": 0, "migrate_other_error": 0}


def timed(conn):
    t0 = time.perf_counter()
    try:
        return real_migrate(conn)
    except AI.OfficialDatabaseForbidden:
        with lock:
            outcomes["migrate_refused"] += 1
        raise
    except Exception:
        with lock:
            outcomes["migrate_other_error"] += 1
        raise
    finally:
        dt = time.perf_counter() - t0
        with lock:
            lat.append(dt); outcomes["migrate_calls"] += 1


ENG.migrate_account_isolation = timed
OT.migrate_account_isolation = timed
rounds = []
for r in range(ROUNDS):
    root = Path(tempfile.mkdtemp(prefix="ca_stress_", dir="/tmp"))
    off = root / "synthetic_formal/quant-desk/db/desk.sqlite"; off.parent.mkdir(parents=True)
    import sqlite3 as _s; _c = _s.connect(off); _c.execute("CREATE TABLE marker(v)"); _c.commit(); _c.close()
    AI.OFFICIAL_DESK_DB = off                               # synthetic stand-in (exists, separate file)
    db = root / "shared/desk.sqlite"; db.parent.mkdir()
    init_db(db); c = get_conn(db); seed_paper_accounts(c, 10000, 10000)
    for i in range(THREADS):
        AI.ensure_paper_account(c, "us", f"t{i}", 100000.0)
    c.commit(); c.close()
    before = dict(outcomes); nlat0 = len(lat)
    op_lat, errors, done = [], [], [0]

    def work(i):
        try:
            e = ENG.PaperEngine("us", db_path=db, account_id=f"t{i}")
            for k in range(N):
                t0 = time.perf_counter()
                e.submit("SPY", "buy", 1, fill_price=100.0, client_order_id=f"r{r}-t{i}-k{k}")
                with lock:
                    op_lat.append(time.perf_counter() - t0)
            e.consistency(); e.conn.close()
            with lock:
                done[0] += 1
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(f"t{i}: {type(exc).__name__}: {str(exc)[:160]}")
    t0 = time.perf_counter()
    ts = [threading.Thread(target=work, args=(i,)) for i in range(THREADS)]
    [t.start() for t in ts]; [t.join(600) for t in ts]
    wall = time.perf_counter() - t0
    import sqlite3
    cc = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n_orders = cc.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0]; cc.close()
    rl = lat[nlat0:]
    q = statistics.quantiles(rl, n=100) if len(rl) > 1 else [0] * 99
    rounds.append({"round": r, "threads_completed": done[0], "errors": errors, "orders_committed": n_orders,
                   "expected_orders": THREADS * N, "wall_s": round(wall, 3),
                   "migrate_calls": outcomes["migrate_calls"] - before["migrate_calls"],
                   "refusals": outcomes["migrate_refused"] - before["migrate_refused"],
                   "false_refusals": outcomes["migrate_refused"] - before["migrate_refused"],
                   "other_errors": outcomes["migrate_other_error"] - before["migrate_other_error"],
                   "migrate_latency_ms": {"min": round(min(rl) * 1e3, 3), "p50": round(q[49] * 1e3, 3),
                                          "p90": round(q[89] * 1e3, 3), "p99": round(q[98] * 1e3, 3),
                                          "max": round(max(rl) * 1e3, 3), "mean": round(statistics.mean(rl) * 1e3, 3)},
                   "submit_latency_ms": {"p50": round(statistics.median(op_lat) * 1e3, 3),
                                         "max": round(max(op_lat) * 1e3, 3)} if op_lat else None})
    print(LABEL, json.dumps(rounds[-1], ensure_ascii=False)[:600], flush=True)
    shutil.rmtree(root)
allm = lat
q = statistics.quantiles(allm, n=100)
summary = {"label": LABEL, "threads": THREADS, "rounds": ROUNDS, "submits_per_thread": N,
           "total_migrate_calls": outcomes["migrate_calls"], "total_refusals": outcomes["migrate_refused"],
           "total_false_refusals": outcomes["migrate_refused"], "total_other_errors": outcomes["migrate_other_error"],
           "migrate_latency_ms_all": {"p50": round(q[49] * 1e3, 3), "p90": round(q[89] * 1e3, 3),
                                      "p99": round(q[98] * 1e3, 3), "max": round(max(allm) * 1e3, 3)},
           "histogram_ms": {b: sum(1 for x in allm if lo <= x * 1e3 < hi) for b, lo, hi in
                            (("<1", 0, 1), ("1-5", 1, 5), ("5-20", 5, 20), ("20-100", 20, 100), ("100-700", 100, 700), (">=700", 700, 1e9))},
           "rounds_detail": rounds,
           "note": "synthetic only; says nothing about production readiness"}
json.dump(summary, open(OUT, "w"), indent=1)
print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k != "rounds_detail"}, ensure_ascii=False))
