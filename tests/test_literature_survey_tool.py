"""tests/test_literature_survey_tool.py - 第1・2章向け学術文献調査・2段階ステージング MCP ツールの単体・統合テスト"""

from __future__ import annotations

import io
import json
from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer

from backend.engine.guards.rbac import RBACEnforcer, RBACPermissionError
from backend.mcp_hub.registry import ToolRegistry
from backend.mcp_hub.tools.bibtex_tool import parse_bib_entries
from backend.mcp_hub.tools.literature_survey_tool import (
    LiteratureSurveyTool,
    build_deterministic_citation_key,
    normalize_title_for_dedup,
)
from backend.mcp_hub.tools.novelty_tool import NoveltyTool, normalize_doi, strip_jats_xml


@pytest.fixture
def survey_workspace(tmp_path: Path) -> Path:
    """Zotero 互換の既存 bib/references.bib とキャッシュを備えた一時ワークスペース"""
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "context").mkdir(parents=True, exist_ok=True)
    bib_dir = tmp_path / "bib"
    bib_dir.mkdir(parents=True, exist_ok=True)

    existing_zotero_bib = """@article{ma_courseq_2021,
  title = {{CourseQ}: the impact of visual and interactive course recommendation in university environments},
  doi = {10.1186/s41039-021-00167-7},
  abstract = {This paper introduces CourseQ, an interactive course recommendation system for university environments.},
  journal = {Research and Practice in Technology Enhanced Learning},
  author = {Ma, Boxuan and Lu, Min and Taniguchi, Yuta and Konomi, Shin'ichi},
  year = {2021},
  file = {2021-Ma-RPTEL.pdf:files/24/2021-Ma-RPTEL.pdf:application/pdf}
}
"""
    (bib_dir / "references.bib").write_text(existing_zotero_bib, encoding="utf-8")
    return tmp_path


def test_normalize_doi_and_jats_stripping():
    """DOI 正規化と Crossref JATS XML タグ除去の検証"""
    assert normalize_doi("https://doi.org/10.1145/1571941.1572114") == "10.1145/1571941.1572114"
    assert normalize_doi("doi: 10.1037/0022-3514.79.6.995.") == "10.1037/0022-3514.79.6.995"
    assert normalize_doi("https://arxiv.org/abs/2403.03008") == ""

    raw_jats = "<jats:title>Abstract</jats:title><jats:p>Students face <jats:italic>choice overload</jats:italic> in courses.</jats:p>"
    assert strip_jats_xml(raw_jats) == "Abstract Students face choice overload in courses."


def test_deterministic_citation_key_generation():
    """Zotero 互換キー生成と衝突回避サフィックスの検証"""
    key1 = build_deterministic_citation_key(
        authors="Sheena S. Iyengar, Mark R. Lepper",
        title="When Choice is Demotivating: Can One Desire Too Much of a Good Thing?",
        year=2000,
    )
    assert key1 == "iyengar_when_2000"

    key_dup = build_deterministic_citation_key(
        authors="Sheena S. Iyengar, Mark R. Lepper",
        title="When Choice is Demotivating",
        year=2000,
        existing_keys={"iyengar_when_2000"},
    )
    assert key_dup == "iyengar_when_2000_1"


def test_crossref_parsing_and_cache_migration(survey_workspace: Path, monkeypatch):
    """NoveltyTool.fetch_crossref のパース・JATS除去・DOI列保存の検証"""
    novelty = NoveltyTool(workspace_root=survey_workspace)

    fake_crossref_payload = {
        "status": "ok",
        "message": {
            "items": [
                {
                    "DOI": "10.1145/1571941.1572114",
                    "title": ["Reciprocal rank fusion outperforms condorcet and individual rank learning methods"],
                    "author": [
                        {"given": "Gordon V.", "family": "Cormack"},
                        {"given": "Charles L A", "family": "Clarke"},
                    ],
                    "published-print": {"date-parts": [[2009, 7, 19]]},
                    "container-title": ["Proceedings of the 32nd international ACM SIGIR conference"],
                    "abstract": "<jats:p>Reciprocal Rank Fusion (RRF) combines rankings with k=60.</jats:p>",
                    "is-referenced-by-count": 850,
                    "page": "758-759",
                }
            ]
        },
    }

    class DummyResp:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self):
            return json.dumps(fake_crossref_payload).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: DummyResp())

    res = novelty.search_and_cache("reciprocal rank fusion", providers=["crossref"], limit=5)
    assert res["provider_stats"]["crossref"]["status"] == "ok"
    assert res["fetched_count"] == 1
    p0 = res["papers"][0]
    assert p0["doi"] == "10.1145/1571941.1572114"
    assert p0["year"] == 2009
    assert "k=60" in p0["abstract"]
    assert "<jats:" not in p0["abstract"]


def test_two_stage_staging_and_promotion_workflow(survey_workspace: Path, monkeypatch):
    """Stage 1 (candidates.bib) -> Stage 2 (references.bib) の完全ワークフロー・重複排除・ハルシネーション拒絶の検証"""
    novelty = NoveltyTool(workspace_root=survey_workspace)
    survey = LiteratureSurveyTool(workspace_root=survey_workspace, novelty_tool=novelty)

    # 外部ネットワーク通信を行わないようモック
    monkeypatch.setattr(survey, "fetch_official_doi_bibtex", lambda doi: None)
    monkeypatch.setattr(novelty, "fetch_work_by_doi", lambda doi: None)
    monkeypatch.setattr(novelty, "fetch_arxiv", lambda q, limit=3: ([], "offline"))

    # キャッシュに検証済み文献を2件投入 (1件は新規: Iyengar 2000, 1件は既存Zotero重複: CourseQ 2021)
    novelty.save_papers_to_cache([
        {
            "paper_id": "openalex_W2100001",
            "source": "openalex",
            "title": "When Choice is Demotivating: Can One Desire Too Much of a Good Thing?",
            "authors": "Sheena S. Iyengar, Mark R. Lepper",
            "year": 2000,
            "venue": "Journal of Personality and Social Psychology",
            "abstract": "Three studies in field and laboratory settings show choice overload leads to defensive satisficing.",
            "tldr": "Excessive choices reduce motivation and induce defensive decision making.",
            "citation_count": 4200,
            "url": "https://doi.org/10.1037/0022-3514.79.6.995",
            "doi": "10.1037/0022-3514.79.6.995",
        },
        {
            "paper_id": "openalex_W_DUP_MA",
            "source": "openalex",
            "title": "CourseQ: the impact of visual and interactive course recommendation in university environments",
            "authors": "Boxuan Ma, Min Lu",
            "year": 2021,
            "venue": "RPTEL",
            "abstract": "Duplicate of Zotero entry.",
            "tldr": "",
            "citation_count": 35,
            "url": "https://doi.org/10.1186/s41039-021-00167-7",
            "doi": "10.1186/s41039-021-00167-7",
        },
    ])

    # 1. 未実在・捏造IDのステージングは厳格に拒絶されること (Zero Citation Hallucination)
    bad_stage = survey.stage_candidate("hallucinated_paper_2099", target_chapter="ch1")
    assert bad_stage["staged"] is False
    assert bad_stage["status"] == "rejected_unverified"
    assert not (survey_workspace / "bib" / "candidates.bib").exists()

    # 2. 既に references.bib (Zotero) に存在する文献は重複ステージングせず既存キーを案内すること
    dup_stage = survey.stage_candidate("openalex_W_DUP_MA", target_chapter="ch2")
    assert dup_stage["staged"] is False
    assert dup_stage["status"] == "already_in_references"
    assert dup_stage["citation_key"] == "ma_courseq_2021"

    # 3. Stage 1: 新規検証済み文献を candidates.bib へステージング (references.bib は不変!)
    ref_before = (survey_workspace / "bib" / "references.bib").read_text(encoding="utf-8")
    stage_ok = survey.stage_candidate(
        identifier="openalex_W2100001",
        target_chapter="ch1",
        rationale="第1章1.1節の防衛的選択・選択過負荷の理論的根拠",
    )
    assert stage_ok["staged"] is True
    assert stage_ok["citation_key"] == "iyengar_when_2000"
    assert (survey_workspace / "bib" / "references.bib").read_text(encoding="utf-8") == ref_before

    # 4. ステージング一覧の確認
    listed = survey.list_candidates(target_chapter="ch1")
    assert listed["count"] == 1
    assert listed["candidates"][0]["citation_key"] == "iyengar_when_2000"
    assert listed["candidates"][0]["already_in_references"] is False

    # 5. Evidence Pack の生成 (昇格前は citable_now=False として区別されること)
    pack_before = survey.build_chapter_evidence_pack(chapter="all", include_staged=True)
    iyengar_ev = next(e for e in pack_before["evidence_pool"] if e["citation_key"] == "iyengar_when_2000")
    assert iyengar_ev["citable_now"] is False
    assert "choice overload" in iyengar_ev["verbatim_abstract"]

    # 6. Stage 2: Area Chair 承認による references.bib への昇格
    promo = survey.promote_candidates(["iyengar_when_2000"])
    assert promo["promoted"] == ["iyengar_when_2000"]
    ref_after = parse_bib_entries((survey_workspace / "bib" / "references.bib").read_text(encoding="utf-8"))
    assert "ma_courseq_2021" in ref_after  # 既存Zoteroエントリが完全保持されていること
    assert "iyengar_when_2000" in ref_after
    assert ref_after["iyengar_when_2000"]["year"] == "2000"

    # 昇格後は candidates.bib から除去され、Evidence Pack で citable_now=True になること
    assert survey.list_candidates()["count"] == 0
    pack_after = survey.build_chapter_evidence_pack(chapter="ch1", include_staged=False)
    assert any(e["citation_key"] == "iyengar_when_2000" and e["citable_now"] is True for e in pack_after["evidence_pool"])


def test_registry_and_rbac_two_stage_separation():
    """ToolRegistry 登録および RBAC による Stage 1 (Survey Specialist) / Stage 2 (Area Chair) 権限分離の検証"""
    repo_root = Path(__file__).resolve().parent.parent
    registry = ToolRegistry(workspace_root=repo_root)
    assert "literature_survey_tool" in registry.tools

    server = MCPServer("test-lit-mcp")
    registry.register_all_to_server(server)
    tool_names = {t.name for t in server._tool_manager.list_tools()}
    assert {
        "literature_search_for_chapters",
        "literature_resolve_bibtex",
        "literature_stage_candidate",
        "literature_list_candidates",
        "literature_promote_candidates",
        "literature_build_chapter_evidence_pack",
    }.issubset(tool_names)

    enforcer = RBACEnforcer(workspace_root=repo_root)
    # Survey Specialist: 検索・Stage 1ステージングは許可、Stage 2 (references.bib 昇格) は厳格拒絶
    assert enforcer.check_tool_permission("survey_specialist", "literature_search_for_chapters") is True
    assert enforcer.check_tool_permission("survey_specialist", "literature_stage_candidate") is True
    assert enforcer.check_tool_permission("survey_specialist", "literature_promote_candidates") is False
    with pytest.raises(RBACPermissionError):
        enforcer.validate_call("survey_specialist", "literature_promote_candidates", {"citation_keys": ["test"]})

    # Section Drafter: Evidence Pack 閲覧のみ許可、外部検索・ステージング・昇格は拒絶
    assert enforcer.check_tool_permission("section_drafter", "literature_build_chapter_evidence_pack") is True
    assert enforcer.check_tool_permission("section_drafter", "literature_stage_candidate") is False
    assert enforcer.check_tool_permission("section_drafter", "literature_promote_candidates") is False

    # Area Chair: Stage 2 昇格を含め全権限を保持
    assert enforcer.check_tool_permission("area_chair", "literature_promote_candidates") is True
