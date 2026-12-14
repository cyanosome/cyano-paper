# tests/test_anchor_tool.py - FastMCP AnchorTool 単体テスト
from __future__ import annotations

import json
import tempfile
from pathlib import Path
import pytest

from backend.mcp_hub.tools.anchor_tool import AnchorTool
from backend.mcp_hub.registry import ToolRegistry
from backend.engine.guards.validate_anchor import validate_anchor_data


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def anchor_tool(repo_root: Path) -> AnchorTool:
    return AnchorTool(workspace_root=repo_root)


def test_anchor_tool_metadata(anchor_tool: AnchorTool):
    """AnchorTool の基本メタデータ検証"""
    assert anchor_tool.name == "anchor_tool"
    assert "anchor.json" in anchor_tool.description


def test_generate_scaffold_validity(anchor_tool: AnchorTool):
    """generate_scaffold で生成されたデータがスキーマ検証を一発でパスすることの検証"""
    scaffold = anchor_tool.generate_scaffold(
        title_ja="マルチエージェント協調探索の提案と実証",
        title_en="Multi-Agent Cooperative Exploration",
        target_venue="情報処理学会 DBS",
        page_limit=6,
    )
    is_valid, errors = validate_anchor_data(scaffold, anchor_tool._load_schema())
    assert is_valid is True, f"Scaffold がスキーマ不適合です: {errors}"
    assert scaffold["paper_metadata"]["title_ja"] == "マルチエージェント協調探索の提案と実証"
    assert scaffold["paper_metadata"]["page_limit"] == 6
    assert len(scaffold["contributions"]) >= 2
    assert len(scaffold["global_notation_table"]) >= 1


def test_validate_anchor_valid_and_invalid(anchor_tool: AnchorTool, repo_root: Path):
    """validate_anchor による正当および不正なデータの識別検証"""
    # 1. 既存の sample_anchor を検証
    sample_path = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    sample_text = sample_path.read_text(encoding="utf-8")
    is_valid, errors, data = anchor_tool.validate_anchor(sample_text)
    assert is_valid is True
    assert len(errors) == 0
    assert data is not None

    # 2. 必須フィールド欠落
    invalid_data = {"$schema": "./schema/anchor.schema.json", "contributions": []}
    is_valid, errors, _ = anchor_tool.validate_anchor(invalid_data)
    assert is_valid is False
    assert len(errors) > 0

    # 3. 不正なJSON文字列
    is_valid, errors, _ = anchor_tool.validate_anchor("{invalid_json: true")
    assert is_valid is False
    assert any("JSON_PARSE_ERROR" in e for e in errors)


def test_repair_anchor_fixes_imperfections(anchor_tool: AnchorTool):
    """repair_anchor が連番不備、余剰キー、記号重複、短文を自動修復することの検証"""
    imperfect = {
        "$schema": "./schema/anchor.schema.json",
        "unexpected_top_key": "should_be_stripped",
        "paper_metadata": {
            "title_ja": "短い",  # 5文字未満
            "title_en": "Abc",    # 5文字未満
            "target_venue": "IPSJ",
            "target_deadline": "2026-11-13",
            "page_limit": 6,
            "authors": [],        # 空リスト
            "keywords_ja": ["単一"],  # 2件未満
            "keywords_en": ["Single"],
            "structured_abstract": {
                "background": "短い背景",  # 20文字未満
                "problem": "短い課題",
                "proposed_approach": "短い提案",
                "key_results": "短い結果",
                "conclusion": "短",
                "extra_abstract_key": "disallowed",
            },
        },
        "contributions": [
            {
                "id": "C1",
                "title": "貢献 1",
                "claim_ja": "短い主張",  # 15文字未満
                "claim_en": "Short",
                "target_section_method": "3.1",
                "target_section_eval": "5.2",
                "expected_metric": "metric_1",
            },
            {
                "id": "C3",  # 連番飛び (C1 -> C3)
                "title": "貢献 3",
                "claim_ja": "短い主張その2",
                "claim_en": "Short claim 2",
                "target_section_method": "3.4",
                "target_section_eval": "5.3",
                "expected_metric": "metric_2",
            },
        ],
        "global_notation_table": [
            {
                "symbol": "$X$",
                "latex_cmd": "X",
                "definition": "集合X",
                "type_or_domain": "Set",
                "first_introduced_section": "3.1",
            },
            {
                "symbol": "$X$",  # 記号重複
                "latex_cmd": "X",  # コマンド重複
                "definition": "重複したX",
                "type_or_domain": "Set",
                "first_introduced_section": "3.2",
            },
        ],
    }

    repaired = anchor_tool.repair_anchor(imperfect)
    is_valid, errors = validate_anchor_data(repaired, anchor_tool._load_schema())
    assert is_valid is True, f"自動修復後もスキーマ不適合です: {errors}"
    assert "unexpected_top_key" not in repaired
    assert len(repaired["paper_metadata"]["title_ja"]) >= 5
    assert len(repaired["paper_metadata"]["authors"]) >= 1
    assert len(repaired["paper_metadata"]["keywords_ja"]) >= 2
    assert len(repaired["contributions"]) == 2
    assert repaired["contributions"][0]["id"] == "C1"
    assert repaired["contributions"][1]["id"] == "C2"  # C3 -> C2 へ連番修復
    # 記号重複の自動リネーム確認
    notations = repaired["global_notation_table"]
    assert notations[0]["symbol"] != notations[1]["symbol"]
    assert notations[0]["latex_cmd"] != notations[1]["latex_cmd"]


def test_extract_from_proposal(anchor_tool: AnchorTool, repo_root: Path):
    """context/research_context.md からの企画書抽出機能の検証"""
    prop_path = repo_root / "projects" / "course-navi-syllabus" / "shared" / "context" / "research_context.md"
    prop_text = prop_path.read_text(encoding="utf-8")

    extracted = anchor_tool.extract_from_proposal(prop_text, auto_repair=True)
    is_valid, errors = validate_anchor_data(extracted, anchor_tool._load_schema())
    assert is_valid is True, f"抽出されたアンカーがスキーマ不適合です: {errors}"

    meta = extracted["paper_metadata"]
    assert any(w in meta["title_ja"] for w in ["カリキュラム", "知識グラフ", "コースナビゲーション", "履修"])
    assert "情報処理学会" in meta["target_venue"]
    assert meta["target_deadline"] == "2026-11-13"
    assert len(meta["authors"]) >= 1
    assert len(meta["keywords_ja"]) >= 1

    # 要旨5要素または要旨テキストの抽出確認
    abstract = meta["structured_abstract"]
    assert len(abstract["background"]) >= 10
    assert len(abstract["conclusion"]) >= 5

    # 貢献3点
    contribs = extracted["contributions"]
    assert len(contribs) == 3
    assert contribs[0]["id"] == "C1"
    assert contribs[1]["id"] == "C2"
    assert contribs[2]["id"] == "C3"


def test_commit_immutable_anchor_safety(anchor_tool: AnchorTool, repo_root: Path):
    """commit_immutable_anchor のアトミック保存、上書き防止、src/ 保護検証"""
    scaffold = anchor_tool.generate_scaffold()

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        # 1. ワークスペース内の一時ファイルへの正常保存
        rel_target = repo_root / "dist" / "temp_test_anchor.json"
        try:
            if rel_target.exists():
                rel_target.unlink()

            res = anchor_tool.commit_immutable_anchor(
                anchor_data=scaffold,
                target_file=str(rel_target),
                overwrite=False,
            )
            assert res["success"] is True
            assert rel_target.exists()

            # 2. 上書き防止 (overwrite=False のとき FileExistsError)
            with pytest.raises(FileExistsError):
                anchor_tool.commit_immutable_anchor(
                    anchor_data=scaffold,
                    target_file=str(rel_target),
                    overwrite=False,
                )

            # 3. 上書き許可 (overwrite=True)
            res2 = anchor_tool.commit_immutable_anchor(
                anchor_data=scaffold,
                target_file=str(rel_target),
                overwrite=True,
            )
            assert res2["success"] is True

        finally:
            if rel_target.exists():
                rel_target.unlink()

    # 4. src/ 配下への書き込み遮断 (セキュリティ保護)
    src_target = repo_root / "src" / "anchor.json"
    with pytest.raises(PermissionError) as exc_info:
        anchor_tool.commit_immutable_anchor(
            anchor_data=scaffold,
            target_file=str(src_target),
            overwrite=True,
        )
    assert "[SECURITY_VIOLATION]" in str(exc_info.value)


def test_commit_immutable_anchor_locks_structured_abstract(anchor_tool: AnchorTool, repo_root: Path):
    """既存アンカーの上書き時に structured_abstract の変更のみが物理拒絶されること"""
    scaffold = anchor_tool.generate_scaffold()
    rel_target = repo_root / "dist" / "temp_abstract_lock_anchor.json"
    try:
        if rel_target.exists():
            rel_target.unlink()

        res_init = anchor_tool.commit_immutable_anchor(
            anchor_data=scaffold,
            target_file=str(rel_target),
            overwrite=False,
        )
        assert res_init["success"] is True

        # 1. structured_abstract の変更は overwrite=True でも拒絶される
        modified_abs = json.loads(json.dumps(scaffold))
        modified_abs["paper_metadata"]["structured_abstract"]["background"] = (
            "これは強制的に書き換えられた背景テキストであり拒絶されるべきである。"
        )
        res_rejected = anchor_tool.commit_immutable_anchor(
            anchor_data=modified_abs,
            target_file=str(rel_target),
            overwrite=True,
        )
        assert res_rejected["success"] is False
        assert any("ABSTRACT_LOCKED" in e for e in res_rejected["errors"])
        persisted = json.loads(rel_target.read_text(encoding="utf-8"))
        assert persisted["paper_metadata"]["structured_abstract"] == scaffold["paper_metadata"]["structured_abstract"]

        # 2. structured_abstract を保持したまま contributions 等を更新する場合は許可される
        modified_contrib = json.loads(json.dumps(scaffold))
        modified_contrib["contributions"][0]["target_section_method"] = "3.1, 3.2"
        res_ok = anchor_tool.commit_immutable_anchor(
            anchor_data=modified_contrib,
            target_file=str(rel_target),
            overwrite=True,
        )
        assert res_ok["success"] is True
    finally:
        if rel_target.exists():
            rel_target.unlink()
