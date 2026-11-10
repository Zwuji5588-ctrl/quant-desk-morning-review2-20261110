"""DEF-H3 测试契约 —— 方案 B（候选，待用户选择）：新增版本化 gate-baseline 契约测试；H01/G01 原测试作为 v1 历史冻结证据保留不变。

契约（B）：
* 基线清单有版本号；v2 必须明确引用 v1（= H01/G01 冻结的 9a4cb1d，40 位完整 SHA），版本号严格 +1；
* 清单必须**逐个列出全部 5 个已登记门禁文件**（不多不少、显式路径、无通配符），每个文件给出 sha256；
* 40 位完整的批准提交 SHA；批准提交中每个文件的 sha256 == 清单 == 工作树；
* 清单中的 gate_code_hash 必须等于按文件重算的值；ER 文件 sha256 也必须逐个一致；
* gate_code_hash、ER hash 必须与（隔离副本中的）登记最新记录一致，登记链整链有效；
* 任何异常/缺失 → 失败关闭。只凭“登记存在”不能通过。
登记相关情形只在 tmp 隔离副本中验证；不读写正式登记。本文件不实现任何 RELEASED 放行。
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

import h3_contract_support as S

MANIFEST = "B_gate_baseline_v2.candidate.json"


def _manifest_gate_hash(files: dict) -> str:
    h = hashlib.sha256()
    for f in S.GATE_FILES:
        h.update(f.encode()); h.update(bytes.fromhex(files[f]))
    return h.hexdigest()


def verify_B(root, manifest: dict, *, check_registry: bool, gate_reg=None, er_reg=None, pth=None) -> list[str]:
    try:
        errs = []
        prev = manifest.get("previous") or {}
        if not (isinstance(manifest.get("version"), int) and isinstance(prev.get("version"), int) and manifest["version"] == prev["version"] + 1):
            return ["version must be previous.version + 1"]
        if not (isinstance(prev.get("commit"), str) and S.FULL_SHA.match(prev["commit"])):
            return ["previous.commit must be a full 40-hex SHA"]
        c = manifest.get("approved_commit")
        if not (isinstance(c, str) and S.FULL_SHA.match(c)):
            return ["approved_commit must be a full 40-hex SHA"]
        if not manifest.get("approval_ref"):
            return ["approval_ref missing"]
        files = manifest.get("files")
        if not isinstance(files, dict) or any(not S.explicit_path(p) for p in files):
            return ["files must be explicit registered gate file paths (no wildcard / directory)"]
        if set(files) != set(S.REGISTERED_GATE_FILES):
            return ["files must list exactly the 5 registered gate files"]
        if any(not (isinstance(v, str) and S.HEX64.match(v)) for v in files.values()):
            return ["file sha256 malformed"]
        erf = manifest.get("er_files")
        if not isinstance(erf, dict) or set(erf) != set(S.ER_FILES) or any(not (isinstance(v, str) and S.HEX64.match(v)) for v in erf.values()):
            return ["er_files must list exactly the ER files with sha256"]
        for p in set(erf) & set(files):
            if erf[p] != files[p]:
                return [f"er_files/files disagree for {p}"]
        if manifest.get("gate_code_hash") != _manifest_gate_hash(files):
            errs.append("manifest gate_code_hash != hash recomputed from manifest file sha256")
        for p, s in sorted({**files, **erf}.items()):
            if S.sha256_bytes(S.git_show(c, p)) != s:
                errs.append(f"approved_commit content sha256 != manifest for {p}")
            if S.sha256_bytes((root / p).read_bytes()) != s:
                errs.append(f"unauthorised change: {p} sha256 != gate-baseline v{manifest['version']}")
        if S.gate_code_hash(root) != manifest.get("gate_code_hash"):
            errs.append("working gate_code_hash != manifest gate_code_hash")
        if check_registry:
            errs += S.registry_matches(root, gate_reg, er_reg, pth)
        return errs
    except Exception as e:  # noqa: BLE001 - fail closed
        return [f"exception (fail closed): {type(e).__name__}: {e}"]


@pytest.fixture
def M():
    return S.load_manifest(MANIFEST)


def _iso_v2(tmp_path, M):
    """隔离副本：所有文件取自批准提交（与被测工作树无关）。"""
    return S.Iso(tmp_path, source="commit", commit=M["approved_commit"])


def _v(iso, M):
    return verify_B(iso.root, M, check_registry=True, gate_reg=iso.gate_reg, er_reg=iso.er_reg, pth=iso.pth)


# ------------------------------------------------------------------ 被测分支本身
def test_B_tree_conforms_to_candidate_gate_baseline_v2(M):
    assert verify_B(S.ROOT, M, check_registry=False) == []


def test_B_manifest_is_marked_candidate_not_adopted(M):
    assert M["status"].startswith("CANDIDATE - NOT ADOPTED") and M["version"] == 2


def test_B_v1_is_the_h01_g01_frozen_commit_and_those_tests_are_untouched(M):
    import re
    for f in ("tests/test_morning1110_data_gates.py", "tests/test_morning1110_review2.py"):
        assert (S.ROOT / f).read_bytes() == S.git_show("aa5a98c331fa413487ef0ff0f4fef736ded00564", f)
        shas = set(re.findall(r'git", "show", f"([0-9a-f]{7,40}):', (S.ROOT / f).read_text()))
        assert shas and all(M["previous"]["commit"].startswith(s) for s in shas)


def test_B_v1_files_differ_from_v2_only_in_run_builder_gated(M):
    diff = [p for p in S.REGISTERED_GATE_FILES if S.sha256_bytes(S.git_show(M["previous"]["commit"], p)) != M["files"][p]]
    assert diff == ["scripts/run_builder_gated.py"]


# ------------------------------------------------------------------ 六类情形（隔离副本）
def test_B_case2_approved_exact_baseline_with_matching_registry_passes(tmp_path, M):
    iso = _iso_v2(tmp_path, M); iso.register_both()
    assert _v(iso, M) == []


@pytest.mark.parametrize("f", list(S.REGISTERED_GATE_FILES) + ["scripts/qd_ledger_guard.py", "scripts/ledger_perms.py"])
def test_B_case1_unauthorised_change_fails_even_if_registered(tmp_path, M, f):
    iso = _iso_v2(tmp_path, M)
    iso.write(f, (iso.root / f).read_bytes() + b"\n# unauthorised\n")
    iso.register_both()
    errs = _v(iso, M)
    assert any(f"unauthorised change: {f}" in e for e in errs), errs
    assert not any(e in ("gate_code_hash != registered", "ER hash != registered") for e in errs)


def test_B_case3_unregistered_change_fails(tmp_path, M):
    iso = S.Iso(tmp_path, source="commit", commit=M["previous"]["commit"]); iso.register_both()   # v1 登记
    iso.write("scripts/run_builder_gated.py", S.git_show(M["approved_commit"], "scripts/run_builder_gated.py"))
    errs = _v(iso, M)
    assert "gate_code_hash != registered" in errs and "ER hash != registered" in errs


def test_B_case4a_gate_hash_mismatch_fails(tmp_path, M):
    iso = _iso_v2(tmp_path, M); iso.register_both(); iso.register_gate(gate_hash="0" * 64)
    assert "gate_code_hash != registered" in _v(iso, M)


def test_B_case4b_er_hash_mismatch_fails(tmp_path, M):
    iso = _iso_v2(tmp_path, M); iso.register_both(); iso.register_er(er_code_hash="f" * 64)
    assert "ER hash != registered" in _v(iso, M)


@pytest.mark.parametrize("what", ["gate_missing", "er_missing", "gate_corrupt_tail", "er_corrupt_line", "er_chain_tampered", "er_empty"])
def test_B_case5_registry_missing_or_corrupt_fails_closed(tmp_path, M, what):
    iso = _iso_v2(tmp_path, M); iso.register_both()
    if what == "gate_missing":
        iso.gate_reg.unlink()
    elif what == "er_missing":
        iso.er_reg.unlink()
    elif what == "gate_corrupt_tail":
        with iso.gate_reg.open("a") as f:
            f.write('{"type": "gate_lock"')
    elif what == "er_corrupt_line":
        with iso.er_reg.open("a") as f:
            f.write("{not json\n")
    elif what == "er_chain_tampered":
        r = json.loads(iso.er_reg.read_text().splitlines()[0]); r["er_code_hash"] = S.er_hash(iso.root, iso.pth)[::-1]
        iso.er_reg.write_text(json.dumps(r) + "\n")
    elif what == "er_empty":
        iso.er_reg.write_text("")
    errs = _v(iso, M)
    assert errs and errs[0].startswith("exception (fail closed)")


def test_B_case6_rollback_without_restore_registration_fails(tmp_path, M):
    iso = _iso_v2(tmp_path, M); iso.register_both()
    iso.write("scripts/run_builder_gated.py", S.git_show(M["previous"]["commit"], "scripts/run_builder_gated.py"))
    errs = _v(iso, M)
    assert "gate_code_hash != registered" in errs and "ER hash != registered" in errs


def test_B_case6b_rollback_needs_new_baseline_version_not_just_restore_registration(tmp_path, M):
    iso = _iso_v2(tmp_path, M); iso.register_both()
    iso.write("scripts/run_builder_gated.py", S.git_show(M["previous"]["commit"], "scripts/run_builder_gated.py"))
    iso.register_both()
    errs = _v(iso, M)
    assert errs and all("unauthorised change: scripts/run_builder_gated.py" in e or e == "working gate_code_hash != manifest gate_code_hash" for e in errs)


# ------------------------------------------------------------------ 清单本身的严格性
@pytest.mark.parametrize("mut,expect", [
    (lambda m: m["files"].__setitem__("scripts/*", m["files"].pop("scripts/continuity_gate.py")), "explicit registered gate file paths"),
    (lambda m: m["files"].__setitem__("scripts/", "0" * 64), "explicit registered gate file paths"),
    (lambda m: m["files"].pop("src/paper/run_gate.py"), "exactly the 5 registered gate files"),
    (lambda m: m["files"].__setitem__("scripts/run_builder_gated.py", "0" * 64), "er_files/files disagree"),
    (lambda m: m.__setitem__("approved_commit", "aa5a98c"), "approved_commit must be a full"),
    (lambda m: m.__setitem__("approved_commit", "e04428e2d32291d75948f265b075e90bd8793770"), "approved_commit content sha256 != manifest"),
    (lambda m: m.__setitem__("gate_code_hash", "0" * 64), "manifest gate_code_hash != hash recomputed"),
    (lambda m: m.__setitem__("version", 3), "version must be previous.version + 1"),
    (lambda m: m["previous"].__setitem__("commit", "9a4cb1d"), "previous.commit must be a full"),
    (lambda m: m.__setitem__("approval_ref", ""), "approval_ref missing"),
    (lambda m: m["er_files"].pop("scripts/ledger_perms.py"), "er_files must list exactly"),
], ids=[f"strict{k:02d}" for k in range(11)])
def test_B_manifest_strictness(tmp_path, M, mut, expect):
    m = copy.deepcopy(M); mut(m)
    iso = _iso_v2(tmp_path, M); iso.register_both()
    errs = _v(iso, m)
    assert errs and any(expect in e for e in errs), errs
