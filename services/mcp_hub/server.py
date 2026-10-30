"""services.mcp_hub.server - cyano-paper FastMCP サーバー エントリーポイント

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
"""

from __future__ import annotations

import logging
import sys
from typing import Any
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.applications import Starlette

from services.mcp_hub.config import MCPServerSettings
from services.mcp_hub.registry import ToolRegistry

logger = logging.getLogger("mcp_hub")


def create_mcp_server(
    settings: MCPServerSettings | None = None,
    registry: ToolRegistry | None = None,
) -> tuple[MCPServer, ToolRegistry]:
    """MCPServer インスタンスを構築し、ツールおよびヘルスチェックルートを登録して返却する。"""
    if settings is None:
        settings = MCPServerSettings.load()

    if registry is None:
        registry = ToolRegistry(settings.workspace_root)

    # MCPServer の初期化
    server = MCPServer(
        name=settings.server_name,
        log_level=settings.log_level,
        debug=settings.debug,
    )

    # プラグインツールの全登録
    tools_count = registry.register_all_to_server(server)
    logger.info(f"MCPServer '{server.name}' に {tools_count} 個のツールを登録しました。")

    # ヘルスチェックエンドポイントの登録 (Traefik / Docker healthcheck 用)
    @server.custom_route("/health", methods=["GET"])
    def health_check(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "server": server.name,
                "transport": settings.transport,
                "tools_count": tools_count,
            }
        )

    @server.custom_route("/mcp/health", methods=["GET"])
    def mcp_health_check(request: Request) -> JSONResponse:
        return health_check(request)

    return server, registry


def get_starlette_app(settings: MCPServerSettings | None = None) -> Starlette:
    """テストおよび ASGI 実行用の Starlette アプリケーションを取得"""
    if settings is None:
        settings = MCPServerSettings.load()
    server, _ = create_mcp_server(settings)
    if settings.transport == "streamable-http":
        return server.streamable_http_app()
    return server.sse_app()


def main() -> None:
    """CLI およびコンテナ起動時のメイン実行関数"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    settings = MCPServerSettings.load()
    logger.info(f"FastMCP サーバー '{settings.server_name}' を起動準備中...")
    logger.info(f"設定: host={settings.host}, port={settings.port}, transport={settings.transport}")

    server, _ = create_mcp_server(settings)

    if settings.transport == "sse":
        server.run(
            transport="sse",
            host=settings.host,
            port=settings.port,
        )
    elif settings.transport == "streamable-http":
        server.run(
            transport="streamable-http",
            host=settings.host,
            port=settings.port,
        )
    else:
        server.run(transport="stdio")


if __name__ == "__main__":
    main()
