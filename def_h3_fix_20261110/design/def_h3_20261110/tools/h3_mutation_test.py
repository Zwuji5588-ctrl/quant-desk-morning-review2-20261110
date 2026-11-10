#!/usr/bin/env python3
"""DEF-H3 变异测试（项目没有现成变异框架，这里是确定性的文本变异器）。
对 scripts/run_builder_gated.py 逐个施加变异，在 `git archive REV` 临时副本里运行 H3 测试文件；
pytest 退出码 != 0 记为 KILLED，== 0 记为 SURVIVED。先跑一次未变异的对照（必须通过）。不接触正式工作区。
用法：h3_mutation_test.py REV"""
import shutil, subprocess, sys, tempfile, time
from pathlib import Path

REPO = "/workspace/quant-desk"; PY = "/workspace/quant-desk/.venv/bin/python"
TEST = "tests/test_def_h3_hold_chain_fail_closed.py"; TARGET = "scripts/run_builder_gated.py"
M = [
    ("M01 hold_state returns RELEASED", '    return "HOLD"\n\n\n\ndef classify', '    return "RELEASED"\n\n\n\ndef classify'),
    ("M02 honour a valid RELEASED chain", '    return "HOLD"\n\n\n\ndef classify', '    return "RELEASED" if LAST_HOLD_CHAIN[0] == "VALID_RELEASED_UNCONFIRMED" else "HOLD"\n\n\n\ndef classify'),
    ("M03 honour any non-HOLD verdict", '    return "HOLD"\n\n\n\ndef classify', '    return "HOLD" if LAST_HOLD_CHAIN[0] == "VALID_HOLD" else "RELEASED"\n\n\n\ndef classify'),
    ("M04 drop trailing-newline check", 'if not text.endswith("\\n"):', 'if False:'),
    ("M05 drop line-split consistency check", 'if len(text.splitlines()) != len(lines):', 'if False:'),
    ("M06 drop blank/padded line check", 'if not line.strip() or line != line.strip():', 'if False:'),
    ("M07 allow unknown extra fields", 'set(r) - _HOLD_ALLOWED or ', ''),
    ("M08 allow missing fields", 'any(k not in r for k in _HOLD_REQUIRED)', 'False'),
    ("M09 drop type check", 'r["type"] != "hold" or ', ''),
    ("M10 accept unknown states", 'r["state"] not in _HOLD_KNOWN_STATES', 'False'),
    ("M11 drop seq check", 'if type(r["seq"]) is not int or r["seq"] != i:', 'if False:'),
    ("M12 drop prev_hash check", 'if r["prev_hash"] != prev:', 'if False:'),
    ("M13 drop record-hash check", 'if r["hash"] != FS._sha({k: v for k, v in r.items() if k != "hash"}):', 'if False:'),
    ("M14 wrong genesis prev", '        prev = "0" * 64\n', '        prev = "1" * 64\n'),
    ("M15 drop failstop ok check", 'fv.get("ok") is True and ', ''),
    ("M16 drop failstop record-count check", 'fv.get("records") == len(lines) and ', ''),
    ("M17 drop failstop tip check", 'fv.get("tip_hash") == prev', 'True'),
    ("M18 drop failstop call entirely", 'fv = FS.chain_verify(Path(path))', 'fv = {"ok": True, "records": len(lines), "tip_hash": prev}'),
    ("M19 swap HOLD/RELEASED verdicts", '("VALID_HOLD" if last == "HOLD" else "VALID_RELEASED_UNCONFIRMED")', '("VALID_RELEASED_UNCONFIRMED" if last == "HOLD" else "VALID_HOLD")'),
    ("M20 exception => VALID", 'return "INVALID:error", f"{type(e).__name__}: {str(e)[:200]}"', 'return "VALID_HOLD", ""'),
    ("M21 empty file check removed", 'if not raw:', 'if False:'),
    ("M22 entry ignores HOLD (gated)", '        if hs != "RELEASED":\n', '        if False:\n'),
    ("M23 entry compares to wrong literal", '        if hs != "RELEASED":\n', '        if hs == "HOLD!":\n'),
    ("M24 LG.issue verify drops hold_state", ' and hold_state() == "RELEASED")', ')'),
]


def run(d):
    r = subprocess.run([PY, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", TEST], cwd=d, capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "HOME": "/tmp"}, timeout=300)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    return r.returncode, tail


def main(rev):
    base = Path(tempfile.mkdtemp(prefix="h3_mut_"))
    src = base / "src_copy"; src.mkdir()
    subprocess.run(f"git -C {REPO} archive {rev} | tar -x -C {src}", shell=True, check=True)
    orig = (src / TARGET).read_text()
    print(f"# DEF-H3 mutation test  rev={rev}  start_utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}  tmp={base}")
    rc, tail = run(src)
    print(f"CONTROL (unmutated) exit={rc} :: {tail}")
    if rc != 0:
        print("CONTROL FAILED -> abort"); return 2
    killed = survived = 0
    for name, a, b in M:
        n = orig.count(a)
        if n != 1:
            print(f"{name}: NOT_APPLICABLE (pattern count {n})"); continue
        d = base / name.split()[0]; shutil.copytree(src, d)
        (d / TARGET).write_text(orig.replace(a, b))
        rc, tail = run(d)
        st = "KILLED" if rc != 0 else "SURVIVED"
        killed += st == "KILLED"; survived += st == "SURVIVED"
        print(f"{name}: {st} (pytest exit={rc}) :: {tail}")
        shutil.rmtree(d)
    shutil.rmtree(base)
    print(f"SUMMARY mutants={killed + survived} killed={killed} survived={survived}  end_utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
    return 0 if survived == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
