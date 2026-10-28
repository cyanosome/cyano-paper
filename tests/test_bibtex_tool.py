# tests/test_bibtex_tool.py - BibTeXTool (Literature MCP) 単体テスト
from __future__ import annotations

from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.bibtex_tool import BibTeXTool, parse_bib_entries


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def bibtex_tool(tmp_path: Path) -> BibTeXTool:
    bib_dir = tmp_path / "bib"
    bib_dir.mkdir(parents=True, exist_ok=True)
    sample_bib = """@article{sample2026,
  author    = {情報 太郎 and 処理 花子},
  title     = {マルチエージェント協調による研究論文執筆支援の提案},
  journal   = {情報処理学会研究報告},
  volume    = {2026-DBS-184},
  number    = {1},
  pages     = {1--6},
  year      = {2026}
}

@inproceedings{vaswani2017attention,
  author    = {Ashish Vaswani and Noam Shazeer and Niki Parmar and Jakob Uszkoreit and Llion Jones and Aidan N Gomez and Łukasz Kaiser and Illia Polosukhin},
  title     = {Attention is All you Need},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {30},
  pages     = {5998--6008},
  year      = {2017}
}
"""
    (bib_dir / "references.bib").write_text(sample_bib, encoding="utf-8")
    return BibTeXTool(workspace_root=tmp_path)


def test_parse_bib_entries():
    """BibTeX 文字列のパーサーが正しくキーやフィールドを抽出できることの検証"""
    bib_text = """
    @article{test2026,
      author = {山田 太郎},
      title = {テスト論文タイトル},
      year = {2026}
    }
    """
    entries = parse_bib_entries(bib_text)
    assert "test2026" in entries
    assert entries["test2026"]["type"] == "article"
    assert entries["test2026"]["title"] == "テスト論文タイトル"
    assert entries["test2026"]["author"] == "山田 太郎"
    assert entries["test2026"]["year"] == "2026"


def test_list_and_search_citations(bibtex_tool: BibTeXTool):
    """登録文献の一覧取得および検索機能の検証"""
    server = MCPServer("test-bib")
    bibtex_tool.register(server)

    entries = bibtex_tool._load_entries()
    assert "sample2026" in entries
    assert "vaswani2017attention" in entries

    # 検索機能
    tool_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "bibtex_search_citations")
    results = tool_func(query="Attention")
    assert len(results) >= 1
    assert any(r["key"] == "vaswani2017attention" for r in results)


def test_get_citation_detail(bibtex_tool: BibTeXTool):
    """特定キーの書誌詳細取得の検証"""
    server = MCPServer("test-bib")
    bibtex_tool.register(server)

    get_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "bibtex_get_citation")

    # 正常系
    res_ok = get_func(citation_key="vaswani2017attention")
    assert res_ok["found"] is True
    assert res_ok["key"] == "vaswani2017attention"
    assert "Attention is All you Need" in res_ok["title"]

    # 異常系 (未登録キー)
    res_ng = get_func(citation_key="non_existent_key")
    assert res_ng["found"] is False
    assert "登録されていません" in res_ng["error"]


def test_validate_citations_in_text(bibtex_tool: BibTeXTool):
    """本文内引用キーの実在性検証 (ADR-0006) の検証"""
    server = MCPServer("test-bib")
    bibtex_tool.register(server)

    validate_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "bibtex_validate_citations_in_text")

    # 正常系
    clean_text = "提案手法の背景を述べる [@sample2026]．先行研究として [@vaswani2017attention] を参照する．"
    res_ok = validate_func(text=clean_text)
    assert res_ok["is_valid"] is True
    assert len(res_ok["missing_keys"]) == 0
    assert "sample2026" in res_ok["valid_keys"]

    # 異常系 (未定義キー混入)
    bad_text = "提案手法の背景を述べる [@sample2026]．未定義文献 [@hallucinated2026] を参照する．"
    res_ng = validate_func(text=bad_text)
    assert res_ng["is_valid"] is False
    assert "hallucinated2026" in res_ng["missing_keys"]
