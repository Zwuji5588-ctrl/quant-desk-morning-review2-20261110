"""DEF-H3 测试契约 —— 方案 A（候选，待用户选择）：保留 H01/G01 原冻结测试不变，另加“经过批准的精确例外”测试。

契约（A）：
* 已登记门禁文件（H01/G01 的 5 个文件）中，**不在例外清单里的**必须与冻结基线 9a4cb1d 逐字节一致；
* 例外清单中的每个文件：路径必须是显式文件（不允许通配符/目录）、必须属于已登记门禁文件；
  必须有 40 位完整的批准提交 SHA；批准提交中的该文件 sha256、清单中的 sha256、工作树中的 sha256 三者完全一致；
* gate_code_hash、ER hash 必须与（隔离副本中的）登记最新记录一致，登记链必须整链有效；
* 任何异常/缺失 → 失败关闭。只凭“登记存在”不能通过。
登记相关的六类情形只在 tmp 隔离副本中验证；不读写正式登记。本文件不实现任何 RELEASED 放行。
"""
from __future__ import annotations

import copy
import json

import pytest

import h3_contract_support as S

MANIFEST = "A_approved_exceptions.candidate.json"


def verify_A(root, manifest: dict, *, check_registry: bool, gate_reg=None, er_reg=None, pth=None) -> list[str]:
    """返回失败原因列表；空列表 = 通过。任何异常 → 失败关闭（返回含 exception 的原因）。"""
    try:
        errs = []
        base = manifest.get("frozen_baseline_commit")
        if not (isinstance(base, str) and S.FULL_SHA.match(base)):
            return ["frozen_baseline_commit must be a full 40-hex SHA"]
        if tuple(manifest.get("registered_gate_files") or ()) != S.REGISTERED_GATE_FILES:
            return ["registered_gate_files must equal the H01/G01 list exactly"]
        exc = manifest.get("exceptions")
        if not isinstance(exc, list):
            return ["exceptions must be a list"]
        paths = [e.get("path") for e in exc]
        if len(set(paths)) != len(paths):
            return ["duplicate exception path"]
        by_path = {}
        for e in exc:
            p = e.get("path")
            if not S.explicit_path(p):
                return [f"exception path not an explicit registered gate file: {p!r}"]
            c = e.get("approved_commit")
            if not (isinstance(c, str) and S.FULL_SHA.match(c)):
                return [f"approved_commit for {p} must be a full 40-hex SHA"]
            if not (isinstance(e.get("sha256"), str) and S.HEX64.match(e["sha256"])):
                return [f"sha256 for {p} malformed"]
            if not e.get("approval_ref"):
                return [f"approval_ref missing for {p}"]
            if S.sha256_bytes(S.git_show(c, p)) != e["sha256"]:
                errs.append(f"approved_commit content sha256 != manifest sha256 for {p}")
            by_path[p] = e
        for f in S.REGISTERED_GATE_FILES:
            cur = (root / f).read_bytes()
            if f in by_path:
                if S.sha256_bytes(cur) != by_path[f]["sha256"]:
                    errs.append(f"unauthorised change: {f} sha256 not the approved one")
            elif cur != S.git_show(base, f):
                errs.append(f"unauthorised change: {f} differs from frozen baseline and has no approved exception")
        if check_registry:
            errs += S.registry_matches(root, gate_reg, er_reg, pth)
        return errs
    except Exception as e:  # noqa: BLE001 - fail closed
        return [f"exception (fail closed): {type(e).__name__}: {e}"]


@pytest.fixture
def M():
    return S.load_manifest(MANIFEST)


def _iso_approved(tmp_path, M):
    """隔离副本：门禁文件取自冻结基线，例外文件取自批准提交（与被测工作树无关）。"""
    iso = S.Iso(tmp_path, source="commit", commit=M["frozen_baseline_commit"])
    for e in M["exceptions"]:
        iso.write(e["path"], S.git_show(e["approved_commit"], e["path"]))
    return iso


def _v(iso, M):
    return verify_A(iso.root, M, check_registry=True, gate_reg=iso.gate_reg, er_reg=iso.er_reg, pth=iso.pth)


# ------------------------------------------------------------------ 被测分支本身
def test_A_tree_conforms_to_candidate_exception_list(M):
    """工作树中的 5 个已登记门禁文件：非例外文件 == 9a4cb1d；例外文件 == 批准 sha256。（不含登记：正式登记不在本轮范围）"""
    assert verify_A(S.ROOT, M, check_registry=False) == []


def test_A_manifest_is_marked_candidate_not_adopted(M):
    assert M["status"].startswith("CANDIDATE - NOT ADOPTED")
    assert [e["path"] for e in M["exceptions"]] == ["scripts/run_builder_gated.py"]


def test_A_original_h01_g01_files_untouched():
    """A 的前提：H01/G01 原测试文件保持原样（与 aa5a98c 字节一致）。"""
    for f in ("tests/test_morning1110_data_gates.py", "tests/test_morning1110_review2.py"):
        assert (S.ROOT / f).read_bytes() == S.git_show("aa5a98c331fa413487ef0ff0f4fef736ded00564", f)
        assert "9a4cb1d" in (S.ROOT / f).read_text()


def test_A_frozen_commit_matches_h01_g01():
    import re
    for f in ("tests/test_morning1110_data_gates.py", "tests/test_morning1110_review2.py"):
        shas = set(re.findall(r'git", "show", f"([0-9a-f]{7,40}):', (S.ROOT / f).read_text()))
        assert shas and all(S.load_manifest(MANIFEST)["frozen_baseline_commit"].startswith(s) for s in shas)


# ------------------------------------------------------------------ 六类情形（隔离副本）
def test_A_case2_approved_exact_change_with_matching_registry_passes(tmp_path, M):
    iso = _iso_approved(tmp_path, M); iso.register_both()
    assert _v(iso, M) == []


def test_A_case1_unauthorised_change_to_excepted_file_fails_even_if_registered(tmp_path, M):
    """未授权代码变化：例外文件被改动（并且登记也“同步”更新）→ 仍失败：只凭登记存在不能判定安全。"""
    iso = _iso_approved(tmp_path, M)
    iso.write("scripts/run_builder_gated.py", (iso.root / "scripts/run_builder_gated.py").read_bytes() + b"\n# unauthorised\n")
    iso.register_both()
    errs = _v(iso, M)
    assert any("unauthorised change: scripts/run_builder_gated.py" in e for e in errs)
    assert not any("registered" in e for e in errs)          # 登记与代码一致——失败只来自批准清单


@pytest.mark.parametrize("f", ["scripts/continuity_gate.py", "src/paper/sched_data.py", "src/paper/run_gate.py", "src/paper/shadow_runner.py"])
def test_A_case1_unauthorised_change_to_non_whitelisted_gate_file_fails(tmp_path, M, f):
    iso = _iso_approved(tmp_path, M)
    iso.write(f, (iso.root / f).read_bytes() + b"\n# unauthorised\n")
    iso.register_both()
    assert any(f"unauthorised change: {f}" in e for e in _v(iso, M))


def test_A_case3_unregistered_change_fails(tmp_path, M):
    """批准的代码已就位，但登记仍停留在旧代码 → 失败。"""
    iso = S.Iso(tmp_path, source="commit", commit=M["frozen_baseline_commit"]); iso.register_both()      # 旧代码登记
    for e in M["exceptions"]:
        iso.write(e["path"], S.git_show(e["approved_commit"], e["path"]))
    errs = _v(iso, M)
    assert "gate_code_hash != registered" in errs and "ER hash != registered" in errs


def test_A_case4a_gate_hash_mismatch_fails(tmp_path, M):
    iso = _iso_approved(tmp_path, M); iso.register_both(); iso.register_gate(gate_hash="0" * 64)
    assert "gate_code_hash != registered" in _v(iso, M)


def test_A_case4b_er_hash_mismatch_fails(tmp_path, M):
    iso = _iso_approved(tmp_path, M); iso.register_both(); iso.register_er(er_code_hash="f" * 64)
    assert "ER hash != registered" in _v(iso, M)


def test_A_case4c_gate_lock_file_sha_mismatch_fails(tmp_path, M):
    """gate_code_hash 写对了但 file_sha256 清单是旧的 → 失败。"""
    iso = _iso_approved(tmp_path, M); iso.register_both()
    lock = S.latest_lock(iso.gate_reg, "gate_lock")
    fs = dict(lock["file_sha256"]); fs["scripts/run_builder_gated.py"] = M["exceptions"][0]["from_sha256"]
    S.FS.chain_append(iso.gate_reg, {**{k: v for k, v in lock.items() if k not in ("seq", "ts_utc", "prev_hash", "hash")}, "file_sha256": fs})
    assert any("file_sha256 mismatch" in e for e in _v(iso, M))


@pytest.mark.parametrize("what", ["gate_missing", "er_missing", "gate_corrupt_tail", "er_corrupt_line", "gate_chain_tampered", "gate_empty", "gate_no_lock"])
def test_A_case5_registry_missing_or_corrupt_fails_closed(tmp_path, M, what):
    iso = _iso_approved(tmp_path, M); iso.register_both()
    if what == "gate_missing":
        iso.gate_reg.unlink()
    elif what == "er_missing":
        iso.er_reg.unlink()
    elif what == "gate_corrupt_tail":
        with iso.gate_reg.open("a") as f:
            f.write('{"type": "gate_lock", "gate_code_hash": "trunc')
    elif what == "er_corrupt_line":
        with iso.er_reg.open("a") as f:
            f.write("{not json\n")
    elif what == "gate_chain_tampered":
        r = json.loads(iso.gate_reg.read_text().splitlines()[0]); r["note"] = "edited after the fact"
        iso.gate_reg.write_text(json.dumps(r) + "\n")
    elif what == "gate_empty":
        iso.gate_reg.write_text("")
    elif what == "gate_no_lock":
        iso.gate_reg.unlink(); S.FS.chain_append(iso.gate_reg, {"type": "note", "text": "no gate_lock"})
    errs = _v(iso, M)
    assert errs and errs[0].startswith("exception (fail closed)")


def test_A_case6_rollback_without_restore_registration_fails(tmp_path, M):
    iso = _iso_approved(tmp_path, M); iso.register_both()
    iso.write("scripts/run_builder_gated.py", S.git_show(M["frozen_baseline_commit"], "scripts/run_builder_gated.py"))
    errs = _v(iso, M)
    assert "gate_code_hash != registered" in errs and any("unauthorised change: scripts/run_builder_gated.py" in e for e in errs)


def test_A_case6b_rollback_with_restore_registration_still_fails_until_exception_revised(tmp_path, M):
    """A 下例外是“钉死”的：回滚到旧代码即使补了恢复登记，也必须先由用户撤销/修订例外清单，否则失败关闭。"""
    iso = _iso_approved(tmp_path, M); iso.register_both()
    iso.write("scripts/run_builder_gated.py", S.git_show(M["frozen_baseline_commit"], "scripts/run_builder_gated.py"))
    iso.register_both()
    errs = _v(iso, M)
    assert errs == ["unauthorised change: scripts/run_builder_gated.py sha256 not the approved one"]


# ------------------------------------------------------------------ 清单本身的严格性
@pytest.mark.parametrize("mut,expect", [
    (lambda m: m["exceptions"][0].__setitem__("path", "scripts/*"), "not an explicit registered gate file"),
    (lambda m: m["exceptions"][0].__setitem__("path", "scripts/"), "not an explicit registered gate file"),
    (lambda m: m["exceptions"][0].__setitem__("path", "scripts/run_builder_gated.py*"), "not an explicit registered gate file"),
    (lambda m: m["exceptions"][0].__setitem__("path", "scripts/qd_ledger_guard.py"), "not an explicit registered gate file"),
    (lambda m: m["exceptions"][0].__setitem__("path", "scripts/../scripts/run_builder_gated.py"), "not an explicit registered gate file"),
    (lambda m: m["exceptions"][0].__setitem__("approved_commit", "aa5a98c"), "full 40-hex SHA"),
    (lambda m: m["exceptions"][0].__setitem__("approved_commit", None), "full 40-hex SHA"),
    (lambda m: m["exceptions"][0].__setitem__("approved_commit", "e04428e2d32291d75948f265b075e90bd8793770"), "approved_commit content sha256 != manifest"),
    (lambda m: m["exceptions"][0].__setitem__("sha256", "0" * 64), "approved_commit content sha256 != manifest"),
    (lambda m: m["exceptions"][0].__setitem__("approval_ref", ""), "approval_ref missing"),
    (lambda m: m["exceptions"].append(dict(m["exceptions"][0])), "duplicate exception path"),
    (lambda m: m.__setitem__("frozen_baseline_commit", "9a4cb1d"), "frozen_baseline_commit must be a full"),
    (lambda m: m.__setitem__("registered_gate_files", ["scripts/*"]), "registered_gate_files must equal"),
], ids=[f"strict{k:02d}" for k in range(13)])
def test_A_manifest_strictness(tmp_path, M, mut, expect):
    m = copy.deepcopy(M); mut(m)
    iso = _iso_approved(tmp_path, M); iso.register_both()
    errs = _v(iso, m)
    assert errs and any(expect in e for e in errs), errs


def test_A_independent_hash_formula_matches_entry_module(tmp_path, monkeypatch):
    import importlib.util
    iso = S.Iso(tmp_path)
    spec = importlib.util.spec_from_file_location("rbg_contract_A", S.ROOT / "scripts/run_builder_gated.py")
    g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    assert tuple(g.GATE_FILES) == S.GATE_FILES and tuple(g.ER_FILES) == S.ER_FILES
    monkeypatch.setattr(g, "PTH", str(iso.pth))
    assert g.gate_code_hash(iso.root) == S.gate_code_hash(iso.root)
    assert g.er_hash(iso.root) == S.er_hash(iso.root, iso.pth)
