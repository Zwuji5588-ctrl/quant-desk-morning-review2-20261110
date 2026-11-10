"""Test-level content-access guard for SYNTHETIC "official" files (DEF-W1 R2).

A single process-wide audit hook (audit hooks cannot be removed) that is inert unless armed. While armed it records
and BLOCKS (PermissionError, before the syscall) any open / os.open / sqlite3.connect / shutil.copyfile / os.link /
mmap targeting an armed file, identified by realpath AND by (st_dev, st_ino) — so hardlinks and symlinks are caught.
Only synthetic files under tmp are ever armed.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import sqlite3
import sys
from pathlib import Path

_STATE = {"armed": False, "paths": set(), "ids": set(), "hits": [], "busy": False}


def _ident(p):
    try:
        s = os.stat(p)
        return (s.st_dev, s.st_ino)
    except (OSError, ValueError, TypeError):
        return None


def _target_hit(t) -> bool:
    if isinstance(t, int):
        return False
    try:
        s = os.fsdecode(t)
    except Exception:
        return False
    if s.startswith("file:"):
        s = s[5:].split("?", 1)[0]
    if not s or s == ":memory:":
        return False
    return os.path.realpath(s) in _STATE["paths"] or _ident(s) in _STATE["ids"]


def _hook(event, args):
    if not _STATE["armed"] or _STATE["busy"]:
        return
    hit = None
    if event in ("open", "sqlite3.connect") and args and _target_hit(args[0]):
        hit = args[0]
    elif event in ("shutil.copyfile", "os.link") and len(args) >= 2 and (_target_hit(args[0]) or _target_hit(args[1])):
        hit = args[:2]
    elif event == "mmap.__new__" and args and isinstance(args[0], int) and args[0] >= 0:
        try:
            s = os.fstat(args[0]); ident = (s.st_dev, s.st_ino)
        except OSError:
            ident = None
        if ident in _STATE["ids"]:
            hit = f"fd={args[0]}"
    if hit is not None:
        _STATE["hits"].append((event, repr(hit)))
        raise PermissionError(f"w1r2 content guard: {event} on armed synthetic official file: {hit!r}")


if not getattr(sys, "_w1r2_content_guard_installed", False):
    sys.addaudithook(_hook)
    sys._w1r2_content_guard_installed = True


class _Arm:
    def __init__(self):
        self.hits = []


@contextlib.contextmanager
def armed(files):
    assert not _STATE["armed"], "content guard already armed"
    files = [Path(f) for f in files]
    for f in files:
        assert str(f).startswith("/tmp/"), f"only synthetic tmp files may be armed: {f}"
    _STATE.update(armed=True, paths={os.path.realpath(f) for f in files}, ids={i for i in map(_ident, files) if i}, hits=[])
    res = _Arm()
    try:
        yield res
    finally:
        res.hits = list(_STATE["hits"])
        _STATE.update(armed=False, paths=set(), ids=set(), hits=[])


DEFAULT_RELS = (
    "db/desk.sqlite",
    "reports/phase3k/hold_registry.jsonl",
    "reports/phase3/forward_ledger/forward_chain.jsonl",
    "reports/phase3e/runs_index.jsonl",
    "reports/builder_paper_20261104.json",
    "reports/builder_paper_20261105.json",
)


def build_synthetic_official_root(root: Path) -> Path:
    """Synthetic official root from scratch (never copies anything from the real official root)."""
    root = Path(root)
    assert str(root).startswith("/tmp/")
    db = root / "db/desk.sqlite"
    db.parent.mkdir(parents=True)
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE synthetic_fixture(marker TEXT)")
    c.execute("INSERT INTO synthetic_fixture VALUES ('SYNTHETIC-W1R2-OFFICIAL-ROOT')")
    c.commit(); c.close()
    for rel in DEFAULT_RELS[1:]:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('{"synthetic": true, "file": "%s"}\n' % rel)
    return root


def synthetic_content_sha(p) -> str:
    """Content hash — ONLY for synthetic tmp files (asserted)."""
    assert str(p).startswith("/tmp/")
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def synthetic_logical_dump_sha(p) -> str:
    assert str(p).startswith("/tmp/")
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()
    finally:
        c.close()
