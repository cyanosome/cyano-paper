# tests/test_pandoc_tool.py - PandocTool (Build MCP) 単体テスト
from __future__ import annotations

from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer
from backend.mcp_hub.tools.pandoc_tool import PandocTool


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def pandoc_tool(repo_root: Path) -> PandocTool:
    return PandocTool(workspace_root=repo_root)


def test_inspect_draft(pandoc_tool: PandocTool):
    """LaTeX / PDF 生成物の検査機能の検証"""
    server = MCPServer("test-pandoc")
    pandoc_tool.register(server)

    inspect_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_inspect_draft")

    res = inspect_func(target="sample", format="pdf")
    assert res["target"] == "sample"
    assert res["filename"] == "sample_draft.pdf"
    assert "pdf" in res["artifacts"]
    assert "tex" in res["artifacts"]
    assert "docx" not in res["artifacts"]
    if res["exists"]:
        assert res["size_kb"] >= 0


def test_check_page_budget(pandoc_tool: PandocTool):
    """原稿の文字数・図表数から 6P ページ数バジェットを判定する機能の検証"""
    server = MCPServer("test-pandoc")
    pandoc_tool.register(server)

    budget_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_check_page_budget")

    # sample_src のバジェット検査
    res = budget_func(target_dir="sample_src")
    assert res["success"] is True
    assert res["target_dir"] == "sample_src"
    assert res["total_chars"] > 5000
    assert res["estimated_pages"] > 0
    assert res["page_limit"] == 6.0
    assert res["status"] in ["適正 (ON_TRACK)", "不足 (UNDER_BUDGET)", "超過 (OVER_BUDGET)"]
    assert len(res["chapters"]) >= 7


def test_build_draft_latex(pandoc_tool: PandocTool):
    """LaTeX Migration パイプラインによる sample_draft の生成・通知検証"""
    server = MCPServer("test-pandoc")
    pandoc_tool.register(server)

    build_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_build_draft")
    res = build_func(target="sample")

    assert res["target"] == "sample"
    tex_path = Path(res["tex_path"])
    assert tex_path.name == "main.tex"
    assert tex_path.exists()
    assert (tex_path.parent / "sections").is_dir()
    assert r"\input{sections/" in tex_path.read_text(encoding="utf-8")

    # Docker / TeX Live の有無に応じた判定
    if res.get("docker_active"):
        assert res["success"] is True
        assert res["pdf_path"] is not None
        assert Path(res["pdf_path"]).exists()
    else:
        # Docker 停止時の Fail-Fast 通知検証
        assert res["success"] is False
        assert "Docker Desktop" in res["message"]


def test_pdf_contains_references(pandoc_tool: PandocTool):
    """生成された PDF 内に参考文献（bibエントリー）が記載されていることを検証"""
    import pymupdf

    pdf_path = pandoc_tool.dist_dir / "paper_draft.pdf"
    if not pdf_path.exists():
        pytest.skip("paper_draft.pdf が未生成のためスキップ")

    doc = pymupdf.open(str(pdf_path))
    full_text = "\n".join([page.get_text() for page in doc])

    assert "参考文献" in full_text
    # 少なくとも [1] や主要な引用キー・著者名が含まれること
    assert "[1]" in full_text
    assert "[2]" in full_text

def test_pdf_no_duplicate_heading_numbers(pandoc_tool: PandocTool):
    """生成された PDF 内に見出し番号の重複（例: 1.1 1.1）が存在しないことを検証"""
    import pymupdf
    import re

    pdf_path = pandoc_tool.dist_dir / "paper_draft.pdf"
    if not pdf_path.exists():
        pytest.skip("paper_draft.pdf が未生成のためスキップ")

    doc = pymupdf.open(str(pdf_path))
    full_text = "\n".join([page.get_text() for page in doc])

    # "1.1 1.1" や "6.2 6.2" や "5.4.1 5.4.1" などの連続重複パターンを検知
    dup_pattern = re.compile(r'(\b\d+(\.\d+)+\b)\s+\1\b')
    matches = dup_pattern.findall(full_text)
    assert len(matches) == 0, f"章番号の重複が検出されました: {matches}"

def test_pdf_figure_dimensions_within_page_bounds(pandoc_tool: PandocTool):
    """生成された PDF 内のすべての画像が用紙幅・マージン内に収まっており、はみ出していないことを検証"""
    import pymupdf

    pdf_path = pandoc_tool.dist_dir / "paper_draft.pdf"
    if not pdf_path.exists():
        pytest.skip("paper_draft.pdf が未生成のためスキップ")

    doc = pymupdf.open(str(pdf_path))
    overflows = []
    for pno, page in enumerate(doc):
        page_width = page.rect.width
        for img in page.get_images():
            xref = img[0]
            for rect in page.get_image_rects(xref):
                # 用紙右端（マージン許容 25pt）を超過しているか検査
                if rect.x1 > page_width - 25.0:
                    overflows.append(
                        f"Page {pno + 1}: img xref={xref}, rect={rect}, page_width={page_width}"
                    )

    assert len(overflows) == 0, f"画像が用紙境界をはみ出しています: {overflows}"


def test_shell_scripts_use_lf_line_endings(repo_root: Path):
    """Docker / Linux で実行されるシェルスクリプトが LF 改行であることを検証"""
    sh_files = [
        repo_root / "infra" / "docker" / "pandoc" / "entrypoint.sh",
        *(repo_root / "scripts").rglob("*.sh"),
    ]
    for sh_path in sh_files:
        assert sh_path.exists(), f"対象スクリプトが見つかりません: {sh_path}"
        raw = sh_path.read_bytes()
        assert b"\r" not in raw, f"{sh_path.relative_to(repo_root)} に CR(\\r) が含まれています"
        assert raw.startswith(b"#!/"), f"{sh_path.relative_to(repo_root)} のシバン行が不正です"

    gitattributes = repo_root / ".gitattributes"
    assert gitattributes.exists()
    assert "*.sh text eol=lf" in gitattributes.read_text(encoding="utf-8")

