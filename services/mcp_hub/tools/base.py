"""services.mcp_hub.tools.base - 決定論的ツールの基底クラスとインターフェース規約"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict
from mcp.server.mcpserver import MCPServer


class BaseTool(ABC):
    """すべての FastMCP 決定論的ツールの基底クラス

    次フェーズで実装される以下の4ツールは本クラスを継承する:
      - BibTeXTool (bibtex_tool.py: Literature MCP)
      - MetricsTool (metrics_tool.py: Metrics MCP)
      - PandocTool (pandoc_tool.py: Build MCP)
      - PatchTool (patch_tool.py: Git/Patch MCP)
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """ツールの公開識別子"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """ツールの概要説明"""
        pass

    @abstractmethod
    def register(self, server: MCPServer) -> None:
        """MCPServer インスタンスへ @server.tool() として関数を登録する"""
        pass
