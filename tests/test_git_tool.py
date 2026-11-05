# tests/test_git_tool.py - FastMCP GitTool 単体・統合テスト
from __future__ import annotations

from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer

from services.mcp_hub.tools.git_tool import GitTool
from services.mcp_hub.registry import ToolRegistry


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def git_tool(repo_root: Path) -> GitTool:
    return GitTool(workspace_root=repo_root)


def test_git_tool_metadata(git_tool: GitTool):
    """GitTool のメタデータ検証"""
    assert git_tool.name == "git_tool"
    assert "course-navigator" in git_tool.description


def test_git_tool_registration(git_tool: GitTool):
    """MCPServer へのツール登録検証"""
    server = MCPServer(name="test-server")
    git_tool.register(server)

    registered_names = [t.name for t in server._tool_manager.list_tools()]
    assert "git_list_branches" in registered_names
    assert "git_inspect_diff" in registered_names
    assert "git_show_commit" in registered_names
    assert "git_inspect_file_at_commit" in registered_names
    assert "git_search_commits" in registered_names


def test_git_list_branches(git_tool: GitTool):
    """git_list_branches の実行結果検証"""
    server = MCPServer(name="test-server")
    git_tool.register(server)

    tool_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "git_list_branches")
    res = tool_fn()

    assert res["success"] is True
    assert "branches" in res
    assert len(res["branches"]) > 0
    branch_names = [b["name"] for b in res["branches"]]
    # 主要ブランチが含まれること
    assert any("kansai" in name or "main" in name for name in branch_names)


def test_git_inspect_diff_stat(git_tool: GitTool):
    """git_inspect_diff の stat_only 実行検証"""
    server = MCPServer(name="test-server")
    git_tool.register(server)

    tool_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "git_inspect_diff")
    # main と dev/ingestion-kansai の diff stat
    res = tool_fn(branch_a="main", branch_b="dev/ingestion-kansai", stat_only=True)

    assert res["success"] is True
    assert "output" in res
    assert len(res["output"]) > 0


def test_git_show_commit(git_tool: GitTool):
    """git_show_commit の実行検証"""
    server = MCPServer(name="test-server")
    git_tool.register(server)

    tool_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "git_show_commit")
    # 初期コミットまたは既知コミット
    res = tool_fn(commit_hash="HEAD", stat_only=True)

    assert res["success"] is True
    assert "commit" in res["output"].lower()


def test_git_search_commits(git_tool: GitTool):
    """git_search_commits の検索検証"""
    server = MCPServer(name="test-server")
    git_tool.register(server)

    tool_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "git_search_commits")
    res = tool_fn(query="ADR")

    assert res["success"] is True
    assert res["count"] > 0
    assert any("ADR" in c for c in res["commits"])


def test_tool_registry_includes_git_tool(repo_root: Path):
    """ToolRegistry に GitTool が組み込まれていることの検証"""
    registry = ToolRegistry(workspace_root=repo_root)
    assert "git_tool" in registry.tools
