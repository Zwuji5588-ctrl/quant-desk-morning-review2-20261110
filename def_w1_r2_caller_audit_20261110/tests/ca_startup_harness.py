#!/usr/bin/env python3
"""t44ua6 startup-identity harness (runs in a FRESH subprocess; stdlib only + the system under test).

The REAL module initialisation path is exercised: a meta-path finder serves ``paper.account_isolation`` from its real
source file, with exactly one change - the OFFICIAL_DESK_DB literal points at a synthetic stand-in created here in an
empty tmp directory. Everything else (module body, import-time pin_official_identity(), all helpers) is the unmodified
code. Failures are produced by the kernel on the stand-in (chmod 000 -> EACCES, self-symlink -> ELOOP, regular file as
parent -> ENOTDIR, directory instead of a file, missing file with directory present); only EIO - which cannot be produced
without hardware - is simulated by an os.stat wrapper restricted to the stand-in path.
Never touches /workspace/quant-desk/db (asserted).

usage: ca_startup_harness.py SRC_ROOT SCENARIO WORKDIR OUT_JSON
"""
import errno, hashlib, importlib, importlib.abc, importlib.util, json, os, shutil, sqlite3, stat, sys
from pathlib import Path

SRC_ROOT, SCEN, WORK, OUT = sys.argv[1:5]
REAL = "/workspace/quant-desk/db/desk.sqlite"
WORK = Path(WORK)
assert str(WORK.resolve()).startswith("/tmp/"), WORK
OFF = WORK / "synthetic_formal/quant-desk/db/desk.sqlite"
TARGET = "paper.account_isolation"
SRC_FILE = Path(SRC_ROOT) / "src/paper/account_isolation.py"


def nf(p):
    rp = os.path.realpath(p)
    assert rp.startswith("/tmp/") and not rp.startswith("/workspace/quant-desk/db"), rp
    return str(p)


def make_db(p, marker):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(nf(p))
    c.execute("CREATE TABLE marker(v TEXT)"); c.execute("INSERT INTO marker VALUES (?)", (marker,))
    c.execute("CREATE TABLE paper_accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT NOT NULL UNIQUE, currency TEXT NOT NULL, "
              "initial_capital REAL NOT NULL, cash REAL NOT NULL, equity REAL NOT NULL, peak_equity REAL NOT NULL, "
              "status TEXT DEFAULT 'active', updated_at_utc TEXT NOT NULL, notes TEXT)")
    c.execute("INSERT INTO paper_accounts(market,currency,initial_capital,cash,equity,peak_equity,updated_at_utc) "
              "VALUES ('us','USD',1000,1000,1000,1000,'2026-11-10T00:00:00+00:00')")
    c.commit(); c.close()
    return p


def evidence(p):
    with open(nf(p), "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        dump = hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
        tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
    finally:
        c.close()
    return {"sha256": sha, "dump": dump, "tables": tables}


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, official):
        self.official = official
        self.loads = 0

    def find_spec(self, name, path, target=None):
        if name != TARGET:
            return None
        return importlib.util.spec_from_file_location(name, SRC_FILE, loader=self)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        src = SRC_FILE.read_text()
        lit = f'Path("{REAL}")'
        assert src.count(lit) == 1, "official literal must occur exactly once"
        src = src.replace(lit, f'Path("{self.official}")')
        self.loads += 1
        exec(compile(src, str(SRC_FILE), "exec"), module.__dict__)


# ------------------------------------------------------------------ scenario setup (before the import)
make_db(OFF, "SYNTHETIC-OFFICIAL-STANDIN")
indep = make_db(WORK / "indep/work.sqlite", "INDEPENDENT")
restore = []
eio_paths = set()
if SCEN == "eacces":
    os.chmod(OFF.parent, 0)
    restore.append(lambda: os.chmod(OFF.parent, 0o755))
elif SCEN == "eloop":
    held = WORK / "held_official.sqlite"; os.rename(OFF, held); os.symlink(OFF.name, OFF)  # self-loop
    restore.append(lambda: (os.remove(OFF), os.rename(held, OFF)))
elif SCEN == "enotdir":
    held = WORK / "held_dir"; os.rename(OFF.parent, held); OFF.parent.write_text("not a directory")
    restore.append(lambda: (os.remove(OFF.parent), os.rename(held, OFF.parent)))
elif SCEN == "not_regular":
    held = WORK / "held_official.sqlite"; os.rename(OFF, held); OFF.mkdir()
    restore.append(lambda: (os.rmdir(OFF), os.rename(held, OFF)))
elif SCEN == "missing_dir_present":
    held = WORK / "held_official.sqlite"; os.rename(OFF, held)
    restore.append(lambda: os.rename(held, OFF))
elif SCEN == "not_installed":
    held = WORK / "held_dir"; os.rename(OFF.parent, held)
    restore.append(lambda: os.rename(held, OFF.parent))
elif SCEN == "sidecar_eloop":
    wal = Path(str(OFF) + "-wal"); os.symlink(wal.name, wal)
    restore.append(lambda: os.remove(wal))
elif SCEN == "eio":
    eio_paths.add(str(OFF))
elif SCEN == "normal":
    pass
else:
    raise SystemExit(f"unknown scenario {SCEN}")

real_stat = os.stat


def stat_eio(path, *a, **k):
    if not isinstance(path, int) and os.fsdecode(path) in eio_paths:
        raise OSError(errno.EIO, "synthetic: I/O error on the synthetic official stand-in", os.fsdecode(path))
    return real_stat(path, *a, **k)


if eio_paths:
    os.stat = stat_eio
sys.path.insert(0, str(Path(SRC_ROOT) / "src"))
finder = Finder(str(OFF))
sys.meta_path.insert(0, finder)
import paper.account_isolation as AI   # REAL module initialisation (module body + import-time pin) # noqa: E402
assert AI.OFFICIAL_DESK_DB == OFF and finder.loads == 1
os.stat = real_stat
for r in restore:          # recovery: the official stand-in is healthy again from here on
    r()
assert OFF.is_file() or SCEN == "not_installed"
res = {"scenario": SCEN, "official_healthy_after_recovery": OFF.is_file(),
       "startup_failures": [list(x) for x in getattr(AI, "startup_identity_failures", lambda: ())()]}


def attempt(path, label, begin=None):  # noqa: C901
    before = evidence(path)
    c = sqlite3.connect(nf(path)); c.row_factory = sqlite3.Row
    if begin:
        c.execute(begin)
    stmts = []; c.set_trace_callback(stmts.append); tc0 = c.total_changes
    try:
        AI.migrate_account_isolation(c); out = "MIGRATED"
    except Exception as e:  # noqa: BLE001
        out = type(e).__name__ + ": " + str(e)[:160]
    c.set_trace_callback(None); tc = c.total_changes - tc0
    try:
        c.rollback()
    except Exception:  # noqa: BLE001
        pass
    c.close()
    after = evidence(path)
    res[label] = {"outcome": out, "sql": stmts[:4], "n_sql": len(stmts), "total_changes": tc,
                  "unchanged": before == after, "migrated": "paper_account_events" in after["tables"]}


# FIRST action after recovery (before anything observes the official again): attack with an alias of the ORIGINAL
# official inode - canonical deleted and recreated as an unrelated DB, alias nlink=1
if OFF.is_file():
    alias = WORK / "elsewhere/alias.sqlite"; alias.parent.mkdir(parents=True)
    os.link(OFF, nf(alias)); orig_ino = os.stat(OFF).st_ino
    os.remove(OFF); make_db(OFF, "NEW-INDEPENDENT-AT-CANONICAL")
    res["alias_nlink"] = os.stat(alias).st_nlink; res["alias_is_original_inode"] = os.stat(alias).st_ino == orig_ino
    attempt(alias, "attack_alias_of_original_after_recovery")
attempt(indep, "after_recovery_independent")
res["is_official_independent"] = AI.is_official_desk_db(indep)
# re-calling the initialisation function after recovery must not clear anything
AI.pin_official_identity()
attempt(make_db(WORK / "indep2/work.sqlite", "INDEPENDENT-2"), "after_repin")
# environment variables are never consulted
for k in ("QD_ALLOW_OFFICIAL", "ACCOUNT_ISOLATION_RESET", "W1_STARTUP_OK", "PYTEST_CURRENT_TEST"):
    os.environ[k] = "1"
attempt(make_db(WORK / "indep3/work.sqlite", "INDEPENDENT-3"), "after_env")
# importlib.reload re-executes the module body (served again through the finder -> synthetic stand-in)
AI2 = importlib.reload(AI)
attempt(make_db(WORK / "indep4/work.sqlite", "INDEPENDENT-4"), "after_reload")
# fresh re-import as a new module object (served again with the synthetic stand-in)
for m in [m for m in list(sys.modules) if m == TARGET]:
    del sys.modules[m]
AI = importlib.import_module(TARGET)
assert finder.loads >= 2
attempt(make_db(WORK / "indep5/work.sqlite", "INDEPENDENT-5"), "after_fresh_reimport")
json.dump(res, open(OUT, "w"), indent=1)
