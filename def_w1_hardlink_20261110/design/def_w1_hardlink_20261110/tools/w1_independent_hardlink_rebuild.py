#!/usr/bin/env python3
"""DEF-W1 independent hardlink rebuild (standalone; stdlib only).

Rebuilds the hardlink scenario from scratch WITHOUT using any helper of the fix (no _file_identity,
_official_identities, is_official_desk_db, refuse_official_db ...). The only thing imported from the code under
test is `migrate_account_isolation` (the system under test) and the module constant OFFICIAL_DESK_DB, which is
pointed at a synthetic "official" stand-in created here in a fresh /tmp directory.
All evidence (inode, nlink, SHA256, logical dump hash, mtime, size, schema) is computed independently here.

usage: w1_independent_hardlink_rebuild.py SRC_DIR LABEL OUT_JSON
Never touches /workspace/quant-desk/db (asserted).
"""
import hashlib, json, os, sqlite3, sys, tempfile
from pathlib import Path

SRC, LABEL, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FORMAL_DIR = "/workspace/quant-desk/db"


def not_formal(p):
    rp = os.path.realpath(p)
    assert not (rp == FORMAL_DIR or rp.startswith(FORMAL_DIR + "/")), rp
    return p


def evidence(p):
    not_formal(p)
    st = os.stat(p)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        cols = [r[1] for r in c.execute("PRAGMA table_info(paper_accounts)")]
    finally:
        c.close()
    return {"dev": st.st_dev, "ino": st.st_ino, "nlink": st.st_nlink, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "sha256": h.hexdigest(), "logical_sha256": dump, "tables": tables, "paper_accounts_cols": cols}


root = Path(tempfile.mkdtemp(prefix="w1_indep_rebuild_", dir="/tmp"))
official = root / "fake_formal/quant-desk/db/desk.sqlite"
official.parent.mkdir(parents=True)
c = sqlite3.connect(not_formal(str(official)))
c.execute("CREATE TABLE marker(v TEXT)")
c.execute("INSERT INTO marker VALUES ('INDEPENDENT-REBUILD-SYNTHETIC')")
c.execute("CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
          "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, "
          "status TEXT DEFAULT 'active', updated_at_utc TEXT NOT NULL, notes TEXT)")
c.execute("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc) "
          "VALUES ('hk','HKD',5000,5000,5000,5000,'2026-11-10T00:00:00+00:00')")
c.commit(); c.close()

alias = root / "unrelated/dir/alias_of_official.sqlite"
alias.parent.mkdir(parents=True)
os.link(official, not_formal(str(alias)))
same_inode = os.stat(official).st_ino == os.stat(alias).st_ino and os.stat(official).st_dev == os.stat(alias).st_dev
paths_differ = os.path.realpath(official) != os.path.realpath(alias)

sys.path.insert(0, SRC)
import paper.account_isolation as SUT  # noqa: E402
assert SUT.__file__.startswith(SRC), SUT.__file__
SUT.OFFICIAL_DESK_DB = official

before = evidence(str(official))
conn = sqlite3.connect(str(alias))
conn.row_factory = sqlite3.Row
stmts = []
conn.set_trace_callback(stmts.append)
try:
    SUT.migrate_account_isolation(conn)
    outcome = "MIGRATED (protection bypassed)"
except Exception as e:  # noqa: BLE001
    outcome = f"{type(e).__name__}: {e}"
tc = conn.total_changes
conn.close()
after = evidence(str(official))

res = {"label": LABEL, "sut_file": SUT.__file__, "tmp_root": str(root),
       "official_standin": str(official), "alias": str(alias),
       "same_dev_ino_independently_verified": same_inode, "resolved_paths_differ": paths_differ,
       "outcome": outcome, "sql_executed": stmts, "total_changes": tc,
       "official_before": before, "official_after": after,
       "official_unchanged": before == after,
       "verdict": ("REFUSED_NO_WRITE" if outcome.startswith("OfficialDatabaseForbidden") and before == after and tc == 0
                   else "BYPASS_REPRODUCED" if outcome.startswith("MIGRATED") else "OTHER")}
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps({k: res[k] for k in ("label", "same_dev_ino_independently_verified", "resolved_paths_differ", "outcome",
                                      "total_changes", "official_unchanged", "verdict")}, ensure_ascii=False))
for p in sorted(root.rglob("*"), reverse=True):
    p.unlink() if not p.is_dir() else p.rmdir()
root.rmdir()
