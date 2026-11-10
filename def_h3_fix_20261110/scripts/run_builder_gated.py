#!/usr/bin/env python3
"""THE ONLY allowed Builder entry point (Phase 3j). Runs the locked Builder (src/jobs/builder_paper.py, unmodified) but
wraps shadow_runner.run_all_gated at runtime so the continuity gate CG_v1 runs AFTER Builder's own re-fetch and BEFORE any
ledger/order processing. Versions whose ledgers fail the gate are not passed to the locked runner at all; WAITING_DATA records
with reasons go to the run folder only (ledger_records.jsonl), never to ledger chains. Versions that pass still go through the
locked runner's own dual-source + fill-date checks unchanged.
No bypass switch: there is no flag/env to skip the gate. Gate-code integrity is checked against the append-only gate registry;
mismatch => all WAITING_DATA. In the real workspace any QD_* test variable is refused (test mode cannot touch real ledgers).
Usage: .venv/bin/python scripts/run_builder_gated.py"""
from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REAL_WORKSPACE = Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src/jobs"))
GATE_FILES = ["scripts/continuity_gate.py", "scripts/run_builder_gated.py"]
REGISTRY = ROOT / "reports/phase3j/gate_registry.jsonl"
# ER_v1 (Phase 3k) entry restriction: ledger guard (.pth-loaded) + read-only modes + operator HOLD
ER_FILES = ["scripts/qd_ledger_guard.py", "scripts/ledger_perms.py", "scripts/run_builder_gated.py", "scripts/continuity_gate.py"]
PTH = "/workspace/quant-desk/.venv/lib/python3.13/site-packages/qd_ledger_guard.pth"
ER_REGISTRY = ROOT / "reports/phase3k/entry_restriction_registry.jsonl"
HOLD_REGISTRY = ROOT / "reports/phase3k/hold_registry.jsonl"


def er_hash(root: Path = ROOT) -> str:
    h = hashlib.sha256()
    for f in ER_FILES:
        h.update(f.encode()); h.update(hashlib.sha256((root / f).read_bytes()).digest())
    h.update(b"pth"); h.update(hashlib.sha256(Path(PTH).read_bytes()).digest())
    return h.hexdigest()


def _latest(path: Path, typ: str):
    if not path.exists():
        return None
    recs = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    recs = [r for r in recs if r.get("type") == typ]
    return recs[-1] if recs else None


_HOLD_REQUIRED = ("type", "state", "by", "seq", "ts_utc", "prev_hash", "hash")
_HOLD_ALLOWED = frozenset(_HOLD_REQUIRED + ("note",))
_HOLD_KNOWN_STATES = ("HOLD", "RELEASED")
LAST_HOLD_CHAIN: tuple[str, str] = ("INVALID:not_checked", "")


def hold_chain_status(path: Path) -> tuple[str, str]:
    """DEF-H3: verify the WHOLE operator-HOLD hash chain from genesis. Diagnostic only, never a release decision.
    Returns (verdict, detail); verdict is VALID_HOLD, VALID_RELEASED_UNCONFIRMED or INVALID:<reason>.
    Strict: every line must be one complete JSON record ending in a newline (no blank, partial or extra lines); each record
    must have exactly the hold-record fields, type=hold, a known state, seq == position, prev_hash == previous hash and
    hash == failstop._sha(record without hash). The same file must also pass the formal failstop.chain_verify with the
    same record count and tip hash. Any error => INVALID."""
    try:
        from paper import failstop as FS
        raw = Path(path).read_bytes()
        if not raw:
            return "INVALID:empty", str(path)
        text = raw.decode("utf-8")
        if not text.endswith("\n"):
            return "INVALID:incomplete_tail", "last line has no terminating newline"
        lines = text[:-1].split("\n")
        if len(text.splitlines()) != len(lines):
            return "INVALID:line_split", "line separators other than \\n"
        prev = "0" * 64
        for i, line in enumerate(lines):
            if not line.strip() or line != line.strip():
                return "INVALID:blank_or_padded_line", f"line {i + 1}"
            r = json.loads(line)
            if not isinstance(r, dict) or set(r) - _HOLD_ALLOWED or any(k not in r for k in _HOLD_REQUIRED):
                return "INVALID:fields", f"line {i + 1}"
            if r["type"] != "hold" or r["state"] not in _HOLD_KNOWN_STATES:
                return "INVALID:type_or_state", f"line {i + 1}: {str(r.get('type'))[:20]}/{str(r.get('state'))[:20]}"
            if type(r["seq"]) is not int or r["seq"] != i:
                return "INVALID:seq", f"line {i + 1}"
            if r["prev_hash"] != prev:
                return "INVALID:prev_hash", f"line {i + 1}"
            if r["hash"] != FS._sha({k: v for k, v in r.items() if k != "hash"}):
                return "INVALID:hash", f"line {i + 1}"
            prev = r["hash"]
        fv = FS.chain_verify(Path(path))
        if not (isinstance(fv, dict) and fv.get("ok") is True and fv.get("records") == len(lines) and fv.get("tip_hash") == prev):
            return "INVALID:failstop_chain_verify", str(fv)[:200]
        last = r["state"]
        detail = f"records={len(lines)} tip={prev}"
        return ("VALID_HOLD" if last == "HOLD" else "VALID_RELEASED_UNCONFIRMED"), detail
    except Exception as e:  # noqa: BLE001 - fail closed on anything
        return "INVALID:error", f"{type(e).__name__}: {str(e)[:200]}"


def hold_state() -> str:
    """Operator HOLD at the Builder entry (DEF-H3, U-05). Fail closed: ALWAYS "HOLD" in this build.
    A valid chain whose last record is RELEASED is NOT honoured: a locally recomputed hash chain cannot prove user
    approval and no offline checkpoint (DEF-H1/H2) is implemented. Broken/missing/unknown chains are HOLD as well.
    hold_chain_status() is evaluated for diagnostics only; its result can never turn this into RELEASED."""
    global LAST_HOLD_CHAIN
    try:
        LAST_HOLD_CHAIN = hold_chain_status(HOLD_REGISTRY)
    except Exception as e:  # noqa: BLE001
        LAST_HOLD_CHAIN = ("INVALID:error", f"{type(e).__name__}")
    return "HOLD"



def classify_blocked_result(fail_closed: bool, err_s: str) -> str:
    """Map fail-closed errors to WAITING_DATA vs PERSISTENCE_ERROR vs HALTED.

    Data / hash-mismatch stay WAITING_DATA (can auto-retry).
    Ledger I/O or unreadable chain must NOT be recorded as ordinary WAITING_DATA.
    0 fills does not prove the action never started; persist uncertainty blocks later runs.
    """
    err_s = str(err_s or "")
    if not fail_closed:
        return "WAITING_DATA"
    if "unregistered gate" in err_s or "unregistered entry-restriction" in err_s:
        return "WAITING_DATA"
    ledger_hints = ("chain.jsonl", "forward_chain", "forward_ledger", "desk.sqlite",
                    "/risk1/", "/challengers/", "halts.jsonl")
    persist_tokens = (
        "JSONDecodeError", "IsADirectoryError", "FileNotFoundError",
        "ENOSPC", "EROFS", "No space left", "Read-only file system",
        "no successfully processed day",
    )
    persist = any(tok in err_s for tok in persist_tokens)
    if "PermissionError" in err_s and any(h in err_s for h in ledger_hints):
        persist = True
    if persist:
        return "PERSISTENCE_ERROR"
    return "WAITING_DATA"


def gate_code_hash(root: Path = ROOT) -> str:
    h = hashlib.sha256()
    for f in GATE_FILES:
        h.update(f.encode()); h.update(hashlib.sha256((root / f).read_bytes()).digest())
    return h.hexdigest()


def registered_hash() -> str | None:
    if not REGISTRY.exists():
        return None
    recs = [json.loads(x) for x in REGISTRY.read_text().splitlines() if x.strip()]
    locks = [r for r in recs if r.get("type") == "gate_lock"]
    return locks[-1]["gate_code_hash"] if locks else None


def main() -> int:
    from common.path_isolation import isolation_enabled, require_isolated_root, IsolationError
    if isolation_enabled():
        try:
            require_isolated_root(ROOT)
        except IsolationError as e:
            print(f"REFUSED: path isolation: {e}", file=sys.stderr)
            return 4
    qd = sorted(k for k in os.environ if k.startswith("QD_"))
    if ROOT.resolve() == REAL_WORKSPACE.resolve() and qd:
        print(f"REFUSED: test variables {qd} are not allowed in the real workspace (test mode may never write real ledgers)", file=sys.stderr)
        return 2
    import qd_ledger_guard as LG, ledger_perms as LP
    if ROOT.resolve() == REAL_WORKSPACE.resolve() and not LG.LOADED_VIA_PTH:
        print("REFUSED: ER_v1 ledger guard is not loaded via the venv .pth; fail closed", file=sys.stderr)
        return 3
    LG.install(ROOT)
    win = {"open": False}
    import builder_paper as BP
    from paper import shadow_runner as SR, sched_data as SD, run_gate as RG
    import continuity_gate as CG
    orig = SR.run_all_gated

    def gated(run, nvda_raw, spy_raw, cost, code_hash_val, now_utc=None):
        # fail-safe HALT appends only (halts.jsonl), so Builder's exception handler can halt versions; no ledger writes
        hp = ROOT / "reports/phase3d/halts.jsonl"
        if hp.exists():
            os.chmod(hp, hp.stat().st_mode | 0o200)
        LG.issue(ROOT, lambda: True, scope="halts"); win["open"] = True
        now_ = now_utc or RG.now()
        full_map = dict(SR.VERSION_MAP)
        try:
            cur, reg = gate_code_hash(), registered_hash()
            if cur != reg:
                raise RuntimeError(f"gate code hash {cur[:12]} != registered {str(reg)[:12]} (unregistered gate change)")
            erc, err_ = er_hash(), (_latest(ER_REGISTRY, "entry_restriction_lock") or {}).get("er_code_hash")
            if erc != err_:
                raise RuntimeError(f"ER_v1 hash {erc[:12]} != registered {str(err_)[:12]} (unregistered entry-restriction change)")
            yf = {s: SD._raw_unadjusted(s) for s in ("NVDA", "SPY")}
            ft = {s: (RG._meta("us", s) or {}).get("fetch_time_utc") for s in ("NVDA", "SPY")}
            ev = run.dir / "continuity_gate"; ev.mkdir(exist_ok=True)
            res = CG.evaluate(ROOT, full_map, SR.LINE1, yf, now_, lambda s, a, b: SD.nasdaq_rows(s, a, b, ev),
                              getattr(run, "refetch", None), ft, SD.TOL_REL)
        except Exception as e:
            res = CG.fail_closed(full_map, e)
        res["gate_code_hash"] = gate_code_hash() if all((ROOT / f).exists() for f in GATE_FILES) else None
        led = res["ledgers"]
        hs = hold_state(); res["operator_hold"] = hs
        run.log.info("OPERATOR_HOLD %s (DEF-H3: entry is always HOLD) hold_chain=%s %s", hs, *LAST_HOLD_CHAIN)
        if hs != "RELEASED":
            for v in led.values():
                v["pass"] = False
                v.setdefault("reasons", []).insert(0, "operator HOLD (pt12u): Builder resume not approved; see reports/phase3k/hold_registry.jsonl")
        ok_versions = {n: t for n, t in full_map.items() if led.get(t[0], {}).get("pass") and led.get(t[1], {}).get("pass")}
        blocked = {n: t for n, t in full_map.items() if n not in ok_versions}
        res["passed_versions"], res["blocked_versions"] = sorted(ok_versions), sorted(blocked)
        (run.dir / "continuity_gate.json").write_text(json.dumps(res, indent=1, default=str))
        run.log.info("CONTINUITY_GATE %s passed=%s blocked=%s", CG.GATE_VERSION, sorted(ok_versions), sorted(blocked))
        out = {"gate": {}, "versions": {}}
        if ok_versions:
            LP.unlock(ROOT)
            LG.issue(ROOT, scope="full", verify=lambda: gate_code_hash() == registered_hash() and er_hash() == (_latest(ER_REGISTRY, "entry_restriction_lock") or {}).get("er_code_hash") and hold_state() == "RELEASED")
            win["open"] = True
            run.log.info("ER_v1 write window OPEN for %s", sorted(ok_versions))
            SR.VERSION_MAP = ok_versions
            try:
                out = orig(run, nvda_raw, spy_raw, cost, code_hash_val, now_utc)
            finally:
                SR.VERSION_MAP = full_map
                LG.issue(ROOT, lambda: True, scope="halts")  # close the full window right after the gated ledger step
                LP.lock(ROOT)
                if (ROOT / "reports/phase3d/halts.jsonl").exists():
                    os.chmod(ROOT / "reports/phase3d/halts.jsonl", (ROOT / "reports/phase3d/halts.jsonl").stat().st_mode | 0o200)
                run.log.info("ER_v1 full write window CLOSED (halt-only remains until Builder exits)")
        fc = bool(res.get("fail_closed"))
        err_s = str(res.get("error") or "")
        # Distinguish hash-mismatch fail-closed (keep WAITING_DATA, e2e S12) from
        # ledger persistence failures (PERSISTENCE_ERROR + halt; ISS-0006 WP-J3).
        blocked_status = classify_blocked_result(fc, err_s)
        persist_fault = blocked_status == "PERSISTENCE_ERROR"
        if persist_fault:
            from paper import failstop as _FS
        for n, (f, r, syms) in blocked.items():
            vrec = {}
            for kind, vid in (("full", f), ("risk1", r)):
                rs = led.get(vid, {}).get("reasons") or ["paired ledger failed the continuity gate"]
                if led.get(vid, {}).get("pass"):
                    rs = ["paired ledger failed the continuity gate"]
                reason = f"continuity gate {CG.GATE_VERSION}: " + " | ".join(rs) + "; no formal signals/fills this run"
                result = blocked_status if fc else "WAITING_DATA"
                if persist_fault:
                    result = "PERSISTENCE_ERROR"
                    if not _FS.is_halted(vid):
                        _FS.halt(vid, "ledger_persistence_failure", res.get("error"))
                run.record(version_id=n, ledger_id=vid, ledger_kind=kind, result=result, reason=reason,
                           data_date=led.get(vid, {}).get("latest_complete_session"), processed_bars=[], gate=CG.GATE_VERSION)
                vrec[kind] = {"ledger_id": vid, "result": result, "reason": reason}
            out["versions"][n] = vrec
        out["continuity_gate"] = {k: res.get(k) for k in ("gate_version", "gate_code_hash", "passed_versions", "blocked_versions", "fail_closed", "error")}
        return out

    SR.run_all_gated = gated
    try:
        BP.main()
    finally:
        LG.revoke(ROOT)
        if win["open"]:
            LP.lock(ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
