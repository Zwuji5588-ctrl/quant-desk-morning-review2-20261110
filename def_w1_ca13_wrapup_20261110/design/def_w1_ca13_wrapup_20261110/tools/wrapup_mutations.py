#!/usr/bin/env python3
"""t44ua8 targeted mutations for the wrap-up changes only (partial_fills refusal, CallerTransactionOpen, seed_real_holdings, p1f13 checker).

Each mutant: `git archive REV` into a fresh tmp dir, apply one textual replacement to one of the 4 changed files,
run the targeted tests (W1R2 guard via inherited PYTHONPATH), record killed (tests fail) / survived.
usage: ca13_mutations.py REV OUT_JSON
"""
import json, os, shutil, subprocess, sys, tempfile, time
REV, OUT = sys.argv[1], sys.argv[2]
REPO = "/workspace/quant-desk"; PY = "/workspace/quant-desk/.venv/bin/python"
TESTS = ["tests/test_def_w1_ca13_wrapup.py", "tests/test_def_w1_ca1_ca3_remediation.py", "tests/test_def_w1_r2_ca_callers.py", "tests/test_morning1110_review3.py"]
I, P, D, O, R3 = "src/paper/idempotency.py", "src/paper/partial_fills.py", "src/common/db.py", "src/paper/order_txn.py", "tests/test_morning1110_review3.py"
M = [
 ("W01 partial_fills: drop official refusal", P, "    refuse_official_db(conn)\n    result: dict[str, Any]", "    result: dict[str, Any]"),
 ("W02 partial_fills: refusal after first own statement", P, "    refuse_official_db(conn)\n    result: dict[str, Any] = {\"status\": \"ok\", \"added\": []}\n    names = table_names(conn)\n",
  "    result: dict[str, Any] = {\"status\": \"ok\", \"added\": []}\n    names = table_names(conn)\n    refuse_official_db(conn)\n"),
 ("W03 partial_fills: adds caller-tx rejection (forbidden by the instruction)", P, "    refuse_official_db(conn)\n    result: dict[str, Any]", "    refuse_official_db(conn)\n    if conn.in_transaction:\n        raise RuntimeError('caller tx')\n    result: dict[str, Any]"),
 ("W04 idemp: caller-tx refusal back to OfficialDatabaseForbidden", I, "    if conn.in_transaction:\n        raise CallerTransactionOpen(\n            \"refusing: the caller already holds an open transaction; migrate_paper_idempotency",
  "    if conn.in_transaction:\n        from paper.account_isolation import OfficialDatabaseForbidden as _O\n        raise _O(\n            \"refusing: the caller already holds an open transaction; migrate_paper_idempotency"),
 ("W05 order_txn: caller-tx refusal back to OfficialDatabaseForbidden", O, "    if conn.in_transaction:\n        raise CallerTransactionOpen(\n            \"refusing: the caller already holds an open transaction on this connection",
  "    if conn.in_transaction:\n        from paper.account_isolation import OfficialDatabaseForbidden as _O\n        raise _O(\n            \"refusing: the caller already holds an open transaction on this connection"),
 ("W06 idemp: CallerTransactionOpen subclasses OfficialDatabaseForbidden", I, "class CallerTransactionOpen(RuntimeError):", "from paper.account_isolation import OfficialDatabaseForbidden as _OD\nclass CallerTransactionOpen(_OD):"),
 ("W07 order_txn: caller-tx checked before identity", O, "    refuse_official_db(conn)\n    if conn.in_transaction:\n        raise CallerTransactionOpen(\n            \"refusing: the caller already holds an open transaction on this connection",
  "    if conn.in_transaction:\n        raise CallerTransactionOpen(\n            \"refusing: the caller already holds an open transaction on this connection"),
 ("W08 db: seed_real_holdings becomes a silent no-op", D, "    raise RealHoldingsSeedRemoved(\n", "    return None\n    raise RealHoldingsSeedRemoved(\n"),
 ("W09 db: seed_real_holdings writes a placeholder row", D, "    raise RealHoldingsSeedRemoved(\n",
  "    conn.execute(\"INSERT INTO real_holdings (captured_at_utc, asset, quantity) VALUES ('t', 'X', 1)\")\n    raise RealHoldingsSeedRemoved(\n"),
 ("W10 p1f13: unknown-module check removed", R3, "    for m in sorted(set(versions) - set(modules)):\n        errs.append", "    for m in []:\n        errs.append"),
 ("W11 p1f13: round2 anchor not verified against git", R3, "            if blob is None or hashlib.sha256(blob).hexdigest() != first.get(\"sha256\"):", "            if False:"),
 ("W12 p1f13: current compared to ANY approved version", R3, "            if hashlib.sha256(cur).hexdigest() != last.get(\"sha256\"):", "            if hashlib.sha256(cur).hexdigest() not in {e.get(\"sha256\") for e in chain if isinstance(e, dict)}:"),
 ("W13 p1f13: missing file tolerated", R3, "            errs.append(f\"current file missing: {m}\")", "            pass"),
]
res = []
for name, f, a, b in M:
    d = tempfile.mkdtemp(prefix="ca13mut_")
    try:
        subprocess.run(f"git -C {REPO} archive {REV} | tar -x -C {d}", shell=True, check=True)
        p = os.path.join(d, f); s = open(p).read()
        pairs = a if isinstance(a, list) else [(a, b)]          # one mutant may need several coordinated edits
        bad = [s.count(x) for x, _ in pairs if s.count(x) != 1]
        if bad:
            res.append({"mutant": name, "file": f, "status": f"NOT_APPLIED(count={bad})"}); print(name, "NOT APPLIED", bad); continue
        for x, y in pairs:
            s = s.replace(x, y)
        open(p, "w").write(s)
        t0 = time.time()
        r = subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *TESTS], cwd=d, capture_output=True, text=True,
                           env={**os.environ, "GIT_DIR": REPO + "/.git", "PYTHONDONTWRITEBYTECODE": "1"}, timeout=900)
        last = [l for l in r.stdout.splitlines() if l.strip()][-1] if r.stdout.strip() else ""
        first_fail = next((l for l in r.stdout.splitlines() if l.startswith("FAILED")), "")
        st = "KILLED" if r.returncode != 0 else "SURVIVED"
        res.append({"mutant": name, "file": f, "status": st, "summary": last, "first_failure": first_fail, "secs": round(time.time() - t0, 1)})
        print(f"{st:9s} {name} | {first_fail[:110]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
json.dump({"rev": REV, "tests": TESTS, "results": res,
           "killed": sum(r["status"] == "KILLED" for r in res), "total": len(res)}, open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"killed {sum(r['status']=='KILLED' for r in res)}/{len(res)}")
