#!/usr/bin/env python3
"""t44ua6 mutation testing: startup-failure latch, transaction checks, refusal propagation through real callers.
git archive REV -> /tmp; one substitution set per mutant, each asserted to match exactly once; pytest under the W1R2
system guard; KILLED = at least one failing test.   usage: ca_mutations.py REV OUT_JSON"""
import json, os, re, shutil, subprocess, sys, tempfile

REV, OUT = sys.argv[1], sys.argv[2]
REPO = "/workspace/quant-desk"; PY = "/workspace/quant-desk/.venv/bin/python"
AI = "src/paper/account_isolation.py"; EN = "src/paper/engine.py"; DB = "src/common/db.py"; OT = "src/paper/order_txn.py"
TESTS = ["tests/test_def_w1_r2_ca_startup.py", "tests/test_def_w1_r2_ca_callers.py", "tests/test_def_w1_r2_ca_availability.py",
         "tests/test_def_w1_r2_ca_e4_contract.py", "tests/test_def_w1_r2_hardening.py", "tests/test_def_w1_hardlink_protection.py",
         "tests/test_wpo_account_isolation.py", "--deselect", "tests/test_wpo_account_isolation.py::test_wpo_official_db_refused"]
SW = "\n    except Exception:  # MUTANT: swallow\n        pass\n"
M = [
 # ---- startup-failure latch
 ("L01", "latch", "pin_official_identity swallows the failure again (no record)",
  [(AI, '        _STARTUP_LATCH.record(getattr(exc, "identity_kind", "identity_uncertain"),\n                              getattr(exc, "identity_suffix", ""), str(exc))\n        return',
        '        return')]),
 ("L02", "latch", "refuse_official_db does not consult the latch", [(AI, '    _refuse_if_startup_failed()\n    official = _official_identities()', '    official = _official_identities()')]),
 ("L03", "latch", "is_official_desk_db ignores the latch", [(AI, '    if _STARTUP_LATCH.events:\n        return True\n', '')]),
 ("L04", "latch", "latch not persisted outside the module (fresh re-import starts clean)",
  [(AI, '    latch = getattr(sys, _STARTUP_LATCH_ATTR, None)', '    latch = None')]),
 ("L05", "latch", "successful re-pin clears the latch",
  [(AI, '        return\n    if official[""] is None:\n        try:\n            parent = os.stat(OFFICIAL_DESK_DB.parent)',
        '        return\n    object.__setattr__(_STARTUP_LATCH, "_events", ())\n    if official[""] is None:\n        try:\n            parent = os.stat(OFFICIAL_DESK_DB.parent)')]),
 ("L06", "latch", "PermissionError classified as identity_uncertain",
  [(AI, '    if isinstance(exc, PermissionError) or exc.errno in (errno.EACCES, errno.EPERM):\n        return "permission_denied"', '    if False:\n        return "permission_denied"')]),
 ("L07", "latch", "EIO classified as identity_uncertain", [(AI, '    if exc.errno == errno.EIO:\n        return "io_error"', '    if False:\n        return "io_error"')]),
 ("L08", "latch", "non-regular official accepted", [(AI, '        if st is not None and not stat.S_ISREG(st.st_mode):', '        if False:')]),
 ("L09", "latch", "official missing while directory exists is not recorded",
  [(AI, '        _STARTUP_LATCH.record("official_missing_directory_present", "",\n                              f"official file missing while its directory exists', '        return\n        _STARTUP_LATCH.record("official_missing_directory_present", "",\n                              f"official file missing while its directory exists')]),
 ("L10", "latch", "genuine not-installed (dir ENOENT) latched",
  [(AI, '        except FileNotFoundError:\n            return  # genuine "not installed"', '        except FileNotFoundError:\n            _STARTUP_LATCH.record("x", "", "x"); return  # genuine "not installed"')]),
 ("L11", "latch", "sidecar startup failures not recorded",
  [(AI, '    except OfficialDatabaseForbidden as exc:\n        _STARTUP_LATCH.record(', '    except OfficialDatabaseForbidden as exc:\n        if getattr(exc, "identity_suffix", ""):\n            return\n        _STARTUP_LATCH.record(')]),
 ("L12", "latch", "latch attributes assignable", [(AI, '    def __setattr__(self, name, value):\n        raise AttributeError("startup identity latch is add-only")', '    def __setattr__(self, name, value):\n        object.__setattr__(self, name, value)')]),
 ("L13", "latch", "latch gains a public clear()", [(AI, '    @property\n    def events(self) -> tuple:', '    def clear(self) -> None:\n        object.__setattr__(self, "_events", ())\n\n    @property\n    def events(self) -> tuple:')]),
 ("L14", "latch", "latch consulted only after PRAGMA database_list",
  [(AI, '    _refuse_if_startup_failed()\n    official = _official_identities()\n    files = _connection_db_files(conn)', '    official = _official_identities()\n    files = _connection_db_files(conn)\n    _refuse_if_startup_failed()')]),
 # ---- transaction checks
 ("T01", "transaction", "migrate: in_transaction refusal removed", [(AI, '    if conn.in_transaction:\n        # DEF-W1 R2', '    if False:\n        # DEF-W1 R2')]),
 ("T02", "transaction", "migrate: rolls back the caller's transaction and proceeds",
  [(AI, '    if conn.in_transaction:\n        # DEF-W1 R2: never migrate inside a caller\'s transaction - the migration must hold its own write lock.\n        raise OfficialDatabaseForbidden(\n            "refusing: the caller already holds an open transaction; the migration requires its own "\n            "BEGIN IMMEDIATE write lock before the first write"\n        )\n',
        '    if conn.in_transaction:\n        conn.rollback()\n')]),
 ("T03", "transaction", "ensure_paper_account swallows the migration refusal",
  [(AI, '    in_txn = conn.in_transaction\n    migrate_account_isolation(conn)\n', '    in_txn = conn.in_transaction\n    try:\n        migrate_account_isolation(conn)' + SW)]),
 # ---- propagation through real callers
 ("P01", "propagation", "PaperEngine.__init__ swallows the refusal",
  [(EN, '        migrate_account_isolation(self.conn)\n', '        try:\n            migrate_account_isolation(self.conn)\n        except Exception:  # MUTANT\n            pass\n')]),
 ("P02", "propagation", "PaperEngine.__init__ no longer calls the migration", [(EN, '        migrate_account_isolation(self.conn)\n', '')]),
 ("P03", "propagation", "init_db swallows the refusal (except ImportError -> Exception)",
  [(DB, '            migrate_account_isolation(conn)\n        except ImportError:', '            migrate_account_isolation(conn)\n        except Exception:')]),
 ("P04", "propagation", "seed_paper_accounts swallows the refusal",
  [(DB, '        migrate_account_isolation(conn)\n    except ImportError:', '        migrate_account_isolation(conn)\n    except Exception:')]),
 ("P05", "propagation", "submit_idempotent swallows the refusal",
  [(OT, 'def submit_idempotent(eng, **kwargs) -> dict[str, Any]:\n    migrate_paper_idempotency(eng.conn)\n    migrate_account_isolation(eng.conn)\n',
        'def submit_idempotent(eng, **kwargs) -> dict[str, Any]:\n    migrate_paper_idempotency(eng.conn)\n    try:\n        migrate_account_isolation(eng.conn)' + SW)]),
 ("P06", "propagation", "cancel_remaining swallows the refusal",
  [(OT, '    migrate_account_isolation(eng.conn)\n    migrate_partial_fills(eng.conn)\n    if not eng.conn.in_transaction:\n        eng.conn.execute("BEGIN IMMEDIATE")\n    order = _lookup_order',
        '    try:\n        migrate_account_isolation(eng.conn)' + SW + '    migrate_partial_fills(eng.conn)\n    if not eng.conn.in_transaction:\n        eng.conn.execute("BEGIN IMMEDIATE")\n    order = _lookup_order')]),
 ("P07", "propagation", "apply_fill_event swallows the refusal",
  [(OT, '    migrate_account_isolation(eng.conn)\n    migrate_partial_fills(eng.conn)\n    event_id = make_fill_event_id',
        '    try:\n        migrate_account_isolation(eng.conn)' + SW + '    migrate_partial_fills(eng.conn)\n    event_id = make_fill_event_id')]),
 ("P08", "propagation", "consistency_report swallows the refusal",
  [(OT, '    migrate_paper_idempotency(conn)\n    migrate_account_isolation(conn)\n    migrate_partial_fills(conn)\n    recover_unapplied_fills(eng)',
        '    migrate_paper_idempotency(conn)\n    try:\n        migrate_account_isolation(conn)' + SW + '    migrate_partial_fills(conn)\n    recover_unapplied_fills(eng)')]),
 ("P09", "propagation", "submit_idempotent converts the refusal into a generic RuntimeError",
  [(OT, 'def submit_idempotent(eng, **kwargs) -> dict[str, Any]:\n    migrate_paper_idempotency(eng.conn)\n    migrate_account_isolation(eng.conn)\n',
        'def submit_idempotent(eng, **kwargs) -> dict[str, Any]:\n    migrate_paper_idempotency(eng.conn)\n    try:\n        migrate_account_isolation(eng.conn)\n    except Exception as _e:\n        raise RuntimeError(str(_e))\n')]),
]
env = dict(os.environ, PYTHONPATH="/tmp/w1r2_guard", PYTHONDONTWRITEBYTECODE="1", GIT_DIR=REPO + "/.git")
results = []
for mid, cat, desc, subs in M:
    d = tempfile.mkdtemp(prefix=f"camut_{mid}_", dir="/tmp")
    try:
        subprocess.run(f"git -C {REPO} archive {REV} | tar -x -C {d}", shell=True, check=True)
        files = {}
        for f, a, b in subs:
            s = files.get(f) or open(os.path.join(d, f)).read()
            n = s.count(a); assert n == 1, (mid, f, n, a[:80])
            files[f] = s.replace(a, b)
        for f, s in files.items():
            open(os.path.join(d, f), "w").write(s)
        r = subprocess.run([PY, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", *TESTS], cwd=d, env=env, capture_output=True, text=True, timeout=900)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
        failed = sorted(set(re.findall(r"^FAILED (\S+)", r.stdout, re.M)))
        killed = r.returncode != 0 and bool(failed)
        results.append({"id": mid, "category": cat, "mutation": desc, "killed": killed, "summary": tail, "killing_tests": failed})
        print(f"{mid} [{cat}] {'KILLED' if killed else 'SURVIVED'} | {desc} | {tail} | e.g. {[x.split('::')[-1] for x in failed[:2]]}", flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
json.dump({"rev": REV, "results": results, "killed": sum(x["killed"] for x in results), "total": len(results)}, open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"TOTAL killed {sum(x['killed'] for x in results)}/{len(results)}")
