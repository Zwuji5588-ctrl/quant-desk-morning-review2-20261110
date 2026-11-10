#!/usr/bin/env python3
"""t44ua6 independent startup-identity reproduction (separate from the pytest harness; stdlib + system under test).

Entry point is the PRODUCTION startup path: ``from paper.engine import PaperEngine`` (engine.py imports
paper.account_isolation, whose module body runs pin_official_identity()). A source-transforming loader (subclass of
importlib.machinery.SourceFileLoader, found through the normal PathFinder) changes exactly one thing in
account_isolation.py: the OFFICIAL_DESK_DB literal -> a synthetic stand-in in a new /tmp directory. The startup failure
is a real kernel EACCES (stand-in directory chmod 000 during import), then the directory is restored ("recovery").
Uses no helper of the fix (no pin/refuse/is_official/startup_identity_failures calls).

usage: ca_startup_independent_repro.py SRC_ROOT LABEL OUT_JSON
"""
import hashlib, importlib.abc, importlib.machinery, json, os, shutil, sqlite3, sys, tempfile
from pathlib import Path

SRC_ROOT, LABEL, OUT = sys.argv[1:4]
REAL_LIT = 'Path("/workspace/quant-desk/db/desk.sqlite")'
root = Path(tempfile.mkdtemp(prefix="ca_indep_", dir="/tmp"))
official = root / "fake_formal/quant-desk/db/desk.sqlite"
official.parent.mkdir(parents=True)


def nf(p):
    rp = os.path.realpath(p); assert rp.startswith("/tmp/"), rp; return str(p)


def desk_like(p, marker):
    """desk-like schema built with plain sqlite (no project migration code)."""
    sys.path.insert(0, str(Path(SRC_ROOT) / "src"))
    from common.db import SCHEMA            # schema text only
    c = sqlite3.connect(nf(p)); c.executescript(SCHEMA)
    c.execute("INSERT INTO paper_accounts(market,account_id,currency,initial_capital,cash,equity,peak_equity,updated_at_utc,notes) "
              "VALUES ('us','us','USD',10000,10000,10000,10000,'2026-11-10T00:00:00+00:00',?)", (marker,))
    c.commit(); c.close()


def ev(p):
    with open(nf(p), "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
    finally:
        c.close()
    st = os.stat(p)
    return {"ino": st.st_ino, "nlink": st.st_nlink, "sha256": sha, "dump": dump, "n_tables": len(tables),
            "has_account_events": "paper_account_events" in tables}


class Loader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        src = self.get_data(self.path).decode()
        assert src.count(REAL_LIT) == 1
        return compile(src.replace(REAL_LIT, f'Path("{official}")'), self.path, "exec")


class Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name != "paper.account_isolation":
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        spec.loader = Loader(name, spec.origin)
        return spec


desk_like(official, "OFFICIAL-STANDIN")
indep = root / "indep/desk.sqlite"; indep.parent.mkdir(); desk_like(indep, "INDEPENDENT")
os.chmod(official.parent, 0)                      # real EACCES for os.stat(official) during the import
sys.meta_path.insert(0, Finder())
from paper.engine import PaperEngine              # production import chain -> account_isolation module body
os.chmod(official.parent, 0o755)                  # recovery
import paper.account_isolation as AI
assert AI.OFFICIAL_DESK_DB == official
res = {"label": LABEL, "src": SRC_ROOT, "startup": "EACCES on synthetic official during import, then restored"}

# attack first (before anything re-observes the official): alias of the ORIGINAL official inode, canonical recreated
alias = root / "elsewhere/alias.sqlite"; alias.parent.mkdir(); os.link(official, nf(alias))
orig = ev(alias)
os.remove(official); desk_like(official, "NEW-AT-CANONICAL")
res["alias_before"] = orig
for label, path in (("attack_PaperEngine_on_alias_of_original_official", alias),
                    ("PaperEngine_on_independent_db_after_recovery", indep)):
    before = ev(path)
    try:
        eng = PaperEngine("us", db_path=path); eng.conn.close(); out = "CONSTRUCTED (migrations ran)"
    except Exception as e:  # noqa: BLE001
        out = f"{type(e).__name__}: {str(e)[:150]}"
    after = ev(path)
    res[label] = {"outcome": out, "before": before, "after": after,
                  "sha_unchanged": before["sha256"] == after["sha256"], "dump_unchanged": before["dump"] == after["dump"],
                  "isolation_migrated": after["has_account_events"]}
    print(f"{LABEL} {label}: {out[:90]} | dump_unchanged={before['dump'] == after['dump']} isolation_migrated={after['has_account_events']}")
json.dump(res, open(OUT, "w"), indent=1)
os.chmod(official.parent, 0o755); shutil.rmtree(root)
