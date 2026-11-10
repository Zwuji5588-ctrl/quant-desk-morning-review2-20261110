"""DEF-H3 测试契约整理：A/B 候选契约测试和 phase3j/3k 负向重契约测试共用的纯测试辅助代码（不是生产代码，不会被 pytest 收集）。

* 只在 tmp 目录里构造“隔离副本”：把被测分支中的门禁/ER 代码文件复制到 tmp，生成合成 gate_lock / ER 登记链和合成 .pth。
* 不读取正式 /workspace/quant-desk 下的任何登记、HOLD、数据库或 .pth 文件。
* 哈希公式独立实现（与 run_builder_gated.gate_code_hash / er_hash 相同的公式），并由测试交叉核对，避免执行副本中的被测代码。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src"))
from paper import failstop as FS  # noqa: E402

# H01/G01 原测试冻结的 5 个“已登记门禁文件”（原样照抄自两项原测试）
REGISTERED_GATE_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py", "src/paper/sched_data.py",
                         "src/paper/run_gate.py", "src/paper/shadow_runner.py")
# run_builder_gated.py 中的哈希对象（原样照抄；测试会核对与模块常量一致）
GATE_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py")
ER_FILES = ("scripts/qd_ledger_guard.py", "scripts/ledger_perms.py", "scripts/run_builder_gated.py", "scripts/continuity_gate.py")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
FIX = ROOT / "tests/fixtures_h3_contract"
SYNTHETIC_PTH_BYTES = b"# SYNTHETIC .pth for DEF-H3 contract tests (not the real venv hook)\nimport qd_ledger_guard_synthetic\n"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show(commit: str, path: str) -> bytes:
    """从对象库读取 commit:path（与 H01/G01 原测试同样的方式：cwd=ROOT 的 git show）。"""
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout


def gate_code_hash(root: Path) -> str:
    h = hashlib.sha256()
    for f in GATE_FILES:
        h.update(f.encode()); h.update(hashlib.sha256((root / f).read_bytes()).digest())
    return h.hexdigest()


def er_hash(root: Path, pth: Path) -> str:
    h = hashlib.sha256()
    for f in ER_FILES:
        h.update(f.encode()); h.update(hashlib.sha256((root / f).read_bytes()).digest())
    h.update(b"pth"); h.update(hashlib.sha256(Path(pth).read_bytes()).digest())
    return h.hexdigest()


def load_manifest(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class Iso:
    """一个隔离副本：tmp/root 下只有门禁/ER 代码文件 + 合成登记 + 合成 .pth。"""

    def __init__(self, tmp: Path, source: str = "tree", commit: str | None = None):
        self.root = tmp / "iso_root"
        assert REAL not in self.root.resolve().parents and self.root.resolve() != REAL
        for f in sorted(set(REGISTERED_GATE_FILES) | set(ER_FILES)):
            p = self.root / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(git_show(commit, f) if source == "commit" else (ROOT / f).read_bytes())
        self.gate_reg = self.root / "reports/phase3j/gate_registry.jsonl"
        self.er_reg = self.root / "reports/phase3k/entry_restriction_registry.jsonl"
        self.pth = tmp / "synthetic_qd_ledger_guard.pth"
        self.pth.write_bytes(SYNTHETIC_PTH_BYTES)

    # ---------------- 合成登记（格式照抄 phase3j_register_gate.py / phase3k_register_er.py 的字段） -------------
    def register_gate(self, gate_hash: str | None = None, note: str = "SYNTHETIC test registration"):
        h = gate_hash or gate_code_hash(self.root)
        files = {f: sha256_bytes((self.root / f).read_bytes()) for f in GATE_FILES}
        return FS.chain_append(self.gate_reg, {"type": "gate_lock", "gate_version": "CG_v1", "gate_code_hash": h, "file_sha256": files,
                                               "hash_method": "sha256 over (path + sha256(file)) for GATE_FILES in order",
                                               "registered_utc": "2026-11-10T00:00:00+00:00", "entry_point": "scripts/run_builder_gated.py",
                                               "note": note})

    def register_er(self, er_code_hash: str | None = None, note: str = "SYNTHETIC test registration"):
        h = er_code_hash or er_hash(self.root, self.pth)
        files = {f: sha256_bytes((self.root / f).read_bytes()) for f in ER_FILES}
        return FS.chain_append(self.er_reg, {"type": "entry_restriction_lock", "er_version": "ER_v1", "er_code_hash": h, "file_sha256": files,
                                             "gate_version": "CG_v1", "gate_code_hash": gate_code_hash(self.root), "note": note})

    def register_both(self):
        self.register_gate(); self.register_er()

    def write(self, rel: str, data: bytes):
        (self.root / rel).write_bytes(data)


def latest_lock(reg: Path, typ: str) -> dict:
    """严格读取登记：文件必须存在、整链 failstop.chain_verify 通过、每行都是 JSON；取最后一条 typ 记录。任何问题抛异常（调用方失败关闭）。"""
    if not reg.is_file():
        raise FileNotFoundError(f"registry missing: {reg.name}")
    raw = reg.read_text(encoding="utf-8")
    if not raw.endswith("\n"):
        raise ValueError(f"registry tail incomplete: {reg.name}")
    recs = [json.loads(x) for x in raw[:-1].split("\n")]
    v = FS.chain_verify(reg)
    if not (v.get("ok") is True and v.get("records") == len(recs)):
        raise ValueError(f"registry chain invalid: {reg.name} {v}")
    locks = [r for r in recs if r.get("type") == typ]
    if not locks:
        raise LookupError(f"no {typ} in {reg.name}")
    return locks[-1]


def registry_matches(iso_root: Path, gate_reg: Path, er_reg: Path, pth: Path) -> list[str]:
    """gate_code_hash 与 ER hash 必须与（隔离副本中的）登记最新记录一致，登记里的逐文件 sha 也必须与实际文件一致。返回失败原因列表。"""
    errs = []
    g = latest_lock(gate_reg, "gate_lock")
    if g.get("gate_code_hash") != gate_code_hash(iso_root):
        errs.append("gate_code_hash != registered")
    for f, s in (g.get("file_sha256") or {}).items():
        if f not in GATE_FILES or s != sha256_bytes((iso_root / f).read_bytes()):
            errs.append(f"gate_lock.file_sha256 mismatch: {f}")
    if set((g.get("file_sha256") or {})) != set(GATE_FILES):
        errs.append("gate_lock.file_sha256 does not list exactly GATE_FILES")
    e = latest_lock(er_reg, "entry_restriction_lock")
    if e.get("er_code_hash") != er_hash(iso_root, pth):
        errs.append("ER hash != registered")
    return errs


def explicit_path(p) -> bool:
    """白名单路径必须是显式文件路径：无通配符、不是目录、无 .. 、无绝对路径。"""
    return (isinstance(p, str) and p and not any(c in p for c in "*?[]") and not p.endswith("/") and ".." not in p.split("/")
            and not p.startswith("/") and p in REGISTERED_GATE_FILES)
