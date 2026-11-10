#!/usr/bin/env python3
"""morning-20261110 review 2 — mutation tests. Each mutant = one text replacement in a throw-away copy of
`git archive HEAD`; then the two morning1110 test files run there (g01/h01 deselected: they need .git).
A mutant is KILLED when at least one test fails. Never touches the worktree or the formal desk."""
from __future__ import annotations

import concurrent.futures as cf
import subprocess, sys, tempfile
from pathlib import Path

BR = Path(__file__).resolve().parents[1]
PY = "/workspace/quant-desk/.venv/bin/python"
TESTS = ["tests/test_morning1110_review2.py", "tests/test_morning1110_review2_mutation_gaps.py", "tests/test_morning1110_data_gates.py"]
DESEL = "not g01 and not h01"

M = [
 ("R01", "Scout 只拦 DATA_ERROR（原缺陷），WAITING 用 accepted_frame", "src/jobs/scout.py",
  'if r["verdict"] != "OK" or r["frame"] is None:', 'if r["verdict"] == "DATA_ERROR" or r["accepted_frame"] is None:'),
 ("R02", "Scout 使用 accepted_frame 而非 OK frame", "src/jobs/scout.py", 'df = r["frame"]\n', 'df = r["accepted_frame"]\n'),
 ("R03", "Scout 不传消费时刻（跳过 stale_vs_now）", "src/jobs/scout.py",
  'fetch_started_utc=ft, now_utc=now, basis=basis)', 'fetch_started_utc=ft, now_utc=None, basis=basis)'),
 ("R04", "Scout 质量发现丢失完整截止日", "src/jobs/scout.py",
  '"data_complete_through": r.get("data_complete_through"),', ''),
 ("R05", "夜审 WAITING 时保留原结论", "scripts/nightly_quant_audit.py",
  'return "待验证", f"历史参考', 'return raw_verdict, f"历史参考'),
 ("R06", "夜审市场状态恒为 OK", "scripts/nightly_quant_audit.py",
  'vd = vd if vd in _STATUS_RANK else "DATA_ERROR"', 'vd = "OK"'),
 ("R07", "夜审去掉过期横幅", "scripts/nightly_quant_audit.py",
  '    if not bad:\n        return []', '    if True:\n        return []'),
 ("R08", "夜审 DATA_ERROR 不记 error", "scripts/nightly_quant_audit.py",
  "status='error', message=? WHERE id=?\",", "status='running', message=? WHERE id=?\","),
 ("R09", "夜审未知状态不报错（DATA_ERROR 放行）", "scripts/nightly_quant_audit.py",
  'raise RuntimeError(f"effective_verdict called', 'return raw_verdict, ""\n    raise RuntimeError(f"effective_verdict called'),
 ("R10", "夜审 advance 不看数据状态且结论直通", "scripts/nightly_quant_audit.py",
  '    if data_status == "OK":\n        return raw_verdict, ""', '    if data_status in ("OK", "WAITING_DATA"):\n        return raw_verdict, ""'),
 ("R11", "晨报事实：非 OK 也可称收盘", "src/paper/brief_facts.py", 'if st["verdict"] != "OK":', 'if False:'),
 ("R12", "晨报散文扫描关闭", "src/paper/brief_facts.py", 'and _INTRADAY_MARK not in line:', 'and False:'),
 ("R13", "晨报 WAITING 行写成收盘", "src/paper/brief_facts.py",
  'f"历史参考值 {s[\'data_complete_through\']} = {_fmt(s[\'last_closed_close\'])}（非最新收盘）")',
  'f"收盘 {s[\'data_complete_through\']} = {_fmt(s[\'last_closed_close\'])}")'),
 ("R14", "晨报未收盘K线不标盘中", "src/paper/brief_facts.py", '（{_INTRADAY_MARK}数据/未收盘，抓取时间 "', '（收盘，"'),
 ("R15", "Nasdaq 日期取自元数据而非原始响应", "src/paper/brief_facts.py",
  'rec["nasdaq"][sym] = {"latest_data_date": latest,', 'rec["nasdaq"][sym] = {"latest_data_date": m.get("latest_data_date"),'),
 ("R16", "Nasdaq 原始响应 sha 不校验", "src/paper/brief_facts.py", '            if not sha_ok:\n', '            if False:\n'),
 ("R17", "HOLD 不一致不报", "src/paper/brief_facts.py",
  'elif "operator_hold_at_run" in oc and oc["operator_hold_at_run"] != reg_state:', 'elif False:'),
 ("R18", "检查自身崩溃判为 CONSISTENT", "src/paper/brief_facts.py",
  'res = {"status": "NOT_VERIFIED", "problems": [], "warnings": [],', 'res = {"status": "CONSISTENT", "problems": [], "warnings": [],'),
 ("R19", "缺事实块判为 CONSISTENT", "src/paper/brief_facts.py",
  'status = "INCONSISTENT" if problems else ("NOT_VERIFIED" if not_verified else "CONSISTENT")', 'status = "INCONSISTENT" if problems else "CONSISTENT"'),
 ("R20", "横幅不加到晨报", "src/paper/brief_facts.py", 'return ("\\n".join(b) + "\\n" + text) if b else text', 'return text'),
 ("R21", "outcome 不核对", "src/paper/brief_consistency.py", 'if facts.get("outcome") != run_outcome:', 'if False:'),
 ("R22", "morning_brief job_runs 恒为 ok", "src/jobs/morning_brief.py", '"ok" if _ok else "error",', '"ok",'),
 ("R23", "morning_brief outcome 取自运行目录（同义反复）", "src/jobs/morning_brief.py",
  'outcome=_uniform(man.get("results")),', 'outcome=(run_record.get("outcome") or {}).get("all_10_ledgers"),'),
 ("R24", "save_brief 跳过一致性检查", "scripts/save_brief.py",
  'body, consistency = _consistency(body)', 'consistency = {"status": "SKIPPED"}'),
 ("R25", "数据门禁段 WAITING 也称收盘价", "src/paper/morning_data_status.py",
  'px = (f"收盘价 {s.get(\'last_closed_close\')}" if s["verdict"] == "OK"', 'px = (f"收盘价 {s.get(\'last_closed_close\')}" if True'),
 ("R26", "数据门禁段使用真实时钟", "src/jobs/morning_brief.py",
  'return data_status_lines(cfg, now_utc=now_utc, job_runs=jr)', 'return data_status_lines(cfg, job_runs=jr)'),
]


def run(m) -> str:
    mid, desc, f, a, b = m
    with tempfile.TemporaryDirectory(prefix=f"mut_{mid}_") as d:
        subprocess.run(f"git -C {BR} archive HEAD | tar -x -C {d}", shell=True, check=True)
        if mid != "BASE":
            p = Path(d) / f; s = p.read_text(); n = s.count(a)
            if n != 1:
                return f"{mid} {desc} => 变异未应用（匹配 {n} 次）"
            p.write_text(s.replace(a, b))
        r = subprocess.run([PY, "-m", "pytest", *TESTS, "-q", "-p", "no:cacheprovider", "-k", DESEL, "--tb=no", "-rfE"],
                           cwd=d, capture_output=True, text=True)
        tail = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l]
        res = tail[-1] if tail else r.stdout[-300:]
        fails = [l.split("::")[-1].split(" ")[0] for l in r.stdout.splitlines() if l.startswith("FAILED") or l.startswith("ERROR")]
        verdict = "存活" if r.returncode == 0 else "杀死"
        return f"{mid} {desc} => {verdict}: {res}" + (f"  [{', '.join(fails[:6])}]" if fails else "")


if __name__ == "__main__":
    allm = [("BASE", "未变异基线", "", "", "")] + M
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        out = list(ex.map(run, allm))
    print("\n".join(out))
