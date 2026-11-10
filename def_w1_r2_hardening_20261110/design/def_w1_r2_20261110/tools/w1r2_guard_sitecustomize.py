# DEF-W1 R2 system-level access guard (test tooling; NOT part of production code). Loaded via PYTHONPATH.
# Blocks — BEFORE the syscall — any open / os.open / sqlite3.connect / mmap / os.link / os.rename / os.remove /
# os.truncate / shutil.copyfile whose target is the formal db/ directory, identified BOTH by path (realpath prefix)
# AND by file identity (st_dev, st_ino) of the formal desk.sqlite and its -wal/-shm, so hardlinks are caught
# regardless of their path. Identities are taken with os.stat (metadata only) at interpreter start.
# W1R2_GUARD_PROTECT_EXTRA (colon-separated) adds synthetic files for the guard self-test only.
import os, sys, traceback
_DIR = "/workspace/quant-desk/db"
_LOG = os.environ.get("W1R2_GUARD_LOG", "/tmp/w1r2_guard/guard_events.log")
_FILES = [_DIR + "/desk.sqlite", _DIR + "/desk.sqlite-wal", _DIR + "/desk.sqlite-shm"]
_FILES += [p for p in os.environ.get("W1R2_GUARD_PROTECT_EXTRA", "").split(":") if p]
_IDS = set()
for _p in _FILES:
    try:
        _s = os.stat(_p); _IDS.add((_s.st_dev, _s.st_ino))
    except OSError:
        pass
_busy = [False]


def _ident(p, follow=True):
    try:
        s = os.stat(p) if follow else os.lstat(p)
        return (s.st_dev, s.st_ino)
    except (OSError, ValueError, TypeError):
        return None


def _path_hit(s, follow=True):
    rp = os.path.realpath(s) if follow else os.path.join(os.path.realpath(os.path.dirname(s) or "."), os.path.basename(s))
    return rp == _DIR or rp.startswith(_DIR + "/")


def _hit(p, follow=True):
    if isinstance(p, int):
        return False
    try:
        s = os.fsdecode(p)
    except Exception:
        return False
    if s.startswith("file:"):
        s = s[5:].split("?", 1)[0]
    if not s or s == ":memory:":
        return False
    if _path_hit(s, follow):
        return True
    return _ident(s, follow) in _IDS


def _block(event, p):
    _busy[0] = True
    try:
        with open(_LOG, "a") as f:
            f.write(f"BLOCKED pid={os.getpid()} event={event} target={p!r} argv={sys.argv[:3]!r}\n")
            f.write("".join(traceback.format_stack(limit=30)[:-2]))
            f.write("----\n")
    finally:
        _busy[0] = False
    raise PermissionError(f"W1R2 guard: {event} on formal db (path or identity) blocked: {p!r}")


def _hook(event, args):
    if _busy[0]:
        return
    if event in ("open", "sqlite3.connect", "os.truncate"):
        if args and _hit(args[0]):
            _block(event, args[0])
    elif event in ("os.link", "shutil.copyfile", "os.rename"):
        if event == "os.rename":   # the link itself is renamed, not its target
            if _hit(args[0], follow=False) or _hit(args[1], follow=False):
                _block(event, args[:2])
        elif _hit(args[0]) or _hit(args[1]):
            _block(event, args[:2])
    elif event == "os.remove":    # removing a symlink does not touch its target -> lstat identity
        if args and _hit(args[0], follow=False):
            _block(event, args[0])
    elif event == "mmap.__new__":
        fd = args[0] if args else -1
        if isinstance(fd, int) and fd >= 0:
            try:
                s = os.fstat(fd)
                ident = (s.st_dev, s.st_ino)
            except OSError:
                ident = None
            if ident in _IDS:
                _block(event, f"fd={fd}")


sys.addaudithook(_hook)
