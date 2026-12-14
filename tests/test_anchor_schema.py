# tests/test_anchor_schema.py - 不変コアアンカー (anchor.schema.json, anchor.sample.json) 単体テスト
from __future__ import annotations

import copy
import json
from pathlib import Path
import pytest

from backend.engine.guards.validate_anchor import validate_anchor_data, validate_anchor_file
from backend.engine.audit.audit_paper import PaperAuditor


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def sample_anchor_data(repo_root: Path) -> dict:
    anchor_path = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    with open(anchor_path, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def anchor_schema(repo_root: Path) -> dict:
    schema_path = repo_root / "templates" / "schemas" / "anchor.schema.json"
    with open(schema_path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_sample_anchor_valid(repo_root: Path):
    """context/anchor.sample.json がスキーマおよびセマンティック規則に完全に適合すること"""
    anchor_path = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    schema_path = repo_root / "templates" / "schemas" / "anchor.schema.json"

    is_valid, errors = validate_anchor_file(anchor_path, schema_path)
    assert is_valid, f"Validation failed with errors: {errors}"
    assert len(errors) == 0


def test_production_anchor_valid(repo_root: Path):
    """本番用 context/anchor.json (Milestone 6.1) がスキーマおよびセマンティック規則に完全に適合すること"""
    anchor_path = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.json"
    schema_path = repo_root / "templates" / "schemas" / "anchor.schema.json"

    assert anchor_path.exists(), "context/anchor.json が存在しません"
    is_valid, errors = validate_anchor_file(anchor_path, schema_path)
    assert is_valid, f"Production anchor validation failed with errors: {errors}"
    assert len(errors) == 0

    with open(anchor_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Milestone 6.1+ 必須要件の検査 (C1, C2 の2大貢献と定量演算向けスリム化記号表)
    contribs = data["contributions"]
    assert len(contribs) == 2
    assert contribs[0]["id"] == "C1"
    assert contribs[1]["id"] == "C2"

    symbols = {n["symbol"] for n in data["global_notation_table"]}
    for required_sym in ["$q$", "$\\mathbf{v}(x)$", "$S_{\\text{vec}}(q, c)$"]:
        assert required_sym in symbols, f"必須記号 {required_sym} が global_notation_table に含まれていません"

    # anchor.sample.json と anchor.json の厳密一致を検証
    sample_path = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    with open(sample_path, "r", encoding="utf-8") as f:
        sample_data = json.load(f)
    assert sample_data == data, "context/anchor.sample.json は context/anchor.json と厳密に同一である必要があります"


def test_missing_required_field_fails(sample_anchor_data: dict, anchor_schema: dict):
    """必須フィールド (例: structured_abstract.key_results) 欠損時のスキーマエラー検出"""
    invalid_data = copy.deepcopy(sample_anchor_data)
    del invalid_data["paper_metadata"]["structured_abstract"]["key_results"]

    is_valid, errors = validate_anchor_data(invalid_data, anchor_schema)
    assert not is_valid
    assert any("key_results" in err and "is a required property" in err for err in errors)


def test_unknown_property_rejected(sample_anchor_data: dict, anchor_schema: dict):
    """未承認フィールドが additionalProperties: false により機械的に拒絶されること"""
    invalid_data = copy.deepcopy(sample_anchor_data)
    invalid_data["paper_metadata"]["hallucinated_property"] = "illegal_value"

    is_valid, errors = validate_anchor_data(invalid_data, anchor_schema)
    assert not is_valid
    assert any("Additional properties are not allowed" in err for err in errors)


def test_contribution_count_bounds(sample_anchor_data: dict, anchor_schema: dict):
    """貢献数が minItems (2) 未満、または maxItems (4) 超過の場合に拒絶されること"""
    # 1. 1件に削る (< 2)
    invalid_min = copy.deepcopy(sample_anchor_data)
    invalid_min["contributions"] = [invalid_min["contributions"][0]]
    is_valid, errors = validate_anchor_data(invalid_min, anchor_schema)
    assert not is_valid
    assert any("should be non-empty" in err or "too short" in err or "minItems" in err for err in errors)

    # 2. 5件に増やす (> 4)
    invalid_max = copy.deepcopy(sample_anchor_data)
    while len(invalid_max["contributions"]) < 5:
        extra_contrib = copy.deepcopy(invalid_max["contributions"][0])
        extra_contrib["id"] = f"C{len(invalid_max['contributions']) + 1}"
        invalid_max["contributions"].append(extra_contrib)

    is_valid, errors = validate_anchor_data(invalid_max, anchor_schema)
    assert not is_valid
    assert any("too long" in err or "maxItems" in err for err in errors)


def test_contribution_id_format(sample_anchor_data: dict, anchor_schema: dict):
    """貢献IDが C1〜C4 のパターンに適合しない場合に拒絶されること"""
    invalid_data = copy.deepcopy(sample_anchor_data)
    invalid_data["contributions"][0]["id"] = "INVALID_ID"

    is_valid, errors = validate_anchor_data(invalid_data, anchor_schema)
    assert not is_valid
    assert any("does not match '^C[1-4]$'" in err for err in errors)


def test_duplicate_symbol_fails(sample_anchor_data: dict, anchor_schema: dict):
    """数式記号表に重複したシンボルまたはLaTeXコマンドがある場合にセマンティックエラーを検知すること"""
    invalid_data = copy.deepcopy(sample_anchor_data)
    duplicate_item = copy.deepcopy(invalid_data["global_notation_table"][0])
    invalid_data["global_notation_table"].append(duplicate_item)

    is_valid, errors = validate_anchor_data(invalid_data, anchor_schema)
    assert not is_valid
    assert any("[SEMANTIC_ERROR]" in err and "既に定義されています" in err for err in errors)


def test_audit_paper_integrates_anchor(repo_root: Path, tmp_path: Path):
    """PaperAuditor がアンカーを読み込み、正常時は INFO、不正時は BLOCKER を報告すること"""
    # 1. 正常系: sample_src と anchor.sample.json
    auditor = PaperAuditor(
        repo_root=repo_root,
        project_id="course-navi-syllabus",
        paper_id="sig-dbs-2026",
        target_dir="drafts",
        anchor_file="anchor.sample.json",
    )
    auditor.run_audit()
    info_anchor = [f for f in auditor.findings if f.category == "アンカー契約整合"]
    assert len(info_anchor) == 1
    assert "適合しています" in info_anchor[0].message

    # 2. 異常系: 不正なアンカーファイルを一時生成して検査
    bad_anchor_path = tmp_path / "bad_anchor.json"
    bad_anchor_path.write_text('{"invalid": true}', encoding="utf-8")

    auditor_bad = PaperAuditor(
        repo_root=repo_root,
        target_dir="sample_src",
        anchor_file=str(bad_anchor_path),
    )
    auditor_bad.run_audit()
    blocker_anchors = [f for f in auditor_bad.findings if f.category == "アンカー契約違反"]
    assert len(blocker_anchors) > 0
    assert any("SCHEMA_ERROR" in b.message for b in blocker_anchors)
