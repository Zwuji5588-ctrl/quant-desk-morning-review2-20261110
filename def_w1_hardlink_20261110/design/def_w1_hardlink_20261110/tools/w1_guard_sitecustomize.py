# DEF-W1 round safety net (not part of the repo): block and log any attempt by a Python process to open,
# sqlite-connect or hard-link a path that resolves into the formal db/ directory.
import os, sys
_FORMAL_DB_DIR = "/workspace/quant-desk/db/"
_LOG = os.environ.get("W1_GUARD_LOG", "/tmp/w1_guard/guard_events.log")
def _hit(p):
    try:
        if isinstance(p, int):
            return False
        s = os.fsdecode(p)
        if s.startswith("file:"):
            s = s[5:].split("?", 1)[0]
        return (os.path.realpath(s) + "/").startswith(_FORMAL_DB_DIR) or os.path.realpath(s).startswith(_FORMAL_DB_DIR)
    except Exception:
        return False
def _hook(event, args):
    if event in ("open", "sqlite3.connect", "os.link", "os.rename", "os.remove", "os.truncate", "shutil.copyfile"):
        paths = args[:2] if event in ("os.link", "os.rename", "shutil.copyfile") else args[:1]
        for p in paths:
            if _hit(p):
                with open(_LOG, "a") as f:   # log path is outside the formal dir
                    f.write(f"BLOCKED pid={os.getpid()} event={event} path={p!r} argv={sys.argv[:3]!r}\n")
                raise PermissionError(f"W1 guard: {event} on formal db path blocked: {p!r}")
sys.addaudithook(_hook)
