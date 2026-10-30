"""services.mcp_hub.config - FastMCP サーバー設定モジュール"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPServerSettings(BaseSettings):
    """FastMCP サーバーの環境設定"""

    # サーバー基本情報
    server_name: str = "rcn-mcp-hub"
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    # 通信トランスポート ("sse", "streamable-http", "stdio")
    transport: Literal["sse", "streamable-http", "stdio"] = "streamable-http"

    # ワークスペースルートパス (コンテナ内は /workspace、ホスト実行時はリポジトリルート)
    workspace_root: Path = Path("/workspace")

    # デバッグモード
    debug: bool = False

    model_config = SettingsConfigDict(
        env_prefix="MCP_",
        case_sensitive=False,
    )

    @classmethod
    def load(cls) -> "MCPServerSettings":
        settings = cls()
        # ワークスペースパスが存在しない場合はカレントディレクトリをフォールバックとして使用
        if not settings.workspace_root.exists():
            settings.workspace_root = Path.cwd()
        return settings
