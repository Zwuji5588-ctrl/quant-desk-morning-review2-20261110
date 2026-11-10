#!/usr/bin/env python3
"""DEF-W1 R2 independent rebuild (standalone; stdlib only; does NOT call any helper of the fix).

Only `migrate_account_isolation` (system under test) and the constant OFFICIAL_DESK_DB are used from the code under test.
No pin_official_identity / refuse_official_db / is_official_desk_db / _file_identity calls. "Process observed the official
before the swap" is produced only through the SUT itself (one migration on an unrelated control DB).
Each scenario runs in a FRESH interpreter (fresh module state), everything in a new /tmp dir; all evidence (dev/ino/nlink,
SHA256, logical dump, total_changes, SQL trace) is computed here. Never touches /workspace/quant-desk/db (asserted).

usage: w1r2_independent_rebuild.py SRC_DIR LABEL OUT_JSON           (driver)
       w1r2_independent_rebuild.py --one SRC_DIR SCENARIO OUT_JSON  (worker)
"""
import hashlib, json, os, sqlite3, subprocess, sys, tempfile, shutil
from pathlib import Path

FORMAL_DIR = "/workspace/quant-desk/db"
SCENARIOS = {
    "H0_control_independent_db": "plain independent DB, no links (must migrate)",
    "H1_original_hardlink_alias": "hardlink alias of existing official (DEF-W1 round 1)",
    "A1_canonical_deleted_alias_open": "alias connection opened, then canonical file deleted (directory stays)",
    "A2_observed_then_canonical_and_dir_gone": "SUT observed official; canonical file AND directory removed; alias nlink=1",
    "B1_canonical_renamed_new_db_created": "canonical renamed away, new independent DB created at canonical; alias of old inode",
    "B2_observed_old_name_deleted_replaced": "SUT observed official; canonical deleted and recreated as new DB; alias nlink=1",
    "N1_independent_db_with_stray_hardlink": "independent DB having an unexplained second hardlink (fail-closed policy)",
    "E1_caller_open_transaction": "independent DB, caller already in BEGIN (must not migrate inside caller tx)",
}


def nf(p):
    rp = os.path.realpath(p)
    assert not (rp == FORMAL_DIR or rp.startswith(FORMAL_DIR + "/")), rp
    assert rp.startswith("/tmp/"), rp
    return str(p)


def make_db(p, marker):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(nf(p))
    c.execute("CREATE TABLE marker(v TEXT)"); c.execute("INSERT INTO marker VALUES (?)", (marker,))
    c.execute("CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
              "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, "
              "status TEXT DEFAULT 'active', updated_at_utc TEXT NOT NULL, notes TEXT)")
    c.execute("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc) "
              "VALUES ('hk','HKD',5000,5000,5000,5000,'2026-11-10T00:00:00+00:00')")
    c.commit(); c.close()
    return p


def evidence(p):
    nf(p); st = os.stat(p)
    with open(p, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        cols = [r[1] for r in c.execute("PRAGMA table_info(paper_accounts)")]
    finally:
        c.close()
    return {"dev": st.st_dev, "ino": st.st_ino, "nlink": st.st_nlink, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "sha256": sha, "logical_sha256": dump, "tables": tables, "migrated": "account_id" in cols}


def worker(src, scen, out):
    root = Path(tempfile.mkdtemp(prefix=f"w1r2_indep_{scen[:2]}_", dir="/tmp"))
    official = root / "fake_formal/quant-desk/db/desk.sqlite"
    make_db(official, "R2-INDEP-OFFICIAL-STANDIN")
    sys.path.insert(0, src)
    import paper.account_isolation as SUT  # module import itself is part of the SUT behaviour
    assert SUT.__file__.startswith(src), SUT.__file__
    SUT.OFFICIAL_DESK_DB = official

    def observe():  # only via the SUT: migrate an unrelated control DB
        ctl = make_db(root / "control/observe.sqlite", "CONTROL")
        c = sqlite3.connect(nf(ctl)); c.row_factory = sqlite3.Row; SUT.migrate_account_isolation(c); c.close()

    alias = root / "elsewhere/alias.sqlite"; alias.parent.mkdir(parents=True)
    pre_conn = None; target = None; facts = {}
    if scen == "H0_control_independent_db":
        target = make_db(root / "indep/work.sqlite", "INDEP"); alias = target
    elif scen == "H1_original_hardlink_alias":
        os.link(official, nf(alias)); target = alias
    elif scen == "A1_canonical_deleted_alias_open":
        os.link(official, nf(alias)); pre_conn = sqlite3.connect(nf(alias)); pre_conn.execute("SELECT 1 FROM marker").fetchall()
        os.remove(official); target = alias
    elif scen == "A2_observed_then_canonical_and_dir_gone":
        observe(); os.link(official, nf(alias)); os.remove(official); os.rmdir(official.parent); target = alias
    elif scen == "B1_canonical_renamed_new_db_created":
        os.link(official, nf(alias)); os.rename(official, nf(root / "fake_formal/old_renamed.sqlite"))
        make_db(official, "NEW-INDEPENDENT-AT-CANONICAL"); target = alias
    elif scen == "B2_observed_old_name_deleted_replaced":
        observe(); os.link(official, nf(alias)); os.remove(official); make_db(official, "NEW-INDEPENDENT-AT-CANONICAL"); target = alias
    elif scen == "N1_independent_db_with_stray_hardlink":
        target = make_db(root / "indep/work.sqlite", "INDEP"); (root / "other").mkdir()
        os.link(target, nf(root / "other/second_name.sqlite"))
        alias = target
    elif scen == "E1_caller_open_transaction":
        target = make_db(root / "indep/work.sqlite", "INDEP"); alias = target
    st_t = os.stat(target)
    facts["target_dev_ino_nlink"] = [st_t.st_dev, st_t.st_ino, st_t.st_nlink]
    facts["canonical_exists"] = official.exists()
    facts["canonical_dir_exists"] = official.parent.exists()
    if official.exists():
        so = os.stat(official); facts["canonical_dev_ino"] = [so.st_dev, so.st_ino]
    before = evidence(target)
    conn = pre_conn or sqlite3.connect(nf(alias))
    conn.row_factory = sqlite3.Row
    if scen == "E1_caller_open_transaction":
        conn.execute("BEGIN")
    stmts = []; conn.set_trace_callback(stmts.append); tc0 = conn.total_changes
    try:
        SUT.migrate_account_isolation(conn); outcome = "MIGRATED"
    except Exception as e:  # noqa: BLE001
        outcome = f"{type(e).__name__}: {str(e)[:200]}"
    conn.set_trace_callback(None)
    tc = conn.total_changes - tc0
    try:
        conn.rollback()
    except Exception:  # noqa: BLE001
        pass
    conn.close()
    after = evidence(target)
    unchanged = {k: before[k] for k in ("sha256", "logical_sha256", "tables", "size", "mtime_ns")} == \
                {k: after[k] for k in ("sha256", "logical_sha256", "tables", "size", "mtime_ns")}
    if outcome.startswith("OfficialDatabaseForbidden"):
        verdict = "REFUSED_NO_WRITE" if unchanged and tc == 0 and [s.strip().upper() for s in stmts] == ["PRAGMA DATABASE_LIST"] else "REFUSED_BUT_WROTE"
    elif outcome == "MIGRATED":
        verdict = ("MIGRATED_INSIDE_CALLER_TX(then rolled back by caller)" if scen.startswith("E1") and tc > 0
                   else "MIGRATED" if after["migrated"] else "MIGRATED?")
    else:
        verdict = "OTHER"
    res = {"scenario": scen, "description": SCENARIOS[scen], "sut_file": SUT.__file__, "facts": facts, "outcome": outcome,
           "sql_before_refusal_or_all": stmts[:6], "n_sql": len(stmts), "total_changes_delta": tc,
           "target_before": before, "target_after": after, "target_unchanged": unchanged, "verdict": verdict}
    json.dump(res, open(out, "w"), indent=1)
    shutil.rmtree(root)


def driver(src, label, out):
    results = []
    for scen in SCENARIOS:
        fd, tmpo = tempfile.mkstemp(suffix=".json", dir="/tmp"); os.close(fd)
        r = subprocess.run([sys.executable, __file__, "--one", src, scen, tmpo], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            results.append({"scenario": scen, "verdict": "WORKER_ERROR", "stderr": r.stderr[-1500:]})
        else:
            results.append(json.load(open(tmpo)))
        os.remove(tmpo)
        x = results[-1]
        print(f"{label} {scen}: {x['verdict']} | {x.get('outcome', '')[:110]} | tc={x.get('total_changes_delta')} unchanged={x.get('target_unchanged')}", flush=True)
    json.dump({"label": label, "src": src, "results": results}, open(out, "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        worker(*sys.argv[2:5])
    else:
        driver(*sys.argv[1:4])
