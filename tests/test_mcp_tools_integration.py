# tests/test_mcp_tools_integration.py - 全 FastMCP ツール群の統合マウント検証
from __future__ import annotations

from pathlib import Path
import pytest
from services.mcp_hub.config import MCPServerSettings
from services.mcp_hub.registry import ToolRegistry
from services.mcp_hub.server import create_mcp_server


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def test_mcp_all_tools_mounted(repo_root: Path):
    """MCPServer に 4大ツールおよびシステム情報ツールがすべてマウントされることの検証"""
    settings = MCPServerSettings(server_name="integrated-hub", workspace_root=repo_root)
    registry = ToolRegistry(workspace_root=repo_root)
    server, reg = create_mcp_server(settings, registry)

    tool_names = [t.name for t in server._tool_manager.list_tools()]

    # 期待される全ツール関数の存在検証
    expected_tools = [
        "system_info",
        "bibtex_list_citations",
        "bibtex_get_citation",
        "bibtex_validate_citations_in_text",
        "bibtex_search_citations",
        "metrics_query_readonly",
        "metrics_get_experiment_summary",
        "metrics_verify_claim_value",
        "pandoc_inspect_draft",
        "pandoc_check_page_budget",
        "pandoc_build_draft",
        "patch_preview",
        "patch_apply_search_replace",
        "patch_rollback_last",
        "anchor_validate_draft",
        "anchor_generate_scaffold",
        "anchor_extract_from_proposal",
        "anchor_commit_immutable",
    ]

    for tool_name in expected_tools:
        assert tool_name in tool_names, f"ツール '{tool_name}' が MCPServer に登録されていません。"

    assert len(tool_names) >= len(expected_tools)
