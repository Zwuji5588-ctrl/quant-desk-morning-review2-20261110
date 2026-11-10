#!/usr/bin/env python3
"""DEF-W1 targeted mutation testing.

For each mutation: `git archive REV` into a fresh /tmp dir, apply ONE exact textual substitution to
src/paper/account_isolation.py (asserted to match exactly once), run the DEF-W1 tests plus the wpr/wpo suites
(same deselection as the full regression) under the W1 audit guard (PYTHONPATH=/tmp/w1_guard). A mutant is KILLED
when pytest reports at least one failure. The repository is never modified.
usage: w1_mutations.py REV OUT_JSON
"""
import json, os, re, shutil, subprocess, sys, tempfile

REV, OUT = sys.argv[1], sys.argv[2]
REPO = "/workspace/quant-desk"
PY = "/workspace/quant-desk/.venv/bin/python"
TARGET = "src/paper/account_isolation.py"
TESTS = ["tests/test_def_w1_hardlink_protection.py", "tests/test_wpo_account_isolation.py",
         "tests/test_wpr_multiacct_partial_stress.py",
         "--deselect", "tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused",
         "--deselect", "tests/test_wpo_account_isolation.py::test_wpo_official_db_refused"]

TOP = '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n    refuse_official_db(conn)\n'
RECHECK = '        # DEF-W1: re-check identity while holding the write lock, before the first write (TOCTOU).\n        refuse_official_db(conn)\n'
FIRSTW = '        _migrate_accounts_table(conn, result)\n'

M = [
 ("M01", "delete inode comparison in refuse_official_db (path-only there)",
  [('        if same_path or _same_identity(ident, official[""]):', '        if same_path:')]),
 ("M02", "delete inode comparison in is_official_desk_db",
  [('    return _same_identity(ident, official[""])', '    return False')]),
 ("M03", "path-only protection everywhere (pre-fix semantics: resolve() comparison only)",
  [('        if same_path or _same_identity(ident, official[""]):', '        if same_path:'),
   ('    return _same_identity(ident, official[""])', '    return False'),
   ('            if _same_identity(side, official[suffix]):', '            if False:'),
   ('    if _process_holds_official(official):', '    if False:')]),
 ("M04", "ignore st_dev (compare st_ino only)",
  [('a[0] == b[0] and a[1] == b[1]', 'a[1] == b[1]')]),
 ("M05", "ignore st_ino (compare st_dev only)",
  [('a[0] == b[0] and a[1] == b[1]', 'a[0] == b[0]')]),
 ("M06", "ignore symlinks (lstat + absolute() instead of stat + resolve())",
  [('    st = os.stat(path)\n', '    st = os.lstat(path)\n'),
   ('    return Path(path).resolve() == OFFICIAL_DESK_DB.resolve()', '    return Path(path).absolute() == OFFICIAL_DESK_DB.absolute()')]),
 ("M07", "move refusal after the first write (both checks)",
  [(TOP, '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n'),
   (RECHECK + FIRSTW, FIRSTW + '        refuse_official_db(conn)\n')]),
 ("M08", "catch-and-continue on the initial refusal",
  [(TOP, '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n    try:\n        refuse_official_db(conn)\n    except OfficialDatabaseForbidden:\n        pass\n')]),
 ("M09", "catch-and-continue on BOTH refusals (initial + under-lock re-check)",
  [(TOP, '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n    try:\n        refuse_official_db(conn)\n    except OfficialDatabaseForbidden:\n        pass\n'),
   (RECHECK, '        try:\n            refuse_official_db(conn)\n        except OfficialDatabaseForbidden:\n            pass\n')]),
 ("M10", "skip WAL/SHM sidecar identity check",
  [('        for suffix in _SIDECARS:\n            if official[suffix] is None:', '        for suffix in ():\n            if official[suffix] is None:')]),
 ("M11", "skip ATTACHed databases (check only the main row, URI/ATTACH blind spot)",
  [('        if file:\n            files.append', '        if file and name == "main":\n            files.append')]),
 ("M12", "remove /proc/self/fd identity scan (TOCTOU mitigation)",
  [('    if _process_holds_official(official):', '    if False:')]),
 ("M13", "remove under-lock re-check before first write",
  [(RECHECK, '')]),
 ("M14", "re-check placed after the first write",
  [(RECHECK + FIRSTW, FIRSTW + '        refuse_official_db(conn)\n')]),
 ("M15", "fail OPEN when the official file cannot be stat'ed",
  [('        except OSError as exc:\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of official',
    '        except OSError as exc:\n            out[suffix] = None\n            continue\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of official')]),
 ("M16", "fail OPEN when a connection database file cannot be stat'ed",
  [('        except OSError as exc:\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of database',
    '        except OSError as exc:\n            continue\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of database')]),
 ("M17", "fail OPEN when PRAGMA database_list fails",
  [('uncertain\n        raise OfficialDatabaseForbidden(', 'uncertain\n        return []\n        raise OfficialDatabaseForbidden(')]),
 ("M18", "is_official_desk_db fails OPEN on candidate stat error",
  [('    except OSError:\n        return True\n    return _same_identity', '    except OSError:\n        return False\n    return _same_identity')]),
 ("M19", "is_official_desk_db fails OPEN when official identity is uncertain",
  [('    except OfficialDatabaseForbidden:\n        return True', '    except OfficialDatabaseForbidden:\n        return False')]),
 ("M20", "refusal downgraded to a different, catchable error type",
  [('            raise OfficialDatabaseForbidden(\n                f"refusing to migrate or mutate official desk.sqlite (database',
    '            raise IsolationMigrationBlocked(\n                f"refusing to migrate or mutate official desk.sqlite (database')]),
]

results = []
env = dict(os.environ, PYTHONPATH="/tmp/w1_guard", PYTHONDONTWRITEBYTECODE="1", GIT_DIR=REPO + "/.git",
           W1_GUARD_LOG=os.environ.get("W1_GUARD_LOG", "/tmp/w1_guard/guard_events_mutations.log"))
for mid, desc, subs in M:
    d = tempfile.mkdtemp(prefix=f"w1mut_{mid}_", dir="/tmp")
    try:
        subprocess.run(f"git -C {REPO} archive {REV} | tar -x -C {d}", shell=True, check=True)
        p = os.path.join(d, TARGET)
        s = open(p).read()
        for a, b in subs:
            n = s.count(a)
            assert n == 1, (mid, n, a)
            s = s.replace(a, b)
        open(p, "w").write(s)
        r = subprocess.run([PY, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", *TESTS], cwd=d, env=env,
                           capture_output=True, text=True, timeout=600)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
        failed = sorted(set(re.findall(r"^FAILED (\S+)", r.stdout, re.M)))
        killed = r.returncode != 0 and bool(failed)
        results.append({"id": mid, "mutation": desc, "killed": killed, "summary": tail, "killing_tests": failed})
        print(f"{mid} {'KILLED' if killed else 'SURVIVED'} | {desc} | {tail} | e.g. {[f.split('::')[-1] for f in failed[:4]]}", flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
json.dump({"rev": REV, "results": results, "killed": sum(x["killed"] for x in results), "total": len(results)},
          open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"TOTAL killed {sum(x['killed'] for x in results)}/{len(results)}")
