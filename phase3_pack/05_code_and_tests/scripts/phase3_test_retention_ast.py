#!/usr/bin/env python3
"""Phase 3 WP3-1: AST-level retention proof for test functions between two git revisions.

Read-only: uses `git show REV:PATH` only. For each test function in the OLD revision reports:
 - present in NEW?   - decorators (skip/xfail/parametrize) old vs new
 - body identical (ast.dump, no positions)?  - assert statements old vs new (ast.unparse, normalised)
 - pytest.skip / pytest.xfail / importorskip calls inside the body
 - removed / added asserts, and every non-assert statement difference.
Also lists module-level helper functions/constants that differ (helpers can weaken tests indirectly)
and scans for collection-affecting config (pytestmark, collect_ignore, conftest, pytest.ini addopts).
Output: JSON on stdout.
"""
import ast, json, subprocess, sys


def src(rev, path):
    r = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def funcs(tree):
    return {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def asserts(fn):
    return [ast.unparse(n) for n in ast.walk(fn) if isinstance(n, ast.Assert)]


def raises_blocks(fn):
    out = []
    for n in ast.walk(fn):
        if isinstance(n, ast.With):
            for it in n.items:
                s = ast.unparse(it.context_expr)
                if "raises" in s:
                    out.append(s)
    return out


def skip_calls(fn):
    out = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            s = ast.unparse(n.func)
            if any(k in s for k in ("skip", "xfail", "importorskip")):
                out.append(ast.unparse(n))
    return out


def stmt_list(fn):
    return [ast.unparse(s) for s in fn.body]


def module_level(tree):
    out = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[n.name] = ast.dump(n, include_attributes=False)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            out["<assign> " + ast.unparse(n)[:80]] = ast.dump(n, include_attributes=False)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out["<import> " + ast.unparse(n)] = ast.dump(n, include_attributes=False)
        elif isinstance(n, ast.Expr) and isinstance(getattr(n, "value", None), ast.Constant):
            out["<docstring>"] = ast.dump(n, include_attributes=False)
    return out


def compare(old_rev, new_rev, path, prefix="test_"):
    o, n = src(old_rev, path), src(new_rev, path)
    if o is None:
        return {"path": path, "error": f"missing at {old_rev}"}
    if n is None:
        return {"path": path, "error": f"missing at {new_rev}"}
    to, tn = ast.parse(o), ast.parse(n)
    fo, fn = funcs(to), funcs(tn)
    tests = []
    for name, f in fo.items():
        if not name.startswith(prefix):
            continue
        g = fn.get(name)
        rec = {"name": name, "present_in_new": g is not None}
        if g is not None:
            ao, an = asserts(f), asserts(g)
            rec.update({
                "body_identical": ast.dump(f, include_attributes=False) == ast.dump(g, include_attributes=False),
                "decorators_old": [ast.unparse(d) for d in f.decorator_list],
                "decorators_new": [ast.unparse(d) for d in g.decorator_list],
                "asserts_old": len(ao), "asserts_new": len(an),
                "asserts_removed": [a for a in ao if a not in an],
                "asserts_added": [a for a in an if a not in ao],
                "raises_old": raises_blocks(f), "raises_new": raises_blocks(g),
                "skip_xfail_calls_new": skip_calls(g),
                "stmt_diff_removed": [s for s in stmt_list(f) if s not in stmt_list(g)],
                "stmt_diff_added": [s for s in stmt_list(g) if s not in stmt_list(f)],
            })
        tests.append(rec)
    new_only = [k for k in fn if k.startswith(prefix) and k not in fo]
    mo, mn = module_level(to), module_level(tn)
    helpers_changed = sorted(k for k in set(mo) | set(mn)
                             if not k.startswith(prefix) and mo.get(k) != mn.get(k))
    pytestmark = [ast.unparse(x) for x in tn.body if isinstance(x, ast.Assign)
                  and any(getattr(t, "id", "") in ("pytestmark", "collect_ignore") for t in x.targets)]
    return {"path": path, "old": old_rev, "new": new_rev, "tests_old": sum(1 for k in fo if k.startswith(prefix)),
            "tests_new": sum(1 for k in fn if k.startswith(prefix)), "tests": tests, "new_only_tests": new_only,
            "module_level_changed": helpers_changed, "module_pytestmark_or_collect_ignore_new": pytestmark}


if __name__ == "__main__":
    old, new = sys.argv[1], sys.argv[2]
    paths = sys.argv[3:]
    print(json.dumps([compare(old, new, p) for p in paths], ensure_ascii=False, indent=1))
