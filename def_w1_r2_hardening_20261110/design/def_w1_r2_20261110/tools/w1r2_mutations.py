#!/usr/bin/env python3
"""DEF-W1 R2 targeted mutation testing (same method as DEF-W1: git archive REV -> /tmp, ONE exact substitution set per
mutant, asserted to match exactly once; pytest under the W1R2 system guard; KILLED = at least one failing test).
usage: w1r2_mutations.py REV OUT_JSON"""
import json, os, re, shutil, subprocess, sys, tempfile

REV, OUT = sys.argv[1], sys.argv[2]
REPO = "/workspace/quant-desk"; PY = "/workspace/quant-desk/.venv/bin/python"
AIF = "src/paper/account_isolation.py"; PIF = "src/common/path_isolation.py"
TESTS = ["tests/test_def_w1_r2_hardening.py", "tests/test_def_w1_hardlink_protection.py", "tests/test_def_w1_r2_snapshot_metadata.py",
         "tests/test_path_isolation.py", "tests/test_wpr_wpo_synthetic_db.py", "tests/test_wpo_account_isolation.py",
         "tests/test_wpr_multiacct_partial_stress.py",
         "--deselect", "tests/test_wpr_multiacct_partial_stress.py::test_wpr_official_path_refused",
         "--deselect", "tests/test_wpo_account_isolation.py::test_wpo_official_db_refused"]
INTX = ('    if conn.in_transaction:\n        # DEF-W1 R2: never migrate inside a caller\'s transaction - the migration must hold its own write lock.\n'
        '        raise OfficialDatabaseForbidden(\n')
M = [
 # --- path
 ("P01", "path", "remove missing-official-with-directory-present rule in refuse_official_db",
  [(AIF, '    if _official_location_uncertain(official):\n        raise OfficialDatabaseForbidden(\n            f"official desk.sqlite is missing',
         '    if False:\n        raise OfficialDatabaseForbidden(\n            f"official desk.sqlite is missing')]),
 ("P02", "path", "is_official_desk_db: remove missing-official rule",
  [(AIF, '    if _official_location_uncertain(official):\n        return True', '    if False:\n        return True')]),
 ("P03", "path", "missing-official rule fails OPEN when the directory cannot be stat'ed",
  [(AIF, '    except OSError:\n        return True\n    return True\n', '    except OSError:\n        return False\n    return True\n')]),
 ("P04", "path", "symlink-blind identity (lstat + absolute())",
  [(AIF, '    st = os.stat(path)\n    return (st.st_dev, st.st_ino)', '    st = os.lstat(path)\n    return (st.st_dev, st.st_ino)'),
   (AIF, '            st = os.stat(file)\n', '            st = os.lstat(file)\n'),
   (AIF, '    return Path(path).resolve() == OFFICIAL_DESK_DB.resolve()', '    return Path(path).absolute() == OFFICIAL_DESK_DB.absolute()')]),
 # --- inode
 ("I01", "inode", "remove protected-identity comparison of database files",
  [(AIF, '        if ident in protected[""]:\n', '        if False:\n')]),
 ("I02", "inode", "drop pinned identities (current official identity only)",
  [(AIF, '        ids = set(_OBSERVED_OFFICIAL.get((base, suffix), ()))', '        ids = set()')]),
 ("I03", "inode", "never pin observed identities",
  [(AIF, '            _OBSERVED_OFFICIAL.setdefault((base, suffix), set()).add(ident)', '            pass')]),
 ("I04", "inode", "remove unknown-hardlink (st_nlink > 1) rule",
  [(AIF, '    return st.st_nlink > 1', '    return False')]),
 ("I05", "inode", "ignore st_dev in identities (st_ino only)",
  [(AIF, '    st = os.stat(path)\n    return (st.st_dev, st.st_ino)', '    st = os.stat(path)\n    return (0, st.st_ino)'),
   (AIF, '        ident = (st.st_dev, st.st_ino)\n        if official[""] is not None:', '        ident = (0, st.st_ino)\n        if official[""] is not None:')]),
 ("I06", "inode", "is_official_desk_db: identity comparison removed",
  [(AIF, '    return ident in _protected_identities(official)[""]', '    return False')]),
 # --- WAL/SHM
 ("W01", "WAL", "skip WAL/SHM sidecar checks", [(AIF, '        for suffix in _SIDECARS:\n            try:\n                sst', '        for suffix in ():\n            try:\n                sst')]),
 ("W02", "WAL", "sidecars compared with CURRENT official sidecars only (pins ignored)",
  [(AIF, '            if (sst.st_dev, sst.st_ino) in protected[suffix]:', '            if (sst.st_dev, sst.st_ino) == official[suffix]:')]),
 ("W03", "WAL", "remove unknown-hardlink rule for sidecars",
  [(AIF, '            if _is_unknown_hardlink(sst):', '            if False:')]),
 ("W04", "WAL", "only -wal protected (SHM ignored)", [(AIF, '_SIDECARS = ("-wal", "-shm")', '_SIDECARS = ("-wal",)')]),
 # --- ATTACH
 ("T01", "ATTACH", "only the main database row is checked", [(AIF, '        if file:\n            files.append', '        if file and name == "main":\n            files.append')]),
 # --- fd scan
 ("F01", "fd", "remove fd identity scan", [(AIF, '    if targets and (targets & _open_fd_identities()):', '    if False:')]),
 ("F02", "fd", "/proc unavailable treated as 'no fds' (return empty set)",
  [(AIF, '            first = sorted(os.listdir(_FD_DIR))\n        except OSError as exc:\n            raise OfficialDatabaseForbidden(',
         '            first = sorted(os.listdir(_FD_DIR))\n        except OSError as exc:\n            return set()\n            raise OfficialDatabaseForbidden(')]),
 ("F03", "fd", "unreadable fd identity skipped", [(AIF, '                if exc.errno == errno.EBADF:\n                    continue', '                if True:\n                    continue')]),
 ("F04", "fd", "no stable-listing requirement (accept first pass)", [(AIF, '        if first == second:\n            return idents', '        return idents')]),
 ("F05", "fd", "unexpected fd entry ignored", [(AIF, '            except ValueError:\n                raise OfficialDatabaseForbidden(', '            except ValueError:\n                continue\n                raise OfficialDatabaseForbidden(')]),
 ("F06", "fd", "fd scan targets exclude pinned identities",
  [(AIF, '    targets = set().union(*protected.values())', '    targets = {v for v in official.values() if v is not None}')]),
 ("F07", "fd", "closed-fd (EBADF) treated as failure (over-strict; availability)", [(AIF, '                if exc.errno == errno.EBADF:\n                    continue', '                if False:\n                    continue')]),
 # --- exceptions / fail closed
 ("X01", "exception", "official stat failure -> fail OPEN",
  [(AIF, '        except OSError as exc:\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of official',
         '        except OSError as exc:\n            ident = None\n            continue\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of official')]),
 ("X02", "exception", "database file stat failure -> skip",
  [(AIF, '        except OSError as exc:\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of database',
         '        except OSError as exc:\n            continue\n            raise OfficialDatabaseForbidden(\n                f"cannot establish identity of database')]),
 ("X03", "exception", "PRAGMA database_list failure -> empty list",
  [(AIF, 'uncertain\n        raise OfficialDatabaseForbidden(', 'uncertain\n        return []\n        raise OfficialDatabaseForbidden(')]),
 ("X04", "exception", "catch-and-continue around the initial refusal",
  [(AIF, '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n    refuse_official_db(conn)\n',
         '    """Additive/rebuild migration. Safe to re-run. Never touches official DB."""\n    try:\n        refuse_official_db(conn)\n    except OfficialDatabaseForbidden:\n        pass\n')]),
 ("X05", "exception", "sidecar stat failure -> skip",
  [(AIF, '            except OSError as exc:\n                raise OfficialDatabaseForbidden(\n                    f"cannot establish identity of {file}{suffix}',
         '            except OSError as exc:\n                continue\n                raise OfficialDatabaseForbidden(\n                    f"cannot establish identity of {file}{suffix}')]),
 # --- existing transaction
 ("E01", "transaction", "allow migration inside a caller transaction (check removed)", [(AIF, '    if conn.in_transaction:\n        # DEF-W1 R2', '    if False:\n        # DEF-W1 R2')]),
 ("E02", "transaction", "commit the caller's transaction then continue (plausible bad fix)",
  [(AIF, INTX + '            "refusing: the caller already holds an open transaction; the migration requires its own "\n            "BEGIN IMMEDIATE write lock before the first write"\n        )\n',
         '    if conn.in_transaction:\n        conn.commit()\n')]),
 ("E03", "transaction", "remove under-lock re-check before first write",
  [(AIF, '        # DEF-W1: re-check identity while holding the write lock, before the first write (TOCTOU).\n        refuse_official_db(conn)\n', '')]),
 # --- snapshot_official
 ("S01", "snapshot", "snapshot_official reads content again (sha256 of bytes)",
  [(PIF, '            "exists": True,\n            "size": st.st_size,', '            "exists": True,\n            "sha256": __import__("hashlib").sha256(p.read_bytes()).hexdigest(),\n            "size": st.st_size,')]),
 ("S02", "snapshot", "snapshot drops ctime_ns (same-size rewrite with restored mtime undetected)", [(PIF, '            "ctime_ns": st.st_ctime_ns,\n', '')]),
 ("S03", "snapshot", "snapshot drops dev/ino (replacement with same size/mtime undetected)", [(PIF, '            "dev": st.st_dev,\n            "ino": st.st_ino,\n', '')]),
]

env = dict(os.environ, PYTHONPATH="/tmp/w1r2_guard", PYTHONDONTWRITEBYTECODE="1", GIT_DIR=REPO + "/.git",
           W1R2_GUARD_LOG=os.environ.get("W1R2_GUARD_LOG", "/tmp/w1r2_guard/guard_events_mutations.log"))
results = []
for mid, cat, desc, subs in M:
    d = tempfile.mkdtemp(prefix=f"w1r2mut_{mid}_", dir="/tmp")
    try:
        subprocess.run(f"git -C {REPO} archive {REV} | tar -x -C {d}", shell=True, check=True)
        files = {}
        for f, a, b in subs:
            s = files.get(f) or open(os.path.join(d, f)).read()
            n = s.count(a); assert n == 1, (mid, f, n, a)
            files[f] = s.replace(a, b)
        for f, s in files.items():
            open(os.path.join(d, f), "w").write(s)
        r = subprocess.run([PY, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", *TESTS], cwd=d, env=env, capture_output=True, text=True, timeout=900)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
        failed = sorted(set(re.findall(r"^FAILED (\S+)", r.stdout, re.M)))
        killed = r.returncode != 0 and bool(failed)
        results.append({"id": mid, "category": cat, "mutation": desc, "killed": killed, "summary": tail, "killing_tests": failed})
        print(f"{mid} [{cat}] {'KILLED' if killed else 'SURVIVED'} | {desc} | {tail} | e.g. {[x.split('::')[-1] for x in failed[:3]]}", flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
json.dump({"rev": REV, "results": results, "killed": sum(x["killed"] for x in results), "total": len(results)}, open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"TOTAL killed {sum(x['killed'] for x in results)}/{len(results)}")
