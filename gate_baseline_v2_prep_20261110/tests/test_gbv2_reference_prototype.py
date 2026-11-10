"""Gate Baseline v2 参考集成原型（reference/gate_baseline_v2/gbv2_reference.py）的核验矩阵。

只在 tmp 沙箱 + 合成登记上运行；方案 B 仍为 CANDIDATE；不写正式登记、不修改正式闸门；没有任何 RELEASED 放行。
每个负向用例都断言**具体的错误码**（而不仅是“有错误”），防止因无关原因失败而误判为通过。
"""
from __future__ import annotations

import copy
import json

import pytest

import gbv2_support as S
from gbv2_support import Sandbox, build_record, V1, V2, PRE_FIX


def codes(errs):
    return {e.split(":", 1)[0] for e in errs}


def has(errs, code, text=""):
    return any(e.startswith(code + ":") and text in e for e in errs)


@pytest.fixture
def sb(tmp_path):
    return Sandbox(tmp_path).standard()


# =============================================================== 正向基准（唯一的通过组合：v2 代码 + v1/v2 基线 + 匹配的 gate/ER 登记）
def test_P01_v2_code_with_v1_v2_baseline_and_matching_registries_passes(sb):
    assert sb.verify() == []


def test_P02_v2_record_matches_candidate_B_manifest_and_manifest_stays_candidate(sb):
    M = json.loads(S.B_MANIFEST.read_text())
    assert M["status"].startswith("CANDIDATE - NOT ADOPTED") and "ADOPTED" not in M["status"].replace("NOT ADOPTED", "")
    r2 = sb.recs[1]
    assert r2["commit"] == M["approved_commit"] == V2 and r2["files"] == M["files"] and r2["er_files"] == M["er_files"]
    assert r2["gate_code_hash"] == M["gate_code_hash"] and sb.recs[0]["commit"] == M["previous"]["commit"] == V1


def test_P03_v1_to_v2_changes_only_run_builder_gated(sb):
    assert sb.recs[1]["approved_changes"] == ["scripts/run_builder_gated.py"]
    a, b = S.commit_shas(V1), S.commit_shas(V2)
    assert [f for f in S.ALL_FILES if a[f] != b[f]] == ["scripts/run_builder_gated.py"]


# =============================================================== 1/2 完整提交 SHA 与 v1/v2 固定
@pytest.mark.parametrize("bad", ["aa5a98c", "AA5A98C331FA413487EF0FF0F4FEF736DED00564", None, "", "0" * 40], ids=["short", "upper", "none", "empty", "nonexistent"])
def test_C01_v2_commit_must_be_the_full_pinned_sha(tmp_path, bad):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1))
    r2 = build_record(2, V2, r1); r2["commit"] = bad; sb.append_baseline(r2); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_COMMIT") or has(errs, "E_PINNED"), errs


def test_C02_v1_must_be_9a4cb1d(tmp_path):
    sb = Sandbox(tmp_path)
    r1 = sb.append_baseline(build_record(1, PRE_FIX)); sb.append_baseline(build_record(2, V2, r1)); sb.register_both()
    assert has(sb.verify(), "E_PINNED", "version 1"), sb.verify()


def test_C03_v2_must_be_aa5a98c(tmp_path):
    """v2 用了另一个内容相同的提交（f4b7f32，修复提交）→ 不是固定的 v2 提交 → 失败。"""
    import subprocess
    other = subprocess.run(["git", "rev-parse", "f4b7f32"], cwd=S.ROOT, capture_output=True, text=True, check=True).stdout.strip()
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); sb.append_baseline(build_record(2, other, r1)); sb.register_both()
    assert has(sb.verify(), "E_PINNED", "version 2"), sb.verify()


def test_C04_registries_missing_pinned_v2_fail(tmp_path):
    """只有 v1（例如把 v2 截掉）→ 缺少固定版本 v2 → 失败。"""
    sb = Sandbox(tmp_path, code_commit=V1); sb.append_baseline(build_record(1, V1)); sb.register_both()
    assert has(sb.verify(), "E_PINNED", "version 2"), sb.verify()


# =============================================================== 3/4 逐文件 SHA256（5 个 gate + 4 个 ER，去重 7 个）
@pytest.mark.parametrize("f", S.ALL_FILES)
def test_F01_working_file_change_fails_even_if_reregistered(sb, f):
    sb.write(f, (sb.root / f).read_bytes() + b"\n# unauthorised\n"); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_TREE", f), errs


@pytest.mark.parametrize("f", S.ALL_FILES)
def test_F02_record_sha_not_matching_commit_content_fails(tmp_path, f):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1)
    for k in ("files", "er_files"):
        if f in r2[k]:
            r2[k][f] = "0" * 64
    sb.append_baseline(r2); sb.register_both()
    assert has(sb.verify(), "E_FILE_SHA", f), sb.verify()


# =============================================================== 5 v1→v2 只允许 run_builder_gated.py
def test_T01_v1_to_v2_extra_changed_file_rejected(tmp_path):
    sb = Sandbox(tmp_path); r1 = build_record(1, V1); r1["files"]["src/paper/run_gate.py"] = "1" * 64
    r1 = sb.append_baseline(r1); sb.append_baseline(build_record(2, V2, r1)); sb.register_both()
    assert has(sb.verify(), "E_TRANSITION", "src/paper/run_gate.py"), sb.verify()


@pytest.mark.parametrize("ac", [[], ["scripts/run_builder_gated.py", "scripts/continuity_gate.py"], ["scripts/*"], ["scripts/"]],
                         ids=["empty", "extra", "wildcard", "dir"])
def test_T02_approved_changes_must_equal_actual_changes_exactly(tmp_path, ac):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1))
    sb.append_baseline(build_record(2, V2, r1, approved_changes=ac)); sb.register_both()
    errs = sb.verify()
    if ac in (["scripts/*"], ["scripts/"]):
        assert has(errs, "E_WHITELIST", "non-explicit"), errs
    else:
        assert has(errs, "E_TRANSITION", "approved_changes"), errs


# =============================================================== 6a 白名单（显式路径、不多不少）
@pytest.mark.parametrize("mut", ["wildcard", "dir", "dotdot", "abs", "extra", "missing", "er_missing", "er_extra", "er_files_disagree"])
def test_W01_whitelist_strict(tmp_path, mut):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1)
    F, E = r2["files"], r2["er_files"]
    if mut == "wildcard":
        F["scripts/*"] = F.pop("scripts/continuity_gate.py")
    elif mut == "dir":
        F["src/paper/"] = F.pop("src/paper/run_gate.py")
    elif mut == "dotdot":
        F["scripts/../scripts/run_builder_gated.py"] = F.pop("scripts/run_builder_gated.py")
    elif mut == "abs":
        F["/workspace/quant-desk/scripts/continuity_gate.py"] = F.pop("scripts/continuity_gate.py")
    elif mut == "extra":
        F["scripts/qd_ledger_guard.py"] = E["scripts/qd_ledger_guard.py"]
    elif mut == "missing":
        F.pop("src/paper/shadow_runner.py")
    elif mut == "er_missing":
        E.pop("scripts/ledger_perms.py")
    elif mut == "er_extra":
        E["src/paper/run_gate.py"] = F["src/paper/run_gate.py"]
    elif mut == "er_files_disagree":
        E["scripts/run_builder_gated.py"] = S.sha(S.git_show(V1, "scripts/run_builder_gated.py"))
    sb.append_baseline(r2); sb.register_both()
    errs = sb.verify()
    if mut in ("wildcard", "dir", "dotdot", "abs"):
        assert has(errs, "E_WHITELIST", "non-explicit"), errs        # 显式路径检查本身（不只是集合不等）
    elif mut == "er_files_disagree":
        assert has(errs, "E_WHITELIST", "disagree"), errs
    else:
        assert has(errs, "E_WHITELIST", "must list exactly"), errs


# =============================================================== 6b gate_code_hash / ER hash / 最新登记记录
def test_H01_baseline_gate_code_hash_wrong(tmp_path):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1); r2["gate_code_hash"] = "0" * 64
    sb.append_baseline(r2); sb.register_both()
    assert has(sb.verify(), "E_GATE_HASH", "baseline v2"), sb.verify()


def test_H02_latest_gate_lock_hash_wrong(sb):
    sb.register_gate(gate_code_hash="0" * 64)
    assert has(sb.verify(), "E_GATE_REG", "gate_code_hash"), sb.verify()


def test_H03_latest_gate_lock_file_sha_wrong(sb):
    s = sb.cur_shas(); sb.register_gate(file_sha256={"scripts/continuity_gate.py": "0" * 64, "scripts/run_builder_gated.py": s["scripts/run_builder_gated.py"]})
    assert has(sb.verify(), "E_GATE_REG", "file_sha256"), sb.verify()


def test_H04_latest_er_hash_wrong(sb):
    sb.register_er(er_code_hash="f" * 64)
    assert has(sb.verify(), "E_ER_REG", "er_code_hash"), sb.verify()


def test_H05_latest_er_file_sha_wrong(sb):
    s = sb.cur_shas(); fs = {f: s[f] for f in S.ER_FILES} | {str(sb.pth): S.sha(sb.pth.read_bytes())}
    fs["scripts/ledger_perms.py"] = "0" * 64
    sb.register_er(file_sha256=fs)
    assert has(sb.verify(), "E_ER_REG", "file_sha256"), sb.verify()


def test_H06_er_pth_sha_wrong(sb):
    s = sb.cur_shas(); fs = {f: s[f] for f in S.ER_FILES} | {str(sb.pth): "0" * 64}
    sb.register_er(file_sha256=fs)
    assert has(sb.verify(), "E_ER_REG", "pth"), sb.verify()


def test_H07_er_lock_gate_code_hash_wrong(sb):
    sb.register_er(gate_code_hash="0" * 64)
    assert has(sb.verify(), "E_ER_REG", "gate_code_hash"), sb.verify()


def test_H08_only_latest_record_counts(sb):
    """较早的错误记录不影响；但最新记录错误时，即使更早有正确记录也失败。"""
    sb.register_gate(gate_code_hash="0" * 64); sb.register_gate()
    assert sb.verify() == []
    sb.register_gate(gate_code_hash="0" * 64)
    assert has(sb.verify(), "E_GATE_REG"), sb.verify()


def test_H09_registries_exist_but_registered_for_other_code_fail(tmp_path):
    """“登记存在”不足以通过：登记是针对 v1 代码做的，工作树是 v2。"""
    sb = Sandbox(tmp_path, code_commit=V1); sb.standard_baselines(); sb.register_both(); sb.put_commit_code(V2)
    errs = sb.verify()
    assert has(errs, "E_GATE_REG") and has(errs, "E_ER_REG"), errs


def test_H10_pth_missing_fails_closed(sb):
    sb.pth.unlink()
    assert has(sb.verify(), "E_FAIL_CLOSED"), sb.verify()


# =============================================================== 6c/6d 整条链（基线 / gate / ER 三个登记）
REGS = ["baseline", "gate_reg", "er_reg"]


@pytest.mark.parametrize("reg", REGS)
@pytest.mark.parametrize("dmg", ["missing", "empty", "tail_no_newline", "blank_line", "bad_json", "tamper_field", "reorder", "seq_gap_rehashed", "non_object", "prev_link_rehashed"])
def test_K01_chain_damage_fails_closed(sb, reg, dmg):
    p = getattr(sb, reg); L = Sandbox.lines(p)
    if reg != "baseline":
        (sb.register_gate if reg == "gate_reg" else sb.register_er)(); L = Sandbox.lines(p)
    if dmg == "missing":
        p.unlink()
    elif dmg == "empty":
        p.write_text("")
    elif dmg == "tail_no_newline":
        p.write_text("\n".join(L))
    elif dmg == "blank_line":
        p.write_text(L[0] + "\n\n" + "".join(x + "\n" for x in L[1:]))
    elif dmg == "bad_json":
        p.write_text("".join(x + "\n" for x in L) + "{not json\n")
    elif dmg == "tamper_field":
        r = json.loads(L[0]); r["ts_utc"] = "1999-01-01T00:00:00+00:00"; L[0] = json.dumps(r); p.write_text("".join(x + "\n" for x in L))
    elif dmg == "reorder":
        p.write_text("".join(x + "\n" for x in [L[1], L[0]] + L[2:]))
    elif dmg == "seq_gap_rehashed":
        recs = [json.loads(x) for x in L]; out = []; prev = "0" * 64
        for i, r in enumerate(recs):
            r = dict(r); r["seq"] = i * 2; r["prev_hash"] = prev; r.pop("hash")
            r["hash"] = S.FS._sha(r); prev = r["hash"]; out.append(json.dumps(r))
        p.write_text("".join(x + "\n" for x in out))
        assert S.FS.chain_verify(p)["ok"] is True          # failstop 自身不检查 seq 连续；原型必须更严格
    elif dmg == "prev_link_rehashed":
        r = json.loads(L[-1]); r["prev_hash"] = "1" * 64; r.pop("hash"); r["hash"] = S.FS._sha(r); L[-1] = json.dumps(r)
        p.write_text("".join(x + "\n" for x in L))          # 只有链接断开：本行 hash 自洽、seq 连续
    elif dmg == "non_object":
        p.write_text("".join(x + "\n" for x in L) + "[1, 2]\n")
    errs = sb.verify()
    assert has(errs, "E_CHAIN") or has(errs, "E_FAIL_CLOSED"), errs


# =============================================================== 7 版本严格递增、previous 准确对应
def test_V01_duplicate_version(sb):
    sb.append_baseline(build_record(2, V2, sb.recs[-1]))
    assert has(sb.verify(), "E_VERSION"), sb.verify()


def test_V02_skipped_version(tmp_path):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r = build_record(3, V2, r1); sb.append_baseline(r); sb.register_both()
    assert has(sb.verify(), "E_VERSION"), sb.verify()


def test_V03_does_not_start_at_1(tmp_path):
    sb = Sandbox(tmp_path); r = build_record(2, V2, None); sb.append_baseline(r); sb.register_both()
    assert has(sb.verify(), "E_VERSION"), sb.verify()


@pytest.mark.parametrize("bad", ["2", 2.0, True, None], ids=["str", "float", "bool", "none"])
def test_V04_version_must_be_plain_int(tmp_path, bad):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1); r2["version"] = bad
    sb.append_baseline(r2); sb.register_both()
    assert has(sb.verify(), "E_VERSION") or has(sb.verify(), "E_SCHEMA"), sb.verify()


def test_V05_decreasing_version(sb):
    sb.append_baseline(build_record(1, V1, sb.recs[-1]))
    assert has(sb.verify(), "E_VERSION"), sb.verify()


@pytest.mark.parametrize("mut", ["commit", "version", "record_hash", "missing", "extra_key", "v1_has_previous"])
def test_V06_previous_must_point_exactly_at_prior_version(tmp_path, mut):
    sb = Sandbox(tmp_path); r1 = build_record(1, V1)
    if mut == "v1_has_previous":
        r1["previous"] = {"version": 0, "commit": V1, "record_hash": "0" * 64}
    r1 = sb.append_baseline(r1); r2 = build_record(2, V2, r1)
    if mut == "commit":
        r2["previous"]["commit"] = PRE_FIX
    elif mut == "version":
        r2["previous"]["version"] = 0
    elif mut == "record_hash":
        r2["previous"]["record_hash"] = "0" * 64
    elif mut == "missing":
        r2["previous"] = None
    elif mut == "extra_key":
        r2["previous"]["note"] = "x"
    sb.append_baseline(r2); sb.register_both()
    assert has(sb.verify(), "E_PREVIOUS"), sb.verify()


# =============================================================== 未知字段 / 未知类型 / 状态 —— 明确策略：拒绝（失败关闭）
@pytest.mark.parametrize("where", ["baseline_extra", "baseline_missing", "gate_extra", "gate_missing", "er_extra", "er_missing",
                                   "baseline_type", "gate_type", "er_type", "unknown_schema"])
def test_U01_unknown_or_missing_fields_fail_closed(tmp_path, where):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1)
    if where == "baseline_extra":
        r2["override"] = True
    elif where == "baseline_missing":
        r2.pop("approval_ref")
    elif where == "unknown_schema":
        r2["schema"] = "gate_baseline/v9"
    sb.append_baseline(r2)
    if where == "baseline_type":
        S.FS.chain_append(sb.baseline, {"type": "gate_baseline_note", "text": "x"})
    sb.register_gate(**({"override": True} if where == "gate_extra" else {}))
    sb.register_er(**({"bypass": "yes"} if where == "er_extra" else {}))
    if where in ("gate_missing", "er_missing"):
        p = sb.gate_reg if where == "gate_missing" else sb.er_reg
        recs = [json.loads(x) for x in Sandbox.lines(p)]; recs[-1].pop("hash_method"); Sandbox.rewrite_chain(p, recs)
    if where == "gate_type":
        S.FS.chain_append(sb.gate_reg, {"type": "gate_override", "gate_code_hash": "0" * 64})
    if where == "er_type":
        S.FS.chain_append(sb.er_reg, {"type": "er_waiver"})
    assert has(sb.verify(), "E_SCHEMA"), sb.verify()


@pytest.mark.parametrize("st", ["ADOPTED", "adopted", "CANDIDATE - ADOPTED", "", None])
def test_S01_status_other_than_candidate_rejected(tmp_path, st):
    sb = Sandbox(tmp_path); r1 = sb.append_baseline(build_record(1, V1)); sb.append_baseline(build_record(2, V2, r1, status=st)); sb.register_both()
    assert has(sb.verify(), "E_STATUS"), sb.verify()


# =============================================================== 9 回滚：必须产生新版本
def _rollback_v3(sb, **kw):
    sb.put_commit_code(V1)
    r3 = build_record(3, V1, sb.recs[-1], reason="rollback", rollback_to_version=1,
                      approval_ref="SYNTHETIC rollback approval (test only)", **kw)
    return r3


def test_R01_rollback_with_new_version_v3_passes_in_sandbox(sb):
    sb.append_baseline(_rollback_v3(sb)); sb.register_both()
    assert sb.verify() == []


def test_R02_rollback_by_restore_registration_only_fails(sb):
    sb.put_commit_code(V1); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_TREE") and has(errs, "E_GATE_REG"), errs


def test_R03_rollback_by_editing_v2_record_in_place_fails(sb):
    L = Sandbox.lines(sb.baseline); r = json.loads(L[1]); r1 = json.loads(L[0])
    r["files"], r["er_files"], r["gate_code_hash"] = r1["files"], r1["er_files"], r1["gate_code_hash"]
    L[1] = json.dumps(r); sb.baseline.write_text("".join(x + "\n" for x in L)); sb.put_commit_code(V1); sb.register_both()
    assert has(sb.verify(), "E_CHAIN"), sb.verify()


def test_R04_rollback_by_editing_v2_and_rehashing_whole_chain_fails(sb):
    recs = [json.loads(x) for x in Sandbox.lines(sb.baseline)]
    recs[1]["files"], recs[1]["er_files"], recs[1]["gate_code_hash"] = recs[0]["files"], recs[0]["er_files"], recs[0]["gate_code_hash"]
    recs[1]["approved_changes"] = []
    Sandbox.rewrite_chain(sb.baseline, recs); sb.put_commit_code(V1); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_FILE_SHA") or has(errs, "E_PINNED"), errs


def test_R05_rollback_by_truncating_v2_fails(sb):
    L = Sandbox.lines(sb.baseline); sb.baseline.write_text(L[0] + "\n"); sb.put_commit_code(V1); sb.register_both()
    assert has(sb.verify(), "E_PINNED", "version 2"), sb.verify()


def test_R06_rollback_by_redeclaring_version_1_fails(sb):
    sb.put_commit_code(V1); sb.append_baseline(build_record(1, V1, sb.recs[-1], reason="rollback", rollback_to_version=1)); sb.register_both()
    assert has(sb.verify(), "E_VERSION"), sb.verify()


@pytest.mark.parametrize("mut", ["target_files_differ", "target_missing", "target_is_previous", "reason_not_rollback", "no_approval", "changes_wrong"])
def test_R07_rollback_record_strictness(sb, mut):
    r3 = _rollback_v3(sb)
    if mut == "target_files_differ":
        sb.put_commit_code(V2)
        r3 = build_record(3, V2, sb.recs[-1], reason="rollback", rollback_to_version=1, approval_ref="SYNTHETIC")
    elif mut == "target_missing":
        r3["rollback_to_version"] = 7
    elif mut == "target_is_previous":
        r3["rollback_to_version"] = 2
    elif mut == "reason_not_rollback":
        r3["reason"] = "upgrade"
    elif mut == "no_approval":
        r3["approval_ref"] = ""
    elif mut == "changes_wrong":
        r3["approved_changes"] = ["scripts/continuity_gate.py"]
    sb.append_baseline(r3); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_ROLLBACK") or has(errs, "E_TRANSITION") or has(errs, "E_SCHEMA"), errs


def test_R08_upgrade_beyond_v2_without_rollback_marker_but_v1_content_is_rollback(sb):
    """把 v1 内容标成 upgrade（v3）也要被识别：内容与更早版本相同 → 必须声明为 rollback。"""
    sb.put_commit_code(V1); r3 = build_record(3, V1, sb.recs[-1], reason="upgrade"); sb.append_baseline(r3); sb.register_both()
    assert has(sb.verify(), "E_ROLLBACK"), sb.verify()


# =============================================================== 10 只在临时目录运行
@pytest.mark.parametrize("which", ["root", "baseline_registry", "gate_registry", "er_registry", "pth"])
def test_Z01_refuses_formal_paths(sb, which):
    from pathlib import Path
    formal = {"root": Path("/workspace/quant-desk"), "baseline_registry": Path("/workspace/quant-desk/reports/gate_baseline/x.jsonl"),
              "gate_registry": Path("/workspace/quant-desk/reports/phase3j/gate_registry.jsonl"),
              "er_registry": Path("/workspace/quant-desk/reports/phase3k/entry_restriction_registry.jsonl"),
              "pth": Path("/workspace/quant-desk/.venv/lib/x.pth")}[which]
    errs = sb.verify(**{which: formal})
    assert has(errs, "E_PATH"), errs


def test_Z02_refuses_non_temp_root(sb):
    """非临时目录（且不在正式工作区）的路径同样拒绝；不依赖被测代码自身所在位置（归档副本也在 /tmp 下）。"""
    from pathlib import Path
    errs = sb.verify(root=Path("/workspace/gbv2_not_a_temp_dir_root"))
    assert has(errs, "E_PATH"), errs


def test_Z03_reference_is_not_imported_by_production_code():
    import subprocess
    out = subprocess.run(["git", "grep", "-l", "-E", "gbv2_reference|gate_baseline_v2", "--", "scripts", "src"], cwd=S.ROOT, capture_output=True, text=True)
    assert out.stdout.strip() == ""


def test_Z04_no_released_path_in_reference():
    src = (S.ROOT / "reference/gate_baseline_v2/gbv2_reference.py").read_text()
    assert "RELEASED" not in src and "hold_registry" not in src
