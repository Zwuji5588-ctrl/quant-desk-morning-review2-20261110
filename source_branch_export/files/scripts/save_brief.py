#!/usr/bin/env python3
"""Phase 3i: save a morning brief without ever overwriting. Writes reports/brief_YYYY-MM-DD.md (Beijing date),
or _v2/_v3... if taken, then appends {path, sha256, generated_at_bj/utc, run_id, data_date} to reports/brief_registry.jsonl
(hash-chained). Usage: save_brief.py --run-id ID --data-date YYYY-MM-DD [--file BRIEF.md | < BRIEF.md] [--root DESK]
morning-20261110 review 2: before saving, the brief is checked against the run artifacts and CC_v1 closed-bar status
(src/paper/brief_facts.py). If the check fails, cannot be completed, or crashes, a loud banner is put ON TOP of the
original text (which is kept verbatim below it) and the registry record carries consistency.status.
morning-20261110 review 3 (P0): there is NO way to choose the consumer time. The staleness check and the file name
use the real current UTC clock (_utcnow); no CLI option, env var or config value can move it. Tests
replace _utcnow with monkeypatch in-process; that is not a production entry point."""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def _utcnow() -> datetime:
    """The only clock of this script: real current UTC."""
    return datetime.now(timezone.utc)


def _parser() -> argparse.ArgumentParser:
    a = argparse.ArgumentParser(description="Save a morning brief (never overwrites; consistency-checked).")
    a.add_argument("--run-id", required=True); a.add_argument("--data-date", required=True)
    a.add_argument("--file"); a.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    return a


def _consistency(root: Path, run_id: str, body: bytes, now_utc: datetime) -> tuple[bytes, dict]:
    try:
        from paper import brief_facts as BF
    except Exception as e:  # cannot even load the checker: still loud
        res = {"status": "NOT_VERIFIED", "problems": [], "warnings": [], "not_verified": [f"一致性检查模块无法加载：{e!r}"]}
        b = "\n".join(["# ⚠️ 晨报一致性检查未通过（NOT_VERIFIED）", "", f"- ❓ 尚未验证：{res['not_verified'][0]}", "", "---", ""]) + "\n"
        return b.encode("utf-8") + body, res
    try:
        import yaml
        wl = yaml.safe_load((root / "config" / "watchlist.yaml").read_text())
        syms = {"us": list(wl["markets"]["us"]["symbols"]), "crypto": list(wl["markets"]["crypto"]["symbols"])}
        st = BF.symbol_statuses(BF.dirs_for_root(root), syms, now_utc=now_utc)
        rr = BF.run_record_from_artifacts(root / "reports" / "phase3e" / "runs" / run_id, root / "reports" / "phase3k" / "hold_registry.jsonl")
    except Exception as e:
        st, rr = {}, {"run_id": run_id, "problems": [], "not_verified": [f"一致性检查输入无法读取：{e!r}"]}
    text, res = BF.verify_and_mark(body.decode("utf-8", errors="replace"), run_record=rr, statuses=st)
    return text.encode("utf-8"), res


def main(argv=None) -> int:
    A = _parser().parse_args(argv)
    root = Path(A.root)
    # phase 3 acceptance (DEF-A1): checker code always comes from this script's own repository; --root selects data only
    # (a data root must not be able to ship its own brief_facts / candle_closure, e.g. one that ignores the real clock).
    own_src = str(Path(__file__).resolve().parents[1] / "src")
    if own_src in sys.path:
        sys.path.remove(own_src)
    sys.path.insert(0, own_src)
    from paper import failstop as FS
    body = Path(A.file).read_bytes() if A.file else sys.stdin.buffer.read()
    if not body.strip():
        sys.exit("empty brief; nothing saved")
    now = _utcnow()  # one real clock reading for staleness and for the file name
    body, consistency = _consistency(root, A.run_id, body, now)
    bj = now.astimezone(ZoneInfo("Asia/Shanghai")); day = bj.strftime("%Y-%m-%d")
    rep = root / "reports"; i = 1
    while True:
        p = rep / (f"brief_{day}.md" if i == 1 else f"brief_{day}_v{i}.md")
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644); break   # O_EXCL: never overwrite, race-safe
        except FileExistsError:
            i += 1
    with os.fdopen(fd, "wb") as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    rec = {"path": str(p.relative_to(root)), "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
           "generated_at_bj": bj.isoformat(), "generated_at_utc": now.isoformat(), "run_id": A.run_id, "data_date": A.data_date, "version": i,
           "consistency": consistency}
    FS.chain_append(rep / "brief_registry.jsonl", rec)
    print(json.dumps(rec, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
