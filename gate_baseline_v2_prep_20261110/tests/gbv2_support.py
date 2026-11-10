"""Gate Baseline v2 集成准备：测试侧辅助代码（不是生产代码，不被 pytest 收集）。

* 在 pytest tmp_path 中构造“沙箱”：7 个门禁/ER 代码文件（来自指定提交或被测分支工作树）、合成 .pth、
  合成 gate_baseline 登记 / gate_registry / entry_restriction_registry。
* gate_registry / ER 登记记录的字段**照抄** scripts/phase3j_register_gate.py、scripts/phase3k_register_er.py（只读源码），
  但值全部是合成的；不读取任何正式登记、HOLD、DB 或 .pth。
* 记录构造逻辑独立于参考原型（原型只做核验），避免“自己生成自己核验”。
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "reference" / "gate_baseline_v2"))
from paper import failstop as FS  # noqa: E402

V1 = "9a4cb1db8b84df4bbb8f5a5bdd171b50e64e44c7"
V2 = "aa5a98c331fa413487ef0ff0f4fef736ded00564"
PRE_FIX = "e04428e2d32291d75948f265b075e90bd8793770"
GATE_BASELINE_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py", "src/paper/sched_data.py",
                       "src/paper/run_gate.py", "src/paper/shadow_runner.py")
GATE_HASH_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py")
ER_FILES = ("scripts/qd_ledger_guard.py", "scripts/ledger_perms.py", "scripts/run_builder_gated.py", "scripts/continuity_gate.py")
ALL_FILES = tuple(sorted(set(GATE_BASELINE_FILES) | set(ER_FILES)))
STATUS = "CANDIDATE"
SYNTHETIC_PTH_BYTES = b"# SYNTHETIC .pth for gate-baseline-v2 prototype tests (not the real venv hook)\nimport qd_ledger_guard_synthetic\n"
B_MANIFEST = ROOT / "tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show(commit: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout


def gate_code_hash_of(shas: dict) -> str:
    h = hashlib.sha256()
    for f in GATE_HASH_FILES:
        h.update(f.encode()); h.update(bytes.fromhex(shas[f]))
    return h.hexdigest()


def er_hash_of(shas: dict, pth_sha: str) -> str:
    h = hashlib.sha256()
    for f in ER_FILES:
        h.update(f.encode()); h.update(bytes.fromhex(shas[f]))
    h.update(b"pth"); h.update(bytes.fromhex(pth_sha))
    return h.hexdigest()


def commit_shas(commit: str) -> dict:
    return {f: sha(git_show(commit, f)) for f in ALL_FILES}


def build_record(version, commit, previous=None, *, reason=None, approved_changes=None, rollback_to_version=None,
                 approval_ref="SYNTHETIC approval ref (test only)", status=STATUS) -> dict:
    s = commit_shas(commit)
    if previous is None:
        prev = None; changed = []
    else:
        prev = {"version": previous["version"], "commit": previous["commit"], "record_hash": previous["hash"]}
        pf = {**previous["files"], **previous["er_files"]}
        changed = sorted(f for f in ALL_FILES if pf[f] != s[f])
    return {"type": "gate_baseline", "schema": "gate_baseline/v1-reference", "version": version, "status": status, "commit": commit,
            "previous": prev, "reason": reason or ("initial_frozen_baseline" if previous is None else "upgrade"),
            "rollback_to_version": rollback_to_version,
            "approved_changes": sorted(approved_changes) if approved_changes is not None else changed,
            "approval_ref": approval_ref,
            "files": {f: s[f] for f in GATE_BASELINE_FILES}, "er_files": {f: s[f] for f in ER_FILES},
            "gate_code_hash": gate_code_hash_of(s)}


class Sandbox:
    def __init__(self, tmp: Path, code_commit: str | None = V2, tree: Path | None = None):
        self.tmp = Path(tmp); self.root = self.tmp / "sandbox_root"
        assert REAL not in self.root.resolve().parents and str(self.root.resolve()).startswith("/tmp/")
        for f in ALL_FILES:
            p = self.root / f; p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((tree / f).read_bytes() if tree is not None else git_show(code_commit, f))
        self.baseline = self.root / "reports/gate_baseline/gate_baseline_registry.jsonl"
        self.gate_reg = self.root / "reports/phase3j/gate_registry.jsonl"
        self.er_reg = self.root / "reports/phase3k/entry_restriction_registry.jsonl"
        self.pth = self.tmp / "synthetic_qd_ledger_guard.pth"; self.pth.write_bytes(SYNTHETIC_PTH_BYTES)
        self.recs: list[dict] = []

    # ---------------------------------------------------------------- code
    def cur_shas(self) -> dict:
        return {f: sha((self.root / f).read_bytes()) for f in ALL_FILES}

    def put_commit_code(self, commit: str):
        for f in ALL_FILES:
            (self.root / f).write_bytes(git_show(commit, f))

    def write(self, rel: str, data: bytes):
        (self.root / rel).write_bytes(data)

    # ---------------------------------------------------------------- baseline registry
    def append_baseline(self, rec: dict) -> dict:
        r = FS.chain_append(self.baseline, copy.deepcopy(rec)); self.recs.append(r); return r

    def standard_baselines(self):
        r1 = self.append_baseline(build_record(1, V1))
        r2 = self.append_baseline(build_record(2, V2, r1, approval_ref="U-05 (DEF-H3 fix); B adoption pending (SYNTHETIC record)"))
        return r1, r2

    # ---------------------------------------------------------------- gate / ER registries (formal field layout, synthetic values)
    def register_gate(self, gate_code_hash: str | None = None, file_sha256: dict | None = None, **extra):
        s = self.cur_shas()
        rec = {"type": "gate_lock", "gate_version": "CG_v1", "gate_code_hash": gate_code_hash or gate_code_hash_of(s),
               "file_sha256": file_sha256 or {f: s[f] for f in GATE_HASH_FILES},
               "hash_method": "sha256 over (path + sha256(file)) for GATE_FILES in order", "registered_utc": "2026-11-10T00:00:00+00:00",
               "entry_point": "scripts/run_builder_gated.py", "fixes": ["SYNTHETIC"], "tolerance_rel": 0.001, "calendar": "SYNTHETIC calendar"}
        rec.update(extra)
        return FS.chain_append(self.gate_reg, rec)

    def register_er(self, er_code_hash: str | None = None, file_sha256: dict | None = None, gate_code_hash: str | None = None, **extra):
        s = self.cur_shas(); ps = sha(self.pth.read_bytes())
        rec = {"type": "entry_restriction_lock", "er_version": "ER_v1", "er_code_hash": er_code_hash or er_hash_of(s, ps),
               "file_sha256": file_sha256 or ({f: s[f] for f in ER_FILES} | {str(self.pth): ps}),
               "gate_version": "CG_v1", "gate_code_hash": gate_code_hash or gate_code_hash_of(s),
               "protected_paths": ["SYNTHETIC/ledgers"], "layers": ["SYNTHETIC layer list"],
               "hash_method": "sha256 over (path + sha256(file)) for ER_FILES in order, then b'pth' + sha256(.pth)"}
        rec.update(extra)
        return FS.chain_append(self.er_reg, rec)

    def register_both(self):
        self.register_gate(); self.register_er()

    def standard(self):
        """v1 + v2 基线记录、代码 = v2、gate/ER 按当前代码登记。"""
        self.standard_baselines(); self.register_both(); return self

    # ---------------------------------------------------------------- raw line helpers
    @staticmethod
    def lines(p: Path) -> list[str]:
        return p.read_text().split("\n")[:-1]

    @staticmethod
    def rewrite_chain(p: Path, records: list[dict]):
        """把记录（去掉 seq/ts/prev/hash 以外照原样）从创世重新串链写回——模拟“修改旧记录并重算整条链”。"""
        p.unlink()
        for r in records:
            FS.chain_append(p, {k: v for k, v in r.items() if k not in ("seq", "prev_hash", "hash")})

    def verify(self, **over):
        import gbv2_reference as R
        kw = dict(root=self.root, baseline_registry=self.baseline, gate_registry=self.gate_reg, er_registry=self.er_reg,
                  pth=self.pth, git_show=git_show)
        kw.update(over)
        return R.verify_gate_baseline(**kw)
