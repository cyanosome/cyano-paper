# tests/test_mcp_hub_server.py - FastMCP サーバー基盤・設定・レジストリ単体テスト
from __future__ import annotations

import asyncio
from pathlib import Path
import pytest
import httpx

from services.mcp_hub.config import MCPServerSettings
from services.mcp_hub.registry import ToolRegistry, BaseTool
from services.mcp_hub.server import create_mcp_server, get_starlette_app
from mcp.server.mcpserver import MCPServer


class MockTool(BaseTool):
    """テスト用のモックツール"""

    @property
    def name(self) -> str:
        return "mock_test_tool"

    @property
    def description(self) -> str:
        return "テスト用のモックツール説明文"

    def register(self, server: MCPServer) -> None:
        @server.tool(name=self.name, description=self.description)
        def mock_tool(arg: str) -> str:
            return f"echo: {arg}"


def test_server_settings(monkeypatch: pytest.MonkeyPatch):
    """MCPServerSettings のデフォルト値および環境変数上書きの検証"""
    # 1. デフォルト値の確認 (Antigravity 仕様に準拠し streamable-http)
    settings = MCPServerSettings()
    assert settings.server_name == "rcn-mcp-hub"
    assert settings.port == 8000
    assert settings.transport == "streamable-http"

    # 2. 環境変数上書きの確認
    monkeypatch.setenv("MCP_PORT", "9090")
    monkeypatch.setenv("MCP_SERVER_NAME", "custom-hub")
    monkeypatch.setenv("MCP_TRANSPORT", "sse")

    custom_settings = MCPServerSettings()
    assert custom_settings.port == 9090
    assert custom_settings.server_name == "custom-hub"
    assert custom_settings.transport == "sse"


def test_tool_registry():
    """ToolRegistry がデフォルトツールを保持し、新規ツールを追加できることの検証"""
    registry = ToolRegistry()
    assert "system_info" in registry.tools
    assert "bibtex_tool" in registry.tools
    assert "metrics_tool" in registry.tools
    assert "pandoc_tool" in registry.tools
    assert "patch_tool" in registry.tools
    assert "anchor_tool" in registry.tools
    assert "novelty_tool" in registry.tools

    initial_count = len(registry.tools)
    mock = MockTool()
    registry.register_tool(mock)
    assert "mock_test_tool" in registry.tools
    assert registry.tools["mock_test_tool"] == mock

    server = MCPServer("test-registry")
    count = registry.register_all_to_server(server)
    assert count == initial_count + 1
    tool_names = [t.name for t in server._tool_manager.list_tools()]
    assert "system_info" in tool_names
    assert "mock_test_tool" in tool_names


def test_server_initialization():
    """create_mcp_server が正常に MCPServer と ToolRegistry を初期化することの検証"""
    settings = MCPServerSettings(server_name="test-server", port=8001)
    server, registry = create_mcp_server(settings)

    assert server.name == "test-server"
    assert "system_info" in registry.tools

    # Starlette アプリが取得でき、/health ルートが含まれること
    app = server.sse_app()
    route_paths = [r.path for r in app.routes]
    assert "/health" in route_paths
    assert "/sse" in route_paths


def test_health_endpoint_response():
    """/health エンドポイントが HTTP 200 と JSON を返却することの検証"""
    import json
    from starlette.requests import Request

    # 1. SSE トランスポートでのヘルスチェック
    settings_sse = MCPServerSettings(server_name="health-test-hub", transport="sse")
    server_sse, _ = create_mcp_server(settings_sse)
    app_sse = server_sse.sse_app()
    health_route_sse = next(r for r in app_sse.routes if getattr(r, "path", None) == "/health")
    assert health_route_sse is not None

    scope = {"type": "http", "method": "GET", "path": "/health", "headers": []}
    req = Request(scope)
    response_sse = health_route_sse.endpoint(req)

    assert response_sse.status_code == 200
    data_sse = json.loads(response_sse.body.decode("utf-8"))
    assert data_sse["status"] == "ok"
    assert data_sse["server"] == "health-test-hub"
    assert data_sse["transport"] == "sse"
    assert data_sse["tools_count"] >= 1

    # 2. Streamable HTTP トランスポートでのヘルスチェック
    settings_http = MCPServerSettings(server_name="health-test-http", transport="streamable-http")
    server_http, _ = create_mcp_server(settings_http)
    app_http = server_http.streamable_http_app()
    health_route_http = next(r for r in app_http.routes if getattr(r, "path", None) == "/health")
    assert health_route_http is not None

    response_http = health_route_http.endpoint(req)
    assert response_http.status_code == 200
    data_http = json.loads(response_http.body.decode("utf-8"))
    assert data_http["status"] == "ok"
    assert data_http["server"] == "health-test-http"
    assert data_http["transport"] == "streamable-http"
    assert data_http["tools_count"] >= 1
