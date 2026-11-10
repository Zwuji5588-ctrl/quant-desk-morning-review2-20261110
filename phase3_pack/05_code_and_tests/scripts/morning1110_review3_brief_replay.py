#!/usr/bin/env python3
"""morning-20261110 review 3 — replay the REAL 2026-11-10 brief through the hardened consistency check.

Read-only on the formal desk: every input is copied to a temp dir first; the check runs on the copies.
Market state is reconstructed as of the brief's generation time (2026-11-09T23:13:19Z) from the append-only
raw archive (latest archive <= that time per symbol). The archive write time is used as a LEGACY fetch time
(15-min uncertainty applies), which is conservative. Output: reports/morning_20261110/evidence/review3/real_brief_replay.json
"""
from __future__ import annotations

import hashlib, json, shutil, sys, tempfile
from datetime import datetime
from pathlib import Path

BR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BR / "src"))
from paper import brief_facts as BF  # noqa: E402

FORMAL = Path("/workspace/quant-desk")
RUN = "scheduled-20261109T224241Z-c72ed7"
BRIEF_T = "2026-11-09T23:13:19.398829+00:00"
SYMS = {"us": ["NVDA", "SPY", "QQQ", "MSFT"], "crypto": ["BTC", "ETH", "BNB"]}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    formal_before = {k: sha(FORMAL / k) for k in ("reports/phase3k/hold_registry.jsonl", "reports/brief_2026-11-10.md",
                                                   f"reports/phase3e/runs/{RUN}/run_manifest.json",
                                                   f"reports/phase3e/runs/{RUN}/ledger_records.jsonl",
                                                   f"reports/phase3e/runs/{RUN}/builder_status.json",
                                                   f"reports/phase3e/runs/{RUN}/continuity_gate.json", "db/desk.sqlite")}
    tmp = Path(tempfile.mkdtemp(prefix="review3_replay_"))
    root = tmp / "desk"
    manifest = {}
    def cp(rel_src: str, rel_dst: str | None = None):
        s = FORMAL / rel_src; d = root / (rel_dst or rel_src); d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, d)
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    manifest[str(f.relative_to(root))] = sha(f)
        else:
            shutil.copy2(s, d); manifest[rel_dst or rel_src] = sha(d)
    cp(f"reports/phase3e/runs/{RUN}")
    cp("reports/phase3k/hold_registry.jsonl")
    cp("reports/brief_2026-11-10.md")
    idx = [json.loads(l) for l in (FORMAL / "data/raw_archive/index.jsonl").read_text().splitlines() if l.strip()]
    at = datetime.fromisoformat(BRIEF_T)
    used = {}
    for market, syms in SYMS.items():
        for s in syms:
            c = [r for r in idx if r.get("market") == market and r.get("symbol") == s and r.get("archived_utc")
                 and datetime.fromisoformat(r["archived_utc"]) <= at]
            r = max(c, key=lambda x: datetime.fromisoformat(x["archived_utc"]))
            src = r["path"] if not str(r["path"]).startswith("/") else str(Path(r["path"]).relative_to(FORMAL))
            cp(src, f"data/raw/{market}/{s}_1d.csv")
            meta = {"fetch_time_utc": datetime.fromisoformat(r["archived_utc"]).isoformat(), "note": "replay: archive time as legacy fetch time"}
            (root / "data/metadata").mkdir(parents=True, exist_ok=True)
            (root / "data/metadata" / f"{market}_{s}_1d.json").write_text(json.dumps(meta))
            used[f"{market}:{s}"] = {"archive": src, "archived_utc": meta["fetch_time_utc"]}
    st = BF.symbol_statuses(BF.dirs_for_root(root), SYMS, now_utc=at)
    rr = BF.run_record_from_artifacts(root / f"reports/phase3e/runs/{RUN}", root / "reports/phase3k/hold_registry.jsonl")
    text = (root / "reports/brief_2026-11-10.md").read_text()
    marked, res = BF.verify_and_mark(text, run_record=rr, statuses=st)
    formal_after = {k: sha(FORMAL / k) for k in formal_before}
    out = {"purpose": "review3 replay of the real 2026-11-10 brief through brief_facts.verify_brief_text (copies only)",
           "formal_sources_sha256_before": formal_before, "formal_sources_sha256_after": formal_after,
           "formal_sources_unchanged": formal_before == formal_after,
           "hold_chain_check_on_copy": BF.hold_state_checked(root / "reports/phase3k/hold_registry.jsonl"),
           "brief_generated_utc": BRIEF_T, "run_id": RUN, "input_copy_sha256": manifest, "archives_used": used,
           "statuses": {k: {kk: v.get(kk) for kk in ("verdict", "data_complete_through", "last_closed_close", "issues", "rejected", "fetch_basis")}
                        for k, v in st.items()},
           "run_record": rr, "result": res, "banner_preview": BF.banner_lines(res)}
    # phase 3: optional output path so that a re-run never overwrites the original review3 evidence file
    dst = Path(sys.argv[1]) if len(sys.argv) > 1 else BR / "reports/morning_20261110/evidence/review3/real_brief_replay.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print(json.dumps({"status": res["status"], "n_problems": len(res["problems"]), "n_not_verified": len(res["not_verified"]),
                      "n_warnings": len(res["warnings"]),
                      "price_statements_checked": res.get("price_statements_checked"), "formal_unchanged": out["formal_sources_unchanged"]}, ensure_ascii=False))
    shutil.rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
