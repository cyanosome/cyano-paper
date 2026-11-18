# scripts/setup_plugin.py
"""Antigravity 公式プラグイン (.agents/plugins/cyano-paper) 生成・同期ユーティリティ

機能:
1. .agents/plugins/cyano-paper/plugin.json の生成
2. .agents/plugins/cyano-paper/mcp_config.json の生成
3. agents/prompts/*.md から YAML Frontmatter 付き Markdown Agent (.agents/plugins/cyano-paper/agents/*.md) の生成
4. ~/.gemini/config/mcp_config.json へのグローバル MCP 設定の同期
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PLUGIN_DIR = ROOT / ".agents" / "plugins" / "cyano-paper"
AGENTS_DIR = PLUGIN_DIR / "agents"
GLOBAL_MCP_CONFIG = Path(os.path.expanduser("~/.gemini/config/mcp_config.json"))

AGENT_METADATA = {
    "survey_specialist": {
        "name": "survey_specialist",
        "description": "bib/references.bib のみを用いた決定論的引用と4軸差分マトリクス検証を行う完全読取専用サーベイ専門エージェント",
        "source": ROOT / ".agents" / "prompts" / "survey_specialist.md",
    },
    "section_drafter": {
        "name": "section_drafter",
        "description": "確定要旨・アンカー拘束下でMode A(数理)/Mode B(実測・義務的考察)の執筆およびSEARCH/REPLACE差分パッチ生成を行う執筆エージェント",
        "source": ROOT / ".agents" / "prompts" / "section_drafter.md",
    },
    "peer_reviewer": {
        "name": "peer_reviewer",
        "description": "三角論理突合（1章↔5章↔6章）とIPSJ/IEICE 4大基準採点、重大度付き弱点箇条書きを出力する完全読取専用査読エージェント",
        "source": ROOT / ".agents" / "prompts" / "peer_reviewer.md",
    },
    "area_chair": {
        "name": "area_chair",
        "description": "論文骨子管理、自律収束ループ(T_max=3)統轄、異常検知時のScope Calibration強制裁定を行う統括エージェント",
        "source": ROOT / ".agents" / "prompts" / "area_chair.md",
    },
}


def setup_plugin() -> None:
    PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. plugin.json
    plugin_manifest = {
        "name": "cyano-paper",
        "displayName": "cyano-paper Academic Writing Engine",
        "description": "Multi-agent autonomous academic paper writing and convergence system for IPSJ/IEICE conferences with Traefik FastMCP tools.",
        "version": "1.0.0",
        "suggestedPrompts": [
            "Run audit_paper.py to check draft page budget and defects",
            "Review draft logic alignment between Abstract and Chapter 5/6",
            "Switch writing phase to strict and generate camera-ready draft",
        ],
    }
    manifest_path = PLUGIN_DIR / "plugin.json"
    manifest_path.write_text(json.dumps(plugin_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[setup_plugin] Manifest written: {manifest_path}")

    # 2. mcp_config.json in plugin
    mcp_config = {
        "mcpServers": {
            "rcn-mcp-hub": {
                "url": "http://localhost/mcp",
            }
        }
    }
    mcp_path = PLUGIN_DIR / "mcp_config.json"
    mcp_path.write_text(json.dumps(mcp_config, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[setup_plugin] Plugin MCP config written: {mcp_path}")

    # 3. Workspace-level .agents/mcp_config.json (legacy fallback)
    workspace_mcp_path = ROOT / ".agents" / "mcp_config.json"
    workspace_mcp_path.write_text(json.dumps(mcp_config, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Global ~/.gemini/config/mcp_config.json synchronization
    try:
        GLOBAL_MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        GLOBAL_MCP_CONFIG.write_text(json.dumps(mcp_config, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[setup_plugin] Global MCP config updated: {GLOBAL_MCP_CONFIG}")
    except Exception as e:
        print(f"[setup_plugin] Warning: could not update global MCP config: {e}", file=sys.stderr)

    # 5. Native Markdown Agents with Frontmatter
    for agent_id, meta in AGENT_METADATA.items():
        src_path = meta["source"]
        if not src_path.exists():
            print(f"[setup_plugin] Warning: source prompt not found: {src_path}", file=sys.stderr)
            continue

        raw_content = src_path.read_text(encoding="utf-8")
        # Remove any leading frontmatter if already present
        if raw_content.startswith("---"):
            parts = raw_content.split("---", 2)
            if len(parts) >= 3:
                raw_content = parts[2].lstrip()

        frontmatter = f"""---
name: {meta['name']}
description: {meta['description']}
---
"""
        agent_file = AGENTS_DIR / f"{meta['name']}.md"
        agent_file.write_text(frontmatter + raw_content, encoding="utf-8")
        print(f"[setup_plugin] Markdown Agent generated: {agent_file}")

    print("[setup_plugin] Plugin deployment complete.")


if __name__ == "__main__":
    setup_plugin()
