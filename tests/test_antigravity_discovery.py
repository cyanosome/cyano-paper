# tests/test_antigravity_discovery.py
"""Antigravity ネイティブ プラグイン・Agent・MCP 認識の自動テスト"""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from cli.setup.check_antigravity import EXPECTED_AGENTS, EXPECTED_TOOLS, check_ls_health, check_mcp_states, check_plugins_and_agents

ROOT = Path(__file__).resolve().parent.parent


def test_plugin_manifest_structure():
    """ワークスペース公式プラグインのマニフェスト構造が Antigravity 仕様を満たしているか"""
    plugin_json = ROOT / ".agents" / "plugins" / "cyano-paper" / "plugin.json"
    assert plugin_json.exists(), "plugin.json が存在しません"

    data = json.loads(plugin_json.read_text(encoding="utf-8"))
    assert data.get("name") == "cyano-paper"
    assert "displayName" in data
    assert "description" in data
    assert "suggestedPrompts" in data
    assert len(data["suggestedPrompts"]) == 3


def test_plugin_mcp_config():
    """プラグイン内の mcp_config.json が Streamable HTTP エンドポイントを正しく指しているか"""
    mcp_json = ROOT / ".agents" / "plugins" / "cyano-paper" / "mcp_config.json"
    assert mcp_json.exists(), "mcp_config.json が存在しません"

    data = json.loads(mcp_json.read_text(encoding="utf-8"))
    assert "mcpServers" in data
    assert "rcn-mcp-hub" in data["mcpServers"]
    assert data["mcpServers"]["rcn-mcp-hub"]["url"] == "http://localhost/mcp"


def test_native_markdown_agents():
    """プラグイン内の全 Markdown Agent が YAML Frontmatter (name, description) を備えているか"""
    agents_dir = ROOT / ".agents" / "plugins" / "cyano-paper" / "agents"
    assert agents_dir.exists(), "agents ディレクトリが存在しません"

    found_agents = set()
    for agent_file in agents_dir.glob("*.md"):
        content = agent_file.read_text(encoding="utf-8")
        assert content.startswith("---"), f"{agent_file.name} は YAML Frontmatter で始まっていません"
        parts = content.split("---", 2)
        assert len(parts) >= 3, f"{agent_file.name} の Frontmatter が正しく閉じられていません"
        
        frontmatter = parts[1]
        name = None
        desc = None
        for line in frontmatter.strip().splitlines():
            if line.startswith("name:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("description:"):
                desc = line.split(":", 1)[1].strip()

        assert name, f"{agent_file.name} に name が定義されていません"
        assert desc, f"{agent_file.name} に description が定義されていません"
        found_agents.add(name)

    assert found_agents == EXPECTED_AGENTS, f"期待される Agent 群と不一致: {found_agents} != {EXPECTED_AGENTS}"


def test_language_server_live_rpc():
    """Antigravity 言語サーバーが起動している場合、RPC 経由で MCP 接続・Agent 認識が成功すること"""
    if not check_ls_health():
        pytest.skip("Antigravity Language Server が実行環境外のためスキップします")

    assert check_mcp_states() is True, "MCP Server States が正常ではありません"
    assert check_plugins_and_agents() is True, "Plugin / Agent 認識が正常ではありません"
