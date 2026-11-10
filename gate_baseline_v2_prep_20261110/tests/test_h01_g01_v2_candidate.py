"""H01 / G01 的版本化替代测试（候选，未采用）。

原 H01（tests/test_morning1110_data_gates.py::test_h01_...）与 G01（tests/test_morning1110_review2.py::test_g01_...）
**保持原样、不跳过、不弱化**；在 v2 代码上它们仍然失败（预期）。本文件给出将来可替代它们的 v2 契约测试候选：
v1 历史基线检查保留；v2 检查全部 gate + ER 文件；变更必须通过新版本记录。全部只在 tmp 沙箱 + 合成登记中执行。
"""
from __future__ import annotations

import json
import re

import pytest

import gbv2_support as S
from gbv2_support import Sandbox, build_record, V1, V2

H01 = ("tests/test_morning1110_data_gates.py", "test_h01_registered_gate_files_unchanged_from_baseline")
G01 = ("tests/test_morning1110_review2.py", "test_g01_registered_gate_files_unchanged_from_baseline")


def has(errs, code, text=""):
    return any(e.startswith(code + ":") and text in e for e in errs)


def _branch_sandbox(tmp_path):
    """把被测分支工作树中的 7 个文件复制进 tmp 沙箱，配 v1/v2 基线和按当前代码的合成登记。"""
    return Sandbox(tmp_path, tree=S.ROOT).standard()


# ------------------------------------------------------------------ 原测试保持不变（不跳过、不弱化、不恒通过）
@pytest.mark.parametrize("orig", [H01, G01], ids=["H01", "G01"])
def test_v2c_original_test_untouched_and_still_a_strict_byte_freeze(orig):
    f, name = orig
    src = (S.ROOT / f).read_text()
    assert (S.ROOT / f).read_bytes() == S.git_show("aa5a98c331fa413487ef0ff0f4fef736ded00564", f)
    body = src.split(f"def {name}")[1].split("\ndef ")[0]
    assert "9a4cb1d" in body and "git" in body and "skip" not in body and "xfail" not in body
    assert not re.search(r"@pytest\.mark\.(skip|xfail)", src.split(f"def {name}")[0].rsplit("\n\n", 1)[-1])


# ------------------------------------------------------------------ v1 历史基线检查仍保留（针对 git 对象，而不是工作树）
def test_h01_v2c_v1_historical_baseline_still_checked():
    r1 = build_record(1, V1)
    for f in S.GATE_BASELINE_FILES:
        assert r1["files"][f] == S.sha(S.git_show(V1, f))
    assert r1["commit"] == V1 and re.fullmatch(r"[0-9a-f]{40}", r1["commit"])


# ------------------------------------------------------------------ v2 检查全部 gate 与 ER 文件（被测分支工作树）
def test_h01_v2c_branch_tree_matches_v2_for_all_gate_and_er_files(tmp_path):
    sb = _branch_sandbox(tmp_path)
    assert sb.verify() == []
    r2 = sb.recs[1]
    assert set(r2["files"]) == set(S.GATE_BASELINE_FILES) and set(r2["er_files"]) == set(S.ER_FILES)
    for f in S.ALL_FILES:
        assert S.sha((S.ROOT / f).read_bytes()) == {**r2["files"], **r2["er_files"]}[f]


def test_g01_v2c_v1_to_v2_only_run_builder_gated_changed(tmp_path):
    sb = _branch_sandbox(tmp_path)
    assert sb.recs[1]["approved_changes"] == ["scripts/run_builder_gated.py"]
    a, b = S.commit_shas(V1), S.commit_shas(V2)
    assert [f for f in S.ALL_FILES if a[f] != b[f]] == ["scripts/run_builder_gated.py"]


@pytest.mark.parametrize("f", S.ALL_FILES)
def test_g01_v2c_unapproved_file_change_fails(tmp_path, f):
    sb = _branch_sandbox(tmp_path); sb.write(f, (sb.root / f).read_bytes() + b"\n# unapproved\n")
    assert has(sb.verify(), "E_TREE", f)


@pytest.mark.parametrize("f", S.ALL_FILES)
def test_g01_v2c_v2_file_modified_fails_even_if_reregistered(tmp_path, f):
    sb = _branch_sandbox(tmp_path); sb.write(f, (sb.root / f).read_bytes() + b"\n# modified\n"); sb.register_both()
    errs = sb.verify()
    assert has(errs, "E_TREE", f), errs                     # 重新登记不能“洗白”：工作树仍与 v2 基线不一致


@pytest.mark.parametrize("bad", [None, "", "aa5a98c", "aa5a98c331fa"], ids=["none", "empty", "short7", "short12"])
def test_h01_v2c_missing_full_approved_sha_fails(tmp_path, bad):
    sb = Sandbox(tmp_path, tree=S.ROOT); r1 = sb.append_baseline(build_record(1, V1)); r2 = build_record(2, V2, r1); r2["commit"] = bad
    sb.append_baseline(r2); sb.register_both()
    assert has(sb.verify(), "E_COMMIT"), sb.verify()


def test_h01_v2c_wrong_gate_code_hash_fails(tmp_path):
    sb = _branch_sandbox(tmp_path); sb.register_gate(gate_code_hash="0" * 64)
    assert has(sb.verify(), "E_GATE_REG", "gate_code_hash")


def test_h01_v2c_wrong_er_hash_fails(tmp_path):
    sb = _branch_sandbox(tmp_path); sb.register_er(er_code_hash="0" * 64)
    assert has(sb.verify(), "E_ER_REG", "er_code_hash")


@pytest.mark.parametrize("kind", ["wrong", "skip", "duplicate"])
def test_g01_v2c_version_errors_fail(tmp_path, kind):
    sb = Sandbox(tmp_path, tree=S.ROOT); r1 = sb.append_baseline(build_record(1, V1))
    if kind == "wrong":
        r2 = build_record(2, V2, r1); r2["version"] = 1; sb.append_baseline(r2)
    elif kind == "skip":
        sb.append_baseline(build_record(3, V2, r1))
    else:
        r2 = sb.append_baseline(build_record(2, V2, r1)); sb.append_baseline(build_record(2, V2, r2))
    sb.register_both()
    assert has(sb.verify(), "E_VERSION"), sb.verify()


def test_g01_v2c_return_to_v1_requires_new_version_not_registry_revert(tmp_path):
    sb = _branch_sandbox(tmp_path)
    sb.put_commit_code(V1); sb.register_both()                          # 只把登记“改回” v1 的哈希
    assert has(sb.verify(), "E_TREE")
    sb.append_baseline(build_record(3, V1, sb.recs[-1], reason="rollback", rollback_to_version=1, approval_ref="SYNTHETIC"))
    assert sb.verify() == []                                             # 只有新版本 v3（内容 = v1）才可能通过（仅沙箱）


def test_g01_v2c_candidate_manifest_unchanged_and_not_adopted():
    M = json.loads(S.B_MANIFEST.read_text())
    assert S.B_MANIFEST.read_bytes() == S.git_show("61b014be78166d23f6c4680a7d81c37a5d40cde8", "tests/fixtures_h3_contract/B_gate_baseline_v2.candidate.json")
    assert M["status"].startswith("CANDIDATE - NOT ADOPTED")
