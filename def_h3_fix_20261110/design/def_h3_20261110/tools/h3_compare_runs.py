#!/usr/bin/env python3
"""逐项比较两份 pytest -rA 日志的每个测试结果。用法：h3_compare_runs.py BASE_LOG FIX_LOG"""
import re, sys
from collections import Counter
def parse(p):
    out = {}
    for l in open(p, encoding="utf-8"):
        m = re.match(r"^(PASSED|FAILED|ERROR|XFAIL|XPASS|SKIPPED)\s+(\S+)", l)
        if m:
            out[m.group(2)] = m.group(1)
    return out
b, f = parse(sys.argv[1]), parse(sys.argv[2])
print(f"base: {len(b)} results {dict(Counter(b.values()))}")
print(f"fix : {len(f)} results {dict(Counter(f.values()))}")
missing = sorted(set(b) - set(f)); new = sorted(set(f) - set(b))
changed = sorted(k for k in set(b) & set(f) if b[k] != f[k])
print(f"tests in base but not in fix (deleted/renamed): {len(missing)}"); [print("  -", k) for k in missing]
print(f"new tests only in fix: {len(new)}  outcomes {dict(Counter(f[k] for k in new))}")
for k in new:
    if not k.startswith("tests/test_def_h3_hold_chain_fail_closed.py::"):
        print("  NEW OUTSIDE H3 FILE:", k)
print(f"same test, different outcome: {len(changed)}"); [print(f"  {b[k]} -> {f[k]}  {k}") for k in changed]
xb = sorted(k for k, v in b.items() if v in ("XFAIL", "XPASS")); xf = sorted(k for k, v in f.items() if v in ("XFAIL", "XPASS"))
print(f"xfail/xpass set identical: {xb == xf}  ({len(xb)} vs {len(xf)})")
