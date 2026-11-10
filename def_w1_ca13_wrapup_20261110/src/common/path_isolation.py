"""Test/runtime path isolation (WP-J2).

Refuse writes and result-follows that land on the official desk root.
Does NOT claim to stop a same-user attacker who can chmod/ptrace/edit this file.
"""
from __future__ import annotations

import os
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Iterable

OFFICIAL_ROOT = Path("/workspace/quant-desk")
SENSITIVE_RELATIVE = (
    "db/desk.sqlite",
    "db/desk.sqlite-wal",
    "db/desk.sqlite-shm",
    "reports/phase3k/hold_registry.jsonl",
    "reports/phase3/forward_ledger/forward_chain.jsonl",
    "reports/phase3/forward_ledger",
    "reports/phase3d/risk1",
    "reports/phase3d/halts.jsonl",
    "reports/phase3d/provenance",
    "reports/phase3c/challengers",
    "reports/phase3e/runs_index.jsonl",
    "reports/phase3_freeze/exec_lock_audit.jsonl",
    "reports/phase3j/gate_registry.jsonl",
    "reports/phase3k/entry_restriction_registry.jsonl",
)


class IsolationError(RuntimeError):
    """Raised when a path would escape the isolated test root or touch official state."""


def official_root() -> Path:
    try:
        return OFFICIAL_ROOT.resolve(strict=False)
    except Exception:
        return OFFICIAL_ROOT


def isolation_enabled() -> bool:
    return os.environ.get("QD_REQUIRE_ISOLATION") == "1" or bool(os.environ.get("QD_TEST_ROOT"))


def make_test_root(prefix: str = "quant_desk_test_") -> Path:
    name = f"{prefix}{uuid.uuid4().hex[:12]}"
    root = Path(tempfile.gettempdir()) / name
    root.mkdir(parents=True, exist_ok=False)
    return root.resolve()


def _is_under(child: Path, parent: Path) -> bool:
    try:
        child.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except (ValueError, OSError):
        return False


def walk_symlink_escape(path: Path, test_root: Path | None) -> str | None:
    """Return a reason if any symlink component resolves into the official tree (and not test_root)."""
    off = official_root()
    cur = Path(path)
    parts = []
    # Inspect each existing prefix
    try:
        acc = Path(cur.anchor) if cur.anchor else Path("/")
        if not cur.is_absolute():
            acc = Path.cwd()
            segs = cur.parts
        else:
            segs = cur.parts[1:]
        for seg in segs:
            acc = acc / seg
            if acc.is_symlink():
                target = acc.resolve(strict=False)
                if _is_under(target, off):
                    if test_root is None or not _is_under(target, Path(test_root).resolve(strict=False)):
                        return f"symlink {acc} -> {target} escapes into official root"
            if not acc.exists():
                break
    except OSError as e:
        return f"symlink inspect failed: {e}"
    return None


def contains_traversal(raw: str | os.PathLike) -> bool:
    s = os.fsdecode(raw).replace("\\", "/")
    return "/../" in f"/{s}/" or s.endswith("/..") or s.startswith("../") or "/.." in s.split("/")


def resolve_strict(path: os.PathLike | str, *, test_root: Path | None = None) -> Path:
    raw = Path(path)
    if contains_traversal(str(path)):
        # still resolve, but mark; caller decides — we reject traversal that lands official
        pass
    reason = walk_symlink_escape(raw, test_root)
    if reason:
        raise IsolationError(reason)
    try:
        return raw.resolve(strict=False)
    except OSError as e:
        raise IsolationError(f"cannot resolve {path}: {e}") from e


def is_official_sensitive(path: os.PathLike | str, *, test_root: Path | None = None) -> bool:
    off = official_root()
    rp = resolve_strict(path, test_root=test_root)
    if test_root is not None and _is_under(rp, Path(test_root).resolve(strict=False)):
        return False
    if not _is_under(rp, off):
        return False
    # Any path under official desk is treated as official (not only "sensitive" suffixes),
    # because runs_index / manifests / db all live there.
    return True


def assert_safe_target(path: os.PathLike | str, *, test_root: Path | None, allow_missing: bool = True) -> Path:
    """Reject official paths, symlink escapes, and traversal into official. No silent fallback."""
    if test_root is None:
        raise IsolationError("test_root is required; refusing to proceed without an explicit isolated root")
    tr = Path(test_root).resolve(strict=False)
    if is_official_sensitive(tr):
        raise IsolationError(f"test_root itself is inside official desk: {tr}")
    raw = str(path)
    rp = resolve_strict(path, test_root=tr)
    if contains_traversal(raw):
        # traversal is allowed only if the resolved path stays inside test_root
        if not _is_under(rp, tr):
            raise IsolationError(f"path traversal escapes test root: {path} -> {rp}")
    if is_official_sensitive(rp, test_root=tr):
        raise IsolationError(f"refusing official path {rp}")
    if not _is_under(rp, tr):
        raise IsolationError(f"path {rp} is not inside test_root {tr}")
    return rp


def require_isolated_root(root: os.PathLike | str) -> Path:
    """Called at process start when QD_REQUIRE_ISOLATION=1 or QD_TEST_ROOT is set."""
    env_root = os.environ.get("QD_TEST_ROOT")
    if not env_root:
        raise IsolationError("QD_REQUIRE_ISOLATION set but QD_TEST_ROOT missing; refusing silent fallback")
    tr = Path(env_root)
    rp = assert_safe_target(root, test_root=tr)
    return rp


def refuse_official_manifest(manifest: os.PathLike | str, *, test_root: Path) -> Path:
    return assert_safe_target(manifest, test_root=test_root)


def sanitize_copied_index(copy_root: Path) -> dict:
    """Wipe a copied official runs_index so last-line fallback cannot escape the copy."""
    idx = Path(copy_root) / "reports/phase3e/runs_index.jsonl"
    info = {"path": str(idx), "existed": idx.exists(), "cleared": False}
    if idx.exists():
        idx.write_text("")
        info["cleared"] = True
    return info


def snapshot_official(paths: Iterable[str] | None = None) -> dict:
    """Metadata-only snapshot of official state (DEF-W1 R2).

    Uses os.stat ONLY - never reads file content (no read_bytes/open/SQLite connect/mmap/copy/content hash), so it
    may be called on the real official root without opening the formal desk.sqlite. ``ctime_ns`` changes on every
    content write (it cannot be reset from user space), ``dev``/``ino`` change on replacement, so a modification
    with a restored mtime and same size is still detected. Content hashes, where needed, are computed by tests on
    synthetic tmp files only.
    """
    off = official_root()
    rels = list(paths) if paths is not None else [
        "db/desk.sqlite",
        "reports/phase3k/hold_registry.jsonl",
        "reports/phase3/forward_ledger/forward_chain.jsonl",
        "reports/phase3e/runs_index.jsonl",
        "reports/builder_paper_20261104.json",
        "reports/builder_paper_20261105.json",
    ]
    out = {}
    for rel in rels:
        p = off / rel
        try:
            st = os.stat(p)
        except FileNotFoundError:
            out[rel] = {"exists": False}
            continue
        if not stat.S_ISREG(st.st_mode):
            out[rel] = {"exists": False}
            continue
        out[rel] = {
            "exists": True,
            "size": st.st_size,
            "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns,
            "dev": st.st_dev,
            "ino": st.st_ino,
            "nlink": st.st_nlink,
            "mode": st.st_mode,
        }
    return out


def diff_snapshots(before: dict, after: dict) -> list[str]:
    changed = []
    for k in sorted(set(before) | set(after)):
        if before.get(k) != after.get(k):
            changed.append(k)
    return changed
