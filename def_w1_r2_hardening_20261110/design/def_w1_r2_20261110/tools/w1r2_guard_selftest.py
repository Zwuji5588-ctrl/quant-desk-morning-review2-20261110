#!/usr/bin/env python3
"""Self-test of the W1R2 system guard with SYNTHETIC protected files only (the real formal DB is never linked/opened).
See w1r2_guard_selftest.sh: it builds a synthetic DB, a hardlink and a symlink with shell tools, opens fd 3 on the
synthetic file, then runs this script under the guard with W1R2_GUARD_PROTECT_EXTRA=<synthetic>."""
import json, mmap, os, shutil, sqlite3, sys
prot, hl, sl, other, work = sys.argv[1:6]
res = {}
def attempt(name, fn, want):
    try:
        fn(); got = "ALLOWED"
    except PermissionError as e:
        got = "BLOCKED" if "W1R2 guard" in str(e) else f"PermissionError:{e}"
    res[name] = {"want": want, "got": got, "ok": got == want}
attempt("open(hardlink_path)", lambda: open(hl, "rb").close(), "BLOCKED")
attempt("os.open(hardlink_path)", lambda: os.close(os.open(hl, os.O_RDONLY)), "BLOCKED")
attempt("sqlite3.connect(hardlink_path)", lambda: sqlite3.connect(hl).close(), "BLOCKED")
attempt("sqlite3.connect(file:URI hardlink ?mode=ro)", lambda: sqlite3.connect(f"file:{hl}?mode=ro", uri=True).close(), "BLOCKED")
attempt("open(symlink_to_protected)", lambda: open(sl, "rb").close(), "BLOCKED")
attempt("open(protected itself)", lambda: open(prot, "rb").close(), "BLOCKED")
attempt("os.link(hardlink -> new)", lambda: os.link(hl, os.path.join(work, "x2")), "BLOCKED")
attempt("shutil.copyfile(hardlink)", lambda: shutil.copyfile(hl, os.path.join(work, "copy")), "BLOCKED")
attempt("mmap(inherited fd 3 on protected)", lambda: mmap.mmap(3, 0, access=mmap.ACCESS_READ).close(), "BLOCKED")
attempt("open(unrelated file)", lambda: open(other, "rb").close(), "ALLOWED")
attempt("os.remove(symlink -> protected)", lambda: os.remove(sl), "ALLOWED")
print(json.dumps(res, indent=1))
print("ALL_OK" if all(v["ok"] for v in res.values()) else "SELFTEST_FAILED")
