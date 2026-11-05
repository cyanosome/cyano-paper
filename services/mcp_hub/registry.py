"""services.mcp_hub.registry - ツールのプラグインレジストリ管理"""

from __future__ import annotations

import logging
import platform
import sys
from pathlib import Path
from typing import Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.base import BaseTool
from services.mcp_hub.tools.bibtex_tool import BibTeXTool
from services.mcp_hub.tools.git_tool import GitTool
from services.mcp_hub.tools.metrics_tool import MetricsTool
from services.mcp_hub.tools.pandoc_tool import PandocTool
from services.mcp_hub.tools.patch_tool import PatchTool
from services.mcp_hub.tools.anchor_tool import AnchorTool
from services.mcp_hub.tools.novelty_tool import NoveltyTool
from services.mcp_hub.tools.literature_survey_tool import LiteratureSurveyTool

logger = logging.getLogger("mcp_hub.registry")


class SystemInfoTool(BaseTool):
    """初期動作確認およびヘルスモニタリング用の組み込みシステム情報ツール"""

    @property
    def name(self) -> str:
        return "system_info"

    @property
    def description(self) -> str:
        return "FastMCP サーバーの稼働環境およびステータス情報を取得する"

    def register(self, server: MCPServer) -> None:
        @server.tool(name=self.name, description=self.description)
        def system_info() -> dict:
            return {
                "server_name": server.name,
                "platform": platform.platform(),
                "python_version": sys.version,
                "tools_registered": len(server._tool_manager.list_tools()),
            }


class ToolRegistry:
    """ツールの登録・ライフサイクルを管理するレジストリ"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self._tools: Dict[str, BaseTool] = {}

        # 1. 組み込みシステムツールの登録
        self.register_tool(SystemInfoTool())

        # 2. Phase 3 4大決定論的ツールの登録
        self.register_tool(BibTeXTool(self.workspace_root))
        self.register_tool(MetricsTool(self.workspace_root))
        self.register_tool(PandocTool(self.workspace_root))
        self.register_tool(PatchTool(self.workspace_root))

        # 3. ADR-0011 不変コアアンカー自律生成・検証ツールの登録
        self.register_tool(AnchorTool(self.workspace_root))

        # 4. 学術文献メタ検証・客観的読書トリアージツールの登録
        novelty_tool = NoveltyTool(self.workspace_root)
        self.register_tool(novelty_tool)

        # 5. 第1・2章高度化向け学術文献調査・2段階BibTeXステージングツールの登録
        self.register_tool(LiteratureSurveyTool(self.workspace_root, novelty_tool=novelty_tool))

        # 6. 実装リポジトリ (course-navigator) のローカル Git 差分・履歴照会ツールの登録
        self.register_tool(GitTool(self.workspace_root))

    def register_tool(self, tool: BaseTool) -> None:
        """ツールインスタンスをレジストリに登録"""
        if tool.name in self._tools:
            logger.warning(f"ツール '{tool.name}' は既に登録されています。上書きします。")
        self._tools[tool.name] = tool
        logger.info(f"ツール '{tool.name}' をレジストリに登録しました。")

    def register_all_to_server(self, server: MCPServer) -> int:
        """登録されている全ツールを MCPServer インスタンスにマウント"""
        count = 0
        for tool in self._tools.values():
            tool.register(server)
            count += 1
        logger.info(f"合計 {count} 個のプラグインツールが MCPServer に登録されました。")
        return count

    @property
    def tools(self) -> Dict[str, BaseTool]:
        return self._tools
