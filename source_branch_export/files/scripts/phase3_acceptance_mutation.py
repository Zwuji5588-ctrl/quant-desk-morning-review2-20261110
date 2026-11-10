#!/usr/bin/env python3
"""Phase 3 acceptance — mutation tests for the phase-3 fixes (DEF-T1..T4, DEF-F1..F5, DEF-A1), same runner as review 3. Each mutant = one or more exact text
replacements in a throw-away copy of `git archive HEAD`; the morning1110 test files then run there (tests that need
.git are deselected: g01, h01, p1f13). KILLED = at least one test fails. A replacement that does not match exactly
once is reported as NOT APPLIED (never silently counted). Never touches the worktree or the formal desk."""
from __future__ import annotations

import concurrent.futures as cf
import subprocess, sys, tempfile, time
from pathlib import Path

BR = Path(__file__).resolve().parents[1]
PY = "/workspace/quant-desk/.venv/bin/python"
TESTS = ["tests/test_phase3_acceptance_defects.py", "tests/test_morning1110_review3.py", "tests/test_morning1110_review3_mutation_gaps.py",
         "tests/test_morning1110_review2.py", "tests/test_morning1110_review2_mutation_gaps.py", "tests/test_morning1110_data_gates.py"]
DESEL = "not g01 and not h01 and not p1f13 and not x01 and not x02 and not x03"  # x0*: strict-xfail open defects
SB, BF, MB, BC = "scripts/save_brief.py", "src/paper/brief_facts.py", "src/jobs/morning_brief.py", "src/paper/brief_consistency.py"

M = [
 ("P01", "整数价格识别关闭（DEF-T1）", BF, [('            nums += _int_prices(clean, [m.span(1) for m in _NUM_RE.finditer(clean)])\n', '')]),
 ("P02", "无符号行整数价格识别关闭（DEF-T1）", BF, [('                ns += [f"{v:g}" for v in _int_prices(cl, [m.span(1) for m in _NUM_RE.finditer(cl)])]\n', '')]),
 ("P03", "符号匹配恢复区分大小写（DEF-T2）", BF, [('                      re.I)  # DEF-T2', '                      0)  # DEF-T2')]),
 ("P04", "交易对后缀不识别（DEF-T2）", BF, [('_SYM_SUFFIX = r"(?:[-/]?(?:USDT|USDC|BUSD|USD))?"', '_SYM_SUFFIX = r""')]),
 ("P05", "不做全角归一化（DEF-T3）", BF, [('    body = unicodedata.normalize("NFKC", body or "")', '    body = body or ""')]),
 ("P06", "价格词恢复为只认收盘（DEF-T4）", BF, [('收盘|收于|收\\s*[:：=]?\\s*\\$?\\d|[Cc]lose|最新价|现价|报价|价格|股价|币价|(?<![A-Za-z_])[Pp]rice(?![A-Za-z_])', '收盘|收\\s*[:：=]?\\s*\\$?\\d|[Cc]lose')]),
 ("P07", "整数价格不排除统计量", BF, [('        if any(x <= a < y for x, y in taken) or _METRIC_BEFORE.search(clean[max(0, a - 12):a]):', '        if any(x <= a < y for x, y in taken):')]),
 ("P08", "整数价格不排除计数单位", BF, [('|个|笔|次|天|日|年|月|股|手|只|回合|', '|')]),
 ("P09", "成交数量非正数不报错（DEF-F3）", BF, [('            out["invalid_qty_fill_events"] += 1\n', '            pass\n')]),
 ("P10", "超额成交不报错（DEF-F2）", BF, [('            out["overfilled_orders"] += 1  # DEF-F2', '            pass  # DEF-F2')]),
 ("P11", "FILLED 但成交不足不报错（DEF-F1）", BF, [('            out["filled_status_short_orders"] += 1  # DEF-F1', '            pass  # DEF-F1')]),
 ("P12", "状态与成交事件不一致不报（DEF-F1）", BF, [('            out["status_vs_fills_unclear_orders"] += 1  # DEF-F1', '            pass  # DEF-F1')]),
 ("P13", "order_id 重复不报（DEF-F4）", BF, [('            out["duplicate_order_ids"] += 1  # DEF-F4', '            pass  # DEF-F4')]),
 ("P14", "缺 order_id 不报（DEF-F4）", BF, [('            out["orders_without_id"] += 1  # DEF-F4', '            pass  # DEF-F4')]),
 ("P15", "冲突只在可判定时成立的条件失效（缺 fill_event_id 也判冲突）", BF, [('    judge = has_event_source and not st["fills_without_event_id"]', '    judge = True')]),
 ("P16", "冲突从不判定（只记未验证）", BF, [('    judge = has_event_source and not st["fills_without_event_id"]', '    judge = False')]),
 ("P17", "晨报不显示成交数量（DEF-F5）", MB, [('f"成交数量 {fs[\'filled_qty\']:g}，部分成交订单', 'f"部分成交订单')]),
 ("P18", "save_brief 从 --root 加载核验代码（DEF-A1）", SB, [('    own_src = str(Path(__file__).resolve().parents[1] / "src")', '    own_src = str(root / "src")')]),
]


def run(m) -> str:
    mid, desc, f, reps = m
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix=f"mut3_{mid}_") as d:
        subprocess.run(f"git -C {BR} archive HEAD | tar -x -C {d}", shell=True, check=True)
        if mid != "BASE":
            p = Path(d) / f; s = p.read_text()
            for a, b in reps:
                n = s.count(a)
                if n != 1:
                    return f"{mid} {desc} [{f}] => 变异未应用（匹配 {n} 次）: {a[:60]!r}"
                s = s.replace(a, b)
            p.write_text(s)
        r = subprocess.run([PY, "-m", "pytest", *TESTS, "-q", "-p", "no:cacheprovider", "-k", DESEL, "--tb=no", "-rfE"],
                           cwd=d, capture_output=True, text=True)
        tail = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l]
        res = tail[-1] if tail else r.stdout[-300:]
        fails = [l.split("::")[-1].split(" ")[0] for l in r.stdout.splitlines() if l.startswith("FAILED") or l.startswith("ERROR")]
        verdict = "存活" if r.returncode == 0 else "杀死"
        return (f"{mid} {desc} [{f}] => {verdict} (rc={r.returncode}, {time.time() - t0:.1f}s): {res}"
                + (f"  [{', '.join(fails[:8])}{' …' if len(fails) > 8 else ''}]" if fails else ""))


if __name__ == "__main__":
    allm = [("BASE", "未变异基线", "", [])] + M
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        out = list(ex.map(run, allm))
    print("\n".join(out))
    killed = sum(" => 杀死" in o for o in out[1:]); surv = [o.split(" ")[0] for o in out[1:] if " => 存活" in o]
    na = [o.split(" ")[0] for o in out[1:] if "变异未应用" in o]
    print(f"SUMMARY mutants={len(M)} killed={killed} survived={len(surv)} {surv} not_applied={len(na)} {na} base_ok={' => 存活' in out[0]}")
