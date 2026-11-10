#!/usr/bin/env python3
"""sha_lookup.py — read-only old->new commit SHA lookup for the planned history rewrite (t44ua12).

Never modifies any file, never opens a database, never needs the old (sensitive) git objects.
Map format (TSV, header required): old_sha  new_sha_preview  old_tree  new_tree  status  superseded_by
  status = MAPPED | EXCLUDED_REFLOG_ONLY  (EXCLUDED rows: no new SHA; superseded_by = old SHA of the mapped successor)

Commands
  check   --map M                       validate map integrity
  resolve --map M TOKEN...              old (7..40 hex) -> new; statuses MAPPED / EXCLUDED_REFLOG_ONLY / AMBIGUOUS / NOT_FOUND / INVALID
  reverse --map M TOKEN...              new -> old
  verify  --map M --git-dir NEW.git     every MAPPED new SHA exists in NEW.git and its tree == new_tree
  scan    --map M FILE...               count commit-SHA tokens in files that resolve via the map
                                        (prints paths, line numbers, token lengths and SHAs only; never line content)
Exit: 0 ok; 3 some token unresolved / verify failure; 2 usage or map error.
"""
import json, re, subprocess, sys

HEX40 = re.compile(r"^[0-9a-f]{40}$")
TOKEN = re.compile(r"(?<![0-9A-Fa-f])[0-9a-fA-F]{7,40}(?![0-9A-Fa-f])")   # same boundary rule as t44ua10, but case-insensitive
STATUSES = {"MAPPED", "EXCLUDED_REFLOG_ONLY"}


class MapError(Exception):
    pass


def load_map(path):
    rows = {}
    news = {}
    with open(path, encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        if header[:6] != ["old_sha", "new_sha_preview", "old_tree", "new_tree", "status", "superseded_by"]:
            raise MapError("bad header")
        for n, line in enumerate(fh, 2):
            f = line.rstrip("\n").split("\t")
            if len(f) < 6:
                raise MapError(f"line {n}: expected 6 columns")
            old, new, otree, ntree, st, sup = (x.strip().lower() if i != 4 else x.strip() for i, x in enumerate(f[:6]))
            if not HEX40.match(old):
                raise MapError(f"line {n}: old_sha not 40-hex")
            if st not in STATUSES:
                raise MapError(f"line {n}: bad status")
            if old in rows:
                raise MapError(f"line {n}: duplicate old_sha {old}")
            if st == "MAPPED":
                if not HEX40.match(new) or not HEX40.match(ntree):
                    raise MapError(f"line {n}: MAPPED row needs 40-hex new_sha and new_tree")
                if new in news:
                    raise MapError(f"line {n}: new_sha {new} not injective")
                news[new] = old
            else:
                if new:
                    raise MapError(f"line {n}: EXCLUDED row must not have a new_sha")
                if not HEX40.match(sup):
                    raise MapError(f"line {n}: EXCLUDED row needs superseded_by")
            rows[old] = {"old": old, "new": new or None, "old_tree": otree or None, "new_tree": ntree or None,
                         "status": st, "superseded_by": sup or None}
    for r in rows.values():
        if r["status"] == "EXCLUDED_REFLOG_ONLY":
            s = rows.get(r["superseded_by"])
            if not s or s["status"] != "MAPPED":
                raise MapError(f"superseded_by of {r['old']} is not a MAPPED row")
    return rows, news


def _match(keys, tok):
    t = tok.lower()
    if not re.fullmatch(r"[0-9a-f]{7,40}", t):
        return "INVALID", []
    c = [k for k in keys if k.startswith(t)]
    if not c:
        return "NOT_FOUND", []
    if len(c) > 1:
        return "AMBIGUOUS", sorted(c)
    return "OK", c


def resolve(rows, tok):
    st, c = _match(rows.keys(), tok)
    if st != "OK":
        return {"token": tok, "status": st, "candidates": c}
    r = rows[c[0]]
    out = {"token": tok, "status": r["status"], "old": r["old"], "new": r["new"], "new_tree": r["new_tree"]}
    if r["status"] == "EXCLUDED_REFLOG_ONLY":
        s = rows[r["superseded_by"]]
        out.update({"superseded_by_old": s["old"], "superseded_by_new": s["new"]})
    return out


def reverse(news, tok):
    st, c = _match(news.keys(), tok)
    if st != "OK":
        return {"token": tok, "status": st, "candidates": c}
    return {"token": tok, "status": "MAPPED", "new": c[0], "old": news[c[0]]}


def verify(rows, git_dir):
    res = {"checked": 0, "ok": 0, "missing": [], "tree_mismatch": []}
    for r in rows.values():
        if r["status"] != "MAPPED":
            continue
        res["checked"] += 1
        p = subprocess.run(["git", f"--git-dir={git_dir}", "rev-parse", "--verify", "--quiet", r["new"] + "^{tree}"],
                           capture_output=True, text=True)
        if p.returncode != 0:
            res["missing"].append(r["new"])
        elif p.stdout.strip() != r["new_tree"]:
            res["tree_mismatch"].append(r["new"])
        else:
            res["ok"] += 1
    return res


def scan(rows, paths):
    per_file, refs = {}, []
    for p in paths:
        cnt = {"MAPPED": 0, "EXCLUDED_REFLOG_ONLY": 0, "AMBIGUOUS": 0, "non_commit_hex_tokens": 0}
        with open(p, "rb") as fh:   # read-only
            for ln, raw in enumerate(fh, 1):
                line = raw.decode("utf-8", "replace")
                for m in TOKEN.finditer(line):
                    st, c = _match(rows.keys(), m.group(0))
                    if st == "OK":
                        r = rows[c[0]]
                        cnt[r["status"]] += 1
                        refs.append({"path": p, "line": ln, "token_len": len(m.group(0)), "old": r["old"],
                                     "status": r["status"], "new": r["new"]})
                    elif st == "AMBIGUOUS":
                        cnt["AMBIGUOUS"] += 1
                    else:
                        cnt["non_commit_hex_tokens"] += 1
        per_file[p] = cnt
    return per_file, refs


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 3 or argv[1] != "--map":
        print(__doc__, file=sys.stderr)
        return 2
    cmd, mp, rest = argv[0], argv[2], argv[3:]
    try:
        rows, news = load_map(mp)
    except (MapError, OSError) as e:
        print(f"map error: {e}", file=sys.stderr)
        return 2
    if cmd == "check":
        st = {s: sum(1 for r in rows.values() if r["status"] == s) for s in sorted(STATUSES)}
        print(json.dumps({"rows": len(rows), "by_status": st, "injective": True}))
        return 0
    if cmd in ("resolve", "reverse"):
        if not rest:
            return 2
        bad = 0
        for t in rest:
            r = resolve(rows, t) if cmd == "resolve" else reverse(news, t)
            bad += r["status"] not in STATUSES
            print(json.dumps(r))
        return 3 if bad else 0
    if cmd == "verify":
        if len(rest) != 2 or rest[0] != "--git-dir":
            return 2
        r = verify(rows, rest[1])
        print(json.dumps(r))
        return 0 if r["ok"] == r["checked"] and r["checked"] > 0 else 3
    if cmd == "scan":
        if not rest:
            return 2
        per_file, refs = scan(rows, rest)
        tot = {k: sum(c[k] for c in per_file.values()) for k in ("MAPPED", "EXCLUDED_REFLOG_ONLY", "AMBIGUOUS", "non_commit_hex_tokens")}
        print(json.dumps({"files": len(per_file), "totals": tot}))
        for x in refs:
            print("REF\t%s\t%d\t%d\t%s\t%s\t%s" % (x["path"], x["line"], x["token_len"], x["old"], x["status"], x["new"] or ""))
        return 0 if tot["AMBIGUOUS"] == 0 else 3
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
