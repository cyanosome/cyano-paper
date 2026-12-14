# tests/test_citation_governance.py - 2層 BibTeX ガバナンス & Verified-Only Mode 統合テスト
from __future__ import annotations

import shutil
from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer

from backend.engine.guards.rbac import ProtectedPathViolationError, RBACEnforcer
from backend.engine.audit.audit_citations_report import (
    generate_citation_audit_data,
    write_citation_audit_report,
)
from backend.engine.audit.audit_paper import PaperAuditor
from backend.engine.bridge.verify_citations import approve_keys
from backend.mcp_hub.tools.bibtex_tool import BibTeXTool, get_citation_mode, set_citation_mode
from backend.mcp_hub.tools.literature_survey_tool import LiteratureSurveyTool
from backend.mcp_hub.tools.novelty_tool import NoveltyTool
from backend.mcp_hub.tools.patch_tool import PatchTool


@pytest.fixture
def temp_bib_workspace(tmp_path: Path) -> Path:
    """2層 BibTeX テスト用の独立ワークスペースを構築する"""
    for d in ["bib", "config", "sample_src", "context", "templates/schemas", "data", "reports"]:
        (tmp_path / d).mkdir(parents=True, exist_ok=True)

    repo_root = Path(__file__).resolve().parent.parent
    # RBAC とアンカー資産のコピー
    shutil.copy(repo_root / "templates" / "schemas" / "anchor.schema.json", tmp_path / "templates" / "schemas" / "anchor.schema.json")
    shutil.copy(repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json", tmp_path / "context" / "anchor.sample.json")

    # target_conf.yaml
    (tmp_path / "config" / "target_conf.yaml").write_text(
        "format_constraints:\n  writing_phase: ideation\n  citation_mode: llm_assisted\n  max_pages: 6\n",
        encoding="utf-8",
    )

    # bib/references.bib (LLM 作業プール)
    (tmp_path / "bib" / "references.bib").write_text(
        """@article{verified_key_2025,
  author = {Yamada, Taro},
  title = {Verified Knowledge Graph Study},
  doi = {10.1000/verified},
  year = {2025}
}

@article{llm_only_2026,
  author = {Suzuki, Hanako},
  title = {LLM Extracted Unverified Paper},
  doi = {10.1000/unverified},
  year = {2026}
}

@article{mismatch_key_2024,
  author = {Sato, Ken},
  title = {LLM Modified Title},
  doi = {10.1000/llm-doi},
  year = {2024}
}

@article{unused_key_2023,
  author = {Tanaka, Jiro},
  title = {Unused Reference Paper},
  year = {2023}
}
""",
        encoding="utf-8",
    )

    # bib/verified_references.bib (人間検証済み SSOT)
    (tmp_path / "bib" / "verified_references.bib").write_text(
        """% Human verified references
@article{verified_key_2025,
  author = {Yamada, Taro},
  title = {Verified Knowledge Graph Study},
  doi = {10.1000/verified},
  year = {2025}
}

@article{mismatch_key_2024,
  author = {Sato, Ken},
  title = {Original Ground Truth Title},
  doi = {10.1000/true-doi},
  year = {2024}
}
""",
        encoding="utf-8",
    )

    # bib/candidates.bib
    (tmp_path / "bib" / "candidates.bib").write_text(
        """% bib/candidates.bib
@article{cand_2026,
  author = {Kato, Akira},
  title = {Candidate Paper},
  doi = {10.1000/cand},
  year = {2026}
}
""",
        encoding="utf-8",
    )

    # sample_src 原稿
    (tmp_path / "sample_src" / "01_introduction.md").write_text(
        "# 1. はじめに\n\n"
        "## 1.1 背景\n\n"
        "知識グラフによる構造化が有効である [@verified_key_2025]．\n"
        "また，最新の探索手法 [@llm_only_2026] も提案されている．\n"
        "なお @fig:arch および [@fig:ignore_crossref] は図表参照である．\n",
        encoding="utf-8",
    )
    (tmp_path / "sample_src" / "02_related_work.md").write_text(
        "# 2. 関連研究\n\n"
        "不一致文献 [@mismatch_key_2024] および架空文献 [@ghost_hallucination_2099] をテストする．\n",
        encoding="utf-8",
    )

    return tmp_path


def test_verified_references_bib_protected_by_rbac(temp_bib_workspace: Path):
    """全ロールが bib/verified_references.bib へ書き込めないこと（ProtectedPathViolationError）"""
    repo_root = Path(__file__).resolve().parent.parent
    enforcer = RBACEnforcer(matrix_path=repo_root / ".agents" / "rbac_matrix.yaml", workspace_root=repo_root)

    for role in ["survey_specialist", "section_drafter", "peer_reviewer", "area_chair"]:
        with pytest.raises(ProtectedPathViolationError):
            enforcer.check_path_permission(role, "bib/verified_references.bib", is_write=True)
        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_call(role, "patch_apply_search_replace", {"file_path": "bib/verified_references.bib"})

    # PatchTool 単体からも直接書き込みが拒絶されること
    patch_tool = PatchTool(workspace_root=temp_bib_workspace)
    res = patch_tool.apply_patch("bib/verified_references.bib", "Human verified", "Hacked")
    assert res["applied"] is False
    assert "禁止" in res["error"]


def test_rbac_denies_set_citation_mode_for_subagents():
    """サブエージェントが勝手に citation_mode を変更できないこと"""
    repo_root = Path(__file__).resolve().parent.parent
    enforcer = RBACEnforcer(matrix_path=repo_root / ".agents" / "rbac_matrix.yaml", workspace_root=repo_root)

    assert enforcer.check_tool_permission("area_chair", "bibtex_set_citation_mode") is True
    for sub_role in ["survey_specialist", "section_drafter", "peer_reviewer"]:
        assert enforcer.check_tool_permission(sub_role, "bibtex_set_citation_mode") is False
        assert enforcer.check_tool_permission(sub_role, "bibtex_get_citation_mode") is True
        assert enforcer.check_tool_permission(sub_role, "bibtex_generate_citation_report") is True


def test_citation_mode_switching_and_bibtex_isolation(temp_bib_workspace: Path):
    """citation_mode 切替により BibTeXTool の参照範囲が verified_references.bib のみに限定されること"""
    bib_tool = BibTeXTool(workspace_root=temp_bib_workspace)
    server = MCPServer("test-gov")
    bib_tool.register(server)

    tools = {t.name: t.fn for t in server._tool_manager.list_tools()}

    # 1. デフォルト: llm_assisted
    mode_info = tools["bibtex_get_citation_mode"]()
    assert mode_info["citation_mode"] == "llm_assisted"
    assert mode_info["is_verified_only"] is False
    keys_llm = {item["key"] for item in tools["bibtex_list_citations"]()}
    assert "llm_only_2026" in keys_llm
    assert "verified_key_2025" in keys_llm

    # 2. verified_only に切り替え
    set_res = tools["bibtex_set_citation_mode"](mode="verified_only")
    assert set_res["success"] is True
    assert set_res["citation_mode"] == "verified_only"

    keys_ver = {item["key"] for item in tools["bibtex_list_citations"]()}
    assert "verified_key_2025" in keys_ver
    assert "llm_only_2026" not in keys_ver  # 未検証 LLM 引用は除外される

    # get_citation でも未検証キーは found=False
    get_unver = tools["bibtex_get_citation"](citation_key="llm_only_2026")
    assert get_unver["found"] is False

    # validate_citations_in_text でも未検証キーが missing_keys として検知される
    val_res = tools["bibtex_validate_citations_in_text"](text="テスト [@verified_key_2025] と [@llm_only_2026]。")
    assert val_res["is_valid"] is False
    assert val_res["missing_keys"] == ["llm_only_2026"]
    assert val_res["valid_keys"] == ["verified_key_2025"]


def test_literature_promote_blocked_in_verified_only_mode(temp_bib_workspace: Path):
    """verified_only モード時は AI による文献昇格がブロックされること"""
    set_citation_mode(temp_bib_workspace, "verified_only")
    novelty_tool = NoveltyTool(workspace_root=temp_bib_workspace)
    lit_tool = LiteratureSurveyTool(workspace_root=temp_bib_workspace, novelty_tool=novelty_tool)

    res = lit_tool.promote_candidates(["cand_2026"])
    assert res["promoted"] == []
    assert "Verified-Only" in res["error"]


def test_audit_citations_report_generation(temp_bib_workspace: Path):
    """引用論文ごとの文脈・検証ステータス監査レポート生成の検証"""
    out_file, data = write_citation_audit_report(
        workspace_root=temp_bib_workspace,
        target_dir="sample_src",
        output_path="reports/citation_audit_report.md",
    )
    assert out_file.exists()

    s = data["summary"]
    assert s["total_used_keys"] == 4
    assert s["verified_count"] == 1
    assert s["unverified_llm_count"] == 1
    assert s["mismatch_count"] == 1
    assert s["missing_count"] == 1
    assert s["unused_count"] == 1  # unused_key_2023

    by_key = {e["key"]: e for e in data["used_entries"]}
    assert by_key["verified_key_2025"]["status"] == "VERIFIED"
    assert by_key["llm_only_2026"]["status"] == "UNVERIFIED_LLM"
    assert by_key["llm_only_2026"]["occurrences"][0]["section_heading"] == "## 1.1 背景"
    assert "最新の探索手法" in by_key["llm_only_2026"]["occurrences"][0]["context_snippet"]
    assert by_key["mismatch_key_2024"]["status"] == "METADATA_MISMATCH"
    assert by_key["ghost_hallucination_2099"]["status"] == "MISSING"
    assert "fig:ignore_crossref" not in by_key

    md = out_file.read_text(encoding="utf-8")
    assert "[UNVERIFIED_LLM] `llm_only_2026`" in md
    assert "未使用文献" in md or "Unused References" in md
    assert "unused_key_2023" in md


def test_verify_citations_cli_approve(temp_bib_workspace: Path):
    """人間専管 CLI (approve_keys) による安全昇格と重複スキップの検証"""
    approved, already, not_found = approve_keys(
        temp_bib_workspace,
        ["llm_only_2026", "verified_key_2025", "nonexistent_key"],
    )
    assert approved == ["llm_only_2026"]
    assert already == ["verified_key_2025"]
    assert not_found == ["nonexistent_key"]

    ver_text = (temp_bib_workspace / "bib" / "verified_references.bib").read_text(encoding="utf-8")
    assert "llm_only_2026" in ver_text
    assert "verified_by: human" in ver_text

    # 昇格後はレポート上でも VERIFIED になること
    data = generate_citation_audit_data(temp_bib_workspace, target_dir="sample_src")
    by_key = {e["key"]: e for e in data["used_entries"]}
    assert by_key["llm_only_2026"]["status"] == "VERIFIED"


def test_audit_paper_blocks_unverified_in_verified_only_mode(temp_bib_workspace: Path):
    """audit_paper が verified_only 時に未承認引用を BLOCKER とし、承認後に解消されること"""
    # verified_only に切替
    set_citation_mode(temp_bib_workspace, "verified_only")

    # テスト用のシンプル原稿（01_introduction のみで検証）
    (temp_bib_workspace / "sample_src" / "02_related_work.md").write_text("# 2. 関連研究\n\n記述のみ。\n", encoding="utf-8")

    auditor1 = PaperAuditor(repo_root=temp_bib_workspace, target_dir="sample_src")
    auditor1.load_bibliography()
    ch1 = next(c for c in auditor1.chapters if c.file_name == "01_introduction.md")
    auditor1.audit_chapter_file(ch1)
    auditor1.audit_citations()

    blockers1 = [f for f in auditor1.findings if f.severity == "BLOCKER"]
    assert any("llm_only_2026" in f.message and "verified_references.bib" in f.message for f in blockers1)

    # 人間が承認昇格させる
    approve_keys(temp_bib_workspace, ["llm_only_2026"])

    auditor2 = PaperAuditor(repo_root=temp_bib_workspace, target_dir="sample_src")
    auditor2.load_bibliography()
    ch1_after = next(c for c in auditor2.chapters if c.file_name == "01_introduction.md")
    auditor2.audit_chapter_file(ch1_after)
    auditor2.audit_citations()

    blockers2 = [f for f in auditor2.findings if f.severity == "BLOCKER"]
    assert len(blockers2) == 0
