"""Gate Baseline v2 —— 参考集成原型（REFERENCE ONLY）。

不是生产实现，不是正式登记集成；生产代码不导入本模块。只允许在系统临时目录中、对合成登记运行。
方案 B 仍为 CANDIDATE：本原型只接受 status == "CANDIDATE"。

核验对象（全部为调用方传入的临时路径）：
* gate_baseline 登记（版本化基线，hash 链，每条一个版本）；
* gate_registry（gate_lock 记录，字段布局同 scripts/phase3j_register_gate.py）；
* entry_restriction_registry（entry_restriction_lock 记录，字段布局同 scripts/phase3k_register_er.py）；
* 沙箱根目录中的 5 个 gate 文件与 4 个 ER 文件，以及合成 .pth。

返回错误列表；空列表 = 通过。错误以错误码开头（E_PATH / E_CHAIN / E_SCHEMA / E_STATUS / E_VERSION / E_COMMIT / E_PINNED /
E_PREVIOUS / E_WHITELIST / E_FILE_SHA / E_GATE_HASH / E_TRANSITION / E_ROLLBACK / E_TREE / E_GATE_REG / E_ER_REG / E_FAIL_CLOSED）。
结构性问题（路径、链、字段、版本序列）立即中止并失败关闭；任何未预期异常 → E_FAIL_CLOSED。
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path
from typing import Callable

# ------------------------------------------------------------------ 固定参数（与候选清单 B 一致；修改它们需要新的设计评审）
PINNED_VERSIONS = {1: "9a4cb1db8b84df4bbb8f5a5bdd171b50e64e44c7",     # v1 = H01/G01 冻结基线
                   2: "aa5a98c331fa413487ef0ff0f4fef736ded00564"}     # v2 = DEF-H3 修复（U-05）
GATE_BASELINE_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py", "src/paper/sched_data.py",
                       "src/paper/run_gate.py", "src/paper/shadow_runner.py")
GATE_HASH_FILES = ("scripts/continuity_gate.py", "scripts/run_builder_gated.py")          # run_builder_gated.GATE_FILES
ER_FILES = ("scripts/qd_ledger_guard.py", "scripts/ledger_perms.py", "scripts/run_builder_gated.py", "scripts/continuity_gate.py")
ALL_FILES = tuple(sorted(set(GATE_BASELINE_FILES) | set(ER_FILES)))
ALLOWED_TRANSITIONS = {2: ("scripts/run_builder_gated.py",)}                                # v1→v2 只允许这一个文件变化
STATUS_ALLOWED = "CANDIDATE"
SCHEMA_ID = "gate_baseline/v1-reference"
REASONS = ("initial_frozen_baseline", "upgrade", "rollback")
CHAIN_KEYS = {"seq", "ts_utc", "prev_hash", "hash"}
BASELINE_KEYS = {"type", "schema", "version", "status", "commit", "previous", "reason", "rollback_to_version", "approved_changes",
                 "approval_ref", "files", "er_files", "gate_code_hash"} | CHAIN_KEYS
PREVIOUS_KEYS = {"version", "commit", "record_hash"}
GATE_LOCK_KEYS = {"type", "gate_version", "gate_code_hash", "file_sha256", "hash_method", "registered_utc", "entry_point", "fixes",
                  "tolerance_rel", "calendar"} | CHAIN_KEYS
ER_LOCK_KEYS = {"type", "er_version", "er_code_hash", "file_sha256", "gate_version", "gate_code_hash", "protected_paths", "layers",
                "hash_method"} | CHAIN_KEYS
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
GENESIS = "0" * 64
FORMAL_ROOT = Path("/workspace/quant-desk")


class FailClosed(Exception):
    pass


# ------------------------------------------------------------------ 基础
def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _record_hash(rec: dict) -> str:
    """与 paper.failstop._sha 相同的公式（独立实现）。"""
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def gate_code_hash_from(shas: dict) -> str:
    h = hashlib.sha256()
    for f in GATE_HASH_FILES:
        h.update(f.encode()); h.update(bytes.fromhex(shas[f]))
    return h.hexdigest()


def er_hash_from(shas: dict, pth_sha: str) -> str:
    h = hashlib.sha256()
    for f in ER_FILES:
        h.update(f.encode()); h.update(bytes.fromhex(shas[f]))
    h.update(b"pth"); h.update(bytes.fromhex(pth_sha))
    return h.hexdigest()


def _is_int(v) -> bool:
    return type(v) is int


def explicit_path(p, allowed=ALL_FILES) -> bool:
    return (isinstance(p, str) and bool(p) and not any(c in p for c in "*?[]") and not p.endswith("/")
            and ".." not in p.split("/") and "." not in p.split("/") and not p.startswith("/") and "//" not in p and p in allowed)


def _check_temp_path(p, label: str) -> None:
    r = Path(p).resolve()
    tmp = Path(tempfile.gettempdir()).resolve()
    if r == FORMAL_ROOT or FORMAL_ROOT in r.parents:
        raise FailClosed(f"E_PATH: {label} is inside the formal workspace ({r}); reference prototype refuses")
    if tmp not in r.parents:
        raise FailClosed(f"E_PATH: {label} is not under the system temp dir ({r}); reference prototype runs on temp copies only")


def read_chain(p: Path, label: str) -> list[dict]:
    """严格读链：存在、非空、换行结尾、无空行、每行 JSON 对象、seq 连续从 0、prev_hash 链接、hash 重算一致。"""
    p = Path(p)
    if not p.is_file():
        raise FailClosed(f"E_CHAIN: {label} missing")
    raw = p.read_bytes().decode("utf-8")
    if raw == "":
        raise FailClosed(f"E_CHAIN: {label} empty")
    if not raw.endswith("\n"):
        raise FailClosed(f"E_CHAIN: {label} tail incomplete (no trailing newline)")
    out, prev = [], GENESIS
    for i, line in enumerate(raw[:-1].split("\n")):
        if line.strip() == "" or line != line.strip():
            raise FailClosed(f"E_CHAIN: {label} line {i} blank or padded")
        try:
            r = json.loads(line)
        except ValueError as e:
            raise FailClosed(f"E_CHAIN: {label} line {i} not JSON ({e})") from None
        if not isinstance(r, dict):
            raise FailClosed(f"E_CHAIN: {label} line {i} not a JSON object")
        if not CHAIN_KEYS <= set(r):
            raise FailClosed(f"E_CHAIN: {label} line {i} lacks chain fields")
        if not (_is_int(r["seq"]) and r["seq"] == i):
            raise FailClosed(f"E_CHAIN: {label} line {i} seq {r['seq']!r} != {i}")
        if r["prev_hash"] != prev:
            raise FailClosed(f"E_CHAIN: {label} line {i} prev_hash does not link")
        if r["hash"] != _record_hash(r):
            raise FailClosed(f"E_CHAIN: {label} line {i} hash mismatch (record modified)")
        prev = r["hash"]; out.append(r)
    return out


# ------------------------------------------------------------------ 基线登记
def _check_baseline_structure(recs: list[dict]) -> None:
    for i, r in enumerate(recs):
        if r.get("type") != "gate_baseline":
            raise FailClosed(f"E_SCHEMA: baseline line {i} unknown record type {r.get('type')!r} (policy: reject)")
        if set(r) != BASELINE_KEYS:
            raise FailClosed(f"E_SCHEMA: baseline line {i} fields differ: unknown={sorted(set(r) - BASELINE_KEYS)} "
                             f"missing={sorted(BASELINE_KEYS - set(r))} (policy: reject)")
        if r["schema"] != SCHEMA_ID:
            raise FailClosed(f"E_SCHEMA: baseline line {i} unknown schema {r['schema']!r}")
    vs = [r["version"] for r in recs]
    if not all(_is_int(v) for v in vs):
        raise FailClosed(f"E_VERSION: versions must be plain integers: {vs!r}")
    if vs != list(range(1, len(vs) + 1)):
        raise FailClosed(f"E_VERSION: versions must be 1,2,3,... strictly increasing by 1 (no duplicate/skip): {vs}")


def _check_record(k: int, r: dict, recs: list[dict], git_show: Callable[[str, str], bytes], errs: list[str]) -> bool:
    """单条基线记录；返回该记录的文件清单是否可用于后续比较。"""
    v = r["version"]
    if r["status"] != STATUS_ALLOWED:
        errs.append(f"E_STATUS: v{v} status {r['status']!r} != {STATUS_ALLOWED!r} (B is a candidate; ADOPTED is not accepted)")
    if not (isinstance(r["approval_ref"], str) and r["approval_ref"].strip()):
        errs.append(f"E_SCHEMA: v{v} approval_ref missing/empty")
    c = r["commit"]
    commit_ok = isinstance(c, str) and bool(FULL_SHA.match(c))
    if not commit_ok:
        errs.append(f"E_COMMIT: v{v} commit must be a full 40-hex lowercase SHA, got {c!r}")
    if v in PINNED_VERSIONS and c != PINNED_VERSIONS[v]:
        errs.append(f"E_PINNED: version {v} commit {c!r} != pinned {PINNED_VERSIONS[v]}")
    # previous
    prev = r["previous"]
    if k == 0:
        if prev is not None:
            errs.append("E_PREVIOUS: v1 must have previous = null")
    else:
        p = recs[k - 1]
        if not (isinstance(prev, dict) and set(prev) == PREVIOUS_KEYS):
            errs.append(f"E_PREVIOUS: v{v} previous must be an object with exactly {sorted(PREVIOUS_KEYS)}")
        else:
            if prev["version"] != p["version"] or not _is_int(prev["version"]):
                errs.append(f"E_PREVIOUS: v{v} previous.version {prev['version']!r} != {p['version']}")
            if prev["commit"] != p["commit"]:
                errs.append(f"E_PREVIOUS: v{v} previous.commit {prev['commit']!r} != v{p['version']} commit {p['commit']!r}")
            if prev["record_hash"] != p["hash"]:
                errs.append(f"E_PREVIOUS: v{v} previous.record_hash does not match v{p['version']} record")
    # reason
    if r["reason"] not in REASONS:
        errs.append(f"E_SCHEMA: v{v} unknown reason {r['reason']!r}")
    if k == 0 and r["reason"] != "initial_frozen_baseline":
        errs.append("E_SCHEMA: v1 reason must be initial_frozen_baseline")
    if k > 0 and r["reason"] == "initial_frozen_baseline":
        errs.append(f"E_SCHEMA: v{v} cannot be initial_frozen_baseline")
    # whitelist
    F, E = r["files"], r["er_files"]
    wl_ok = True
    for name, d, allowed in (("files", F, GATE_BASELINE_FILES), ("er_files", E, ER_FILES)):
        if not isinstance(d, dict):
            errs.append(f"E_WHITELIST: v{v} {name} must be an object"); wl_ok = False; continue
        bad = [p for p in d if not explicit_path(p, allowed)]
        if bad:
            errs.append(f"E_WHITELIST: v{v} {name} has non-explicit / non-whitelisted paths {bad}"); wl_ok = False
        if set(d) != set(allowed):
            errs.append(f"E_WHITELIST: v{v} {name} must list exactly {list(allowed)}; got {sorted(d)}"); wl_ok = False
        badsha = [p for p, s in d.items() if not (isinstance(s, str) and HEX64.match(s))]
        if badsha:
            errs.append(f"E_FILE_SHA: v{v} {name} malformed sha256 for {badsha}"); wl_ok = False
    if wl_ok:
        for p in set(F) & set(E):
            if F[p] != E[p]:
                errs.append(f"E_WHITELIST: v{v} files/er_files disagree for {p}"); wl_ok = False
    if not wl_ok:
        return False
    shas = {**F, **E}
    # commit content == record
    if commit_ok:
        for p in ALL_FILES:
            try:
                got = _sha_bytes(git_show(c, p))
            except Exception as e:  # noqa: BLE001
                errs.append(f"E_COMMIT: v{v} cannot read {c}:{p} ({type(e).__name__})"); break
            if got != shas[p]:
                errs.append(f"E_FILE_SHA: v{v} {p} record sha256 != content at commit {c}")
    if r["gate_code_hash"] != gate_code_hash_from(shas):
        errs.append(f"E_GATE_HASH: baseline v{v} gate_code_hash != hash recomputed from its file sha256")
    # approved_changes / transitions / rollback
    ac = r["approved_changes"]
    if not (isinstance(ac, list) and all(isinstance(x, str) for x in ac)):
        errs.append(f"E_TRANSITION: v{v} approved_changes must be a list of paths"); return True
    if any(not explicit_path(x) for x in ac):
        errs.append(f"E_WHITELIST: v{v} approved_changes has non-explicit paths {ac}")
    if len(set(ac)) != len(ac):
        errs.append(f"E_TRANSITION: v{v} approved_changes has duplicates")
    if k == 0:
        if ac:
            errs.append("E_TRANSITION: v1 approved_changes must be empty")
        if r["rollback_to_version"] is not None:
            errs.append("E_ROLLBACK: v1 rollback_to_version must be null")
        return True
    p = recs[k - 1]
    pshas = {**p["files"], **p["er_files"]} if isinstance(p["files"], dict) and isinstance(p["er_files"], dict) else {}
    changed = sorted(f for f in ALL_FILES if pshas.get(f) != shas[f])
    if not changed:
        errs.append(f"E_TRANSITION: v{v} has no file change vs v{p['version']} (a new version must change something)")
    if sorted(set(ac)) != changed:
        errs.append(f"E_TRANSITION: v{v} approved_changes {sorted(ac)} != actual changes {changed}")
    if v in ALLOWED_TRANSITIONS and changed != sorted(ALLOWED_TRANSITIONS[v]):
        errs.append(f"E_TRANSITION: v{p['version']}->v{v} changes not allowed: {changed} (only {list(ALLOWED_TRANSITIONS[v])})")
    rb = r["rollback_to_version"]
    if r["reason"] == "rollback":
        if not (_is_int(rb) and 1 <= rb <= k - 1):          # 目标必须早于上一版本（rb <= v-2）
            errs.append(f"E_ROLLBACK: v{v} rollback_to_version {rb!r} must be an earlier version <= v{v - 2}")
        else:
            t = recs[rb - 1]
            if {**t["files"], **t["er_files"]} != shas:
                errs.append(f"E_ROLLBACK: v{v} files != files of target v{rb}")
    else:
        if rb is not None:
            errs.append(f"E_ROLLBACK: v{v} rollback_to_version set but reason is {r['reason']!r}")
        for j in range(k - 1):
            q = recs[j]
            if isinstance(q["files"], dict) and isinstance(q["er_files"], dict) and {**q["files"], **q["er_files"]} == shas:
                errs.append(f"E_ROLLBACK: v{v} content equals v{q['version']}; returning to an earlier version must be declared as rollback")
    return True


# ------------------------------------------------------------------ gate / ER 登记
def _check_lock_registry(recs: list[dict], typ: str, keys: set, label: str) -> dict:
    if not recs:
        raise FailClosed(f"E_CHAIN: {label} has no records")
    for i, r in enumerate(recs):
        if r.get("type") != typ:
            raise FailClosed(f"E_SCHEMA: {label} line {i} unknown record type {r.get('type')!r} (policy: reject)")
        if set(r) != keys:
            raise FailClosed(f"E_SCHEMA: {label} line {i} fields differ: unknown={sorted(set(r) - keys)} missing={sorted(keys - set(r))} (policy: reject)")
    return recs[-1]


# ------------------------------------------------------------------ 入口
def verify_gate_baseline(*, root, baseline_registry, gate_registry, er_registry, pth, git_show: Callable[[str, str], bytes]) -> list[str]:
    try:
        for label, p in (("root", root), ("baseline_registry", baseline_registry), ("gate_registry", gate_registry),
                         ("er_registry", er_registry), ("pth", pth)):
            _check_temp_path(p, label)
        root, pth = Path(root), Path(pth)
        errs: list[str] = []
        # 1 基线登记：整链 + 结构 + 版本序列
        recs = read_chain(baseline_registry, "baseline_registry")
        _check_baseline_structure(recs)
        top = max(PINNED_VERSIONS)
        if len(recs) < top:
            errs.append(f"E_PINNED: version {top} missing (registry ends at v{len(recs)}); pinned versions cannot be dropped")
        usable = [_check_record(k, r, recs, git_show, errs) for k, r in enumerate(recs)]
        latest = recs[-1]
        # 2 工作树 == 最新基线
        tree = {f: _sha_bytes((root / f).read_bytes()) for f in ALL_FILES}
        pth_sha = _sha_bytes(pth.read_bytes())
        tree_gate = gate_code_hash_from(tree)
        if usable[-1]:
            want = {**latest["files"], **latest["er_files"]}
            for f in ALL_FILES:
                if tree[f] != want[f]:
                    errs.append(f"E_TREE: {f} sha256 != baseline v{latest['version']} (unapproved change)")
            if tree_gate != latest["gate_code_hash"]:
                errs.append(f"E_TREE: working gate_code_hash != baseline v{latest['version']} gate_code_hash")
        # 3 gate_registry：整链 + 字段 + 最新记录
        g = _check_lock_registry(read_chain(gate_registry, "gate_registry"), "gate_lock", GATE_LOCK_KEYS, "gate_registry")
        if g["gate_code_hash"] != tree_gate or g["gate_code_hash"] != latest["gate_code_hash"]:
            errs.append("E_GATE_REG: latest gate_lock gate_code_hash != working tree / latest baseline")
        gf = g["file_sha256"]
        if not (isinstance(gf, dict) and set(gf) == set(GATE_HASH_FILES) and all(gf[f] == tree[f] for f in GATE_HASH_FILES)):
            errs.append("E_GATE_REG: latest gate_lock file_sha256 != working tree")
        # 4 entry_restriction_registry：整链 + 字段 + 最新记录
        e = _check_lock_registry(read_chain(er_registry, "er_registry"), "entry_restriction_lock", ER_LOCK_KEYS, "er_registry")
        if e["er_code_hash"] != er_hash_from(tree, pth_sha):
            errs.append("E_ER_REG: latest entry_restriction_lock er_code_hash != ER hash of working tree + .pth")
        ef = e["file_sha256"]
        if not (isinstance(ef, dict) and set(ef) == set(ER_FILES) | {str(pth)}):
            errs.append("E_ER_REG: latest entry_restriction_lock file_sha256 must list exactly the ER files + the .pth path")
        else:
            if any(ef[f] != tree[f] or (usable[-1] and ef[f] != latest["er_files"][f]) for f in ER_FILES):
                errs.append("E_ER_REG: latest entry_restriction_lock file_sha256 != working tree / latest baseline")
            if ef[str(pth)] != pth_sha:
                errs.append("E_ER_REG: latest entry_restriction_lock file_sha256 .pth entry != sha256 of the .pth")
        if e["gate_code_hash"] != latest["gate_code_hash"] or e["gate_code_hash"] != tree_gate:
            errs.append("E_ER_REG: latest entry_restriction_lock gate_code_hash != latest baseline / working tree")
        return errs
    except FailClosed as e:
        return [str(e)]
    except Exception as e:  # noqa: BLE001 - fail closed
        return [f"E_FAIL_CLOSED: {type(e).__name__}: {e}"]
