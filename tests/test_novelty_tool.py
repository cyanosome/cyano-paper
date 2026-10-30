"""tests/test_novelty_tool.py - 学術文献メタ検証＆人間向け読書トリアージツールの単体・統合テスト"""

from __future__ import annotations

import json
from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer

from services.mcp_hub.tools.novelty_tool import NoveltyTool


@pytest.fixture
def temp_workspace(tmp_path: Path) -> Path:
    """テスト用の一時ワークスペースを作成"""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    context_dir = tmp_path / "context"
    context_dir.mkdir(parents=True, exist_ok=True)
    
    # 簡易 anchor.json の作成
    anchor_json = {
        "paper_metadata": {
            "title_ja": "カリキュラム構造把握のための公開シラバス知識グラフと大規模言語モデルによる履修探索システム"
        },
        "contributions": [
            {
                "id": "C1",
                "title": "履修系統図データに対するグラフ×ベクトルハイブリッド検索の技術的優位性の実証"
            },
            {
                "id": "C2",
                "title": "プロトタイプ試用とインタビュー調査に基づく履修探索支援システムの質的有効性の実証"
            }
        ]
    }
    (context_dir / "anchor.json").write_text(json.dumps(anchor_json, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_database_initialization(temp_workspace: Path):
    """SQLite データベースとテーブルが自動生成されることの検証"""
    tool = NoveltyTool(workspace_root=temp_workspace)
    assert tool.db_path.exists()
    
    # スキーマ確認
    import sqlite3
    with sqlite3.connect(tool.db_path) as conn:
        cursor = conn.cursor()
        tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        assert "papers" in tables
        assert "evaluations" in tables


def test_save_and_evaluate_papers(temp_workspace: Path):
    """論文メタデータの保存と4軸差分抽出・脅威度スコアリングの検証"""
    tool = NoveltyTool(workspace_root=temp_workspace)
    
    # モック論文データ（高脅威の先行研究 vs 無関係な先行研究）
    mock_papers = [
        {
            "paper_id": "mock_threat_1",
            "source": "semantic_scholar",
            "title": "A Curriculum Knowledge Graph for Prerequisite-aware Course Recommendation using Graph RAG and Student Interviews",
            "authors": "Alice Smith, Bob Jones",
            "year": 2024,
            "venue": "EDM 2024",
            "abstract": "We construct a prerequisite DAG from university syllabi and apply a hybrid graph vector retrieval model with LLM dialogue. We conduct qualitative student interviews.",
            "tldr": "Prerequisite DAG and hybrid vector retrieval for course exploration with student interviews.",
            "citation_count": 15,
            "url": "https://example.com/p1",
        },
        {
            "paper_id": "mock_baseline_1",
            "source": "arxiv",
            "title": "Course Recommendation via Collaborative Filtering on Historical Grades",
            "authors": "Charlie Brown",
            "year": 2022,
            "venue": "LAK 2022",
            "abstract": "We recommend courses using matrix factorization on student grade logs. Offline recall is evaluated.",
            "tldr": "Matrix factorization for course recommendation without syllabus text.",
            "citation_count": 42,
            "url": "https://example.com/p2",
        }
    ]
    
    saved = tool.save_papers_to_cache(mock_papers)
    assert saved == 2
    
    # 評価実行
    eval_list = tool.evaluate_all_cached_papers()
    assert len(eval_list) == 2
    
    # 脅威論文 (mock_threat_1) の判定確認
    threat_paper = next(p for p in eval_list if p["paper_id"] == "mock_threat_1")
    assert threat_paper["threat_score"] >= 0.70
    assert threat_paper["tier"] == "tier_1_threat"
    assert "Graph" in threat_paper["axis_data_modality"]
    assert "Hybrid" in threat_paper["axis_retrieval_arch"]
    assert "Interview" in threat_paper["axis_evaluation"]
    assert len(threat_paper["reading_checklist"]) >= 1
    
    # ベースライン論文 (mock_baseline_1) の判定確認
    baseline_paper = next(p for p in eval_list if p["paper_id"] == "mock_baseline_1")
    assert baseline_paper["threat_score"] < 0.70
    assert baseline_paper["tier"] in ["tier_2_baseline", "tier_3_foundation"]


def test_generate_triage_report(temp_workspace: Path):
    """reading_triage_matrix.md が正しい構造で生成されることの検証"""
    tool = NoveltyTool(workspace_root=temp_workspace)
    
    # サンプルデータの保存
    tool.save_papers_to_cache([
        {
            "paper_id": "s2_test_1",
            "source": "semantic_scholar",
            "title": "Prerequisite Graph Course Retrieval",
            "authors": "Dr. Researcher",
            "year": 2023,
            "venue": "IEEE TLT",
            "abstract": "Knowledge graph syllabus prerequisite hybrid vector student interview.",
            "tldr": "Hybrid graph vector retrieval.",
            "citation_count": 5,
            "url": "https://example.com/test",
        }
    ])
    
    report_path = temp_workspace / "reports" / "reading_triage_matrix.md"
    out = tool.generate_triage_report(report_path)
    assert out.exists()
    
    content = out.read_text(encoding="utf-8")
    assert "# 先行研究客観的トリアージ＆精読チェックリスト" in content
    assert "Tier 1" in content
    assert "精読チェックリスト" in content
    assert "4軸差分比較マトリクス" in content


def test_mcp_registration(temp_workspace: Path):
    """MCPServer へのツール登録検証"""
    tool = NoveltyTool(workspace_root=temp_workspace)
    server = MCPServer("test-novelty-server")
    tool.register(server)
    
    tools = [t.name for t in server._tool_manager.list_tools()]
    assert "novelty_search_candidates" in tools
    assert "novelty_assess_threats" in tools
    assert "novelty_generate_triage_report" in tools


def test_circuit_breaker_and_provider_stats(temp_workspace: Path, monkeypatch):
    """S2 429 レート制限検知、Circuit Breaker、および統計情報の検証"""
    tool = NoveltyTool(workspace_root=temp_workspace)
    assert tool.get_total_cached_count() == 0

    # 429 発生をシミュレート
    import urllib.error
    def mock_urlopen_429(*args, **kwargs):
        raise urllib.error.HTTPError("http://example.com", 429, "Too Many Requests", {}, None)

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen_429)

    papers, status = tool.fetch_semantic_scholar("test query")
    assert status == "rate_limited_429"
    assert papers == []
    assert tool.s2_rate_limited is True

    # 2回目の呼び出しで Circuit Breaker により通信せず即座にスキップされること
    papers2, status2 = tool.fetch_semantic_scholar("another query")
    assert status2 == "rate_limited_skipped"
    assert papers2 == []

    # search_and_cache のプロバイダ統計情報検証
    res = tool.search_and_cache("test query", providers=["semantic_scholar"])
    assert res["provider_stats"]["semantic_scholar"]["status"] == "rate_limited_skipped"
    assert res["cached_total"] == 0

