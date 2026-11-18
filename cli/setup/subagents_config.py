# agents/subagents.py
"""subagents: Antigravity サブエージェント定義仕様および構成生成モジュール

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
  - Antigravity Customization System (Subagent Specification)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from backend.engine.guards.rbac import RBACEnforcer

logger = logging.getLogger("agents.subagents")


@dataclass
class SubagentSpec:
    """Antigravity サブエージェント定義データクラス"""
    agent_id: str
    role: str
    description: str
    enable_write_tools: bool
    enable_mcp_tools: bool
    enable_subagent_tools: bool
    prompt_file: Path
    system_prompt: str = ""
    allowed_tools: List[str] = field(default_factory=list)
    denied_tools: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Antigravity / JSON-RPC 連携用辞書表現へ変換"""
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "description": self.description,
            "enable_write_tools": self.enable_write_tools,
            "enable_mcp_tools": self.enable_mcp_tools,
            "enable_subagent_tools": self.enable_subagent_tools,
            "prompt_file": str(self.prompt_file),
            "system_prompt": self.system_prompt,
            "allowed_tools": self.allowed_tools,
            "denied_tools": self.denied_tools,
        }


def load_prompt(prompt_name_or_file: Union[str, Path], workspace_root: Optional[Path] = None) -> str:
    """プロンプトファイルの内容を読み込む"""
    ws = Path(workspace_root or Path.cwd()).resolve()
    p = Path(prompt_name_or_file)

    if not p.is_absolute():
        if not str(p).endswith(".md"):
            p = ws / ".agents" / "prompts" / f"{p}.md"
        else:
            p = ws / ".agents" / "prompts" / p.name if not (ws / p).exists() else ws / p

    if not p.exists():
        raise FileNotFoundError(f"プロンプトファイルが見つかりません: {p}")

    return p.read_text(encoding="utf-8")


def get_subagent_specs(workspace_root: Optional[Path] = None) -> Dict[str, SubagentSpec]:
    """4大専門サブエージェントのスペック一覧を取得する"""
    ws = Path(workspace_root or Path.cwd()).resolve()
    rbac = RBACEnforcer(workspace_root=ws)

    specs = {
        "survey-specialist": SubagentSpec(
            agent_id="survey-specialist",
            role="Survey Specialist",
            description=(
                "Curates academic literature, extracts 4-axis differentiation matrix, "
                "locks verbatim evidence, and writes Section 2 (Related Work) with 0% citation hallucination."
            ),
            enable_write_tools=False,
            enable_mcp_tools=True,
            enable_subagent_tools=False,
            prompt_file=ws / ".agents" / "prompts" / "survey_specialist.md",
            allowed_tools=list(rbac.roles.get("survey_specialist", {}).get("allowed_tools", [])),
            denied_tools=list(rbac.roles.get("survey_specialist", {}).get("denied_tools", [])),
        ),
        "section-drafter": SubagentSpec(
            agent_id="section-drafter",
            role="Section Drafter",
            description=(
                "Drafts and refines paper sections under immutable core anchor constraints "
                "using Aider SEARCH/REPLACE patches with notation adherence (Mode A) and empirical grounding (Mode B)."
            ),
            enable_write_tools=True,
            enable_mcp_tools=True,
            enable_subagent_tools=False,
            prompt_file=ws / ".agents" / "prompts" / "section_drafter.md",
            allowed_tools=list(rbac.roles.get("section_drafter", {}).get("allowed_tools", [])),
            denied_tools=list(rbac.roles.get("section_drafter", {}).get("denied_tools", [])),
        ),
        "peer-reviewer": SubagentSpec(
            agent_id="peer-reviewer",
            role="Peer Reviewer",
            description=(
                "Audits manuscripts for triangular logical alignment, IPSJ/IEICE 4-criteria rubric, "
                "and produces DIAGPaper-style weakness bullets with severity (BLOCKER/MAJOR/MINOR). Read-only."
            ),
            enable_write_tools=False,
            enable_mcp_tools=True,
            enable_subagent_tools=False,
            prompt_file=ws / ".agents" / "prompts" / "peer_reviewer.md",
            allowed_tools=list(rbac.roles.get("peer_reviewer", {}).get("allowed_tools", [])),
            denied_tools=list(rbac.roles.get("peer_reviewer", {}).get("denied_tools", [])),
        ),
        "area-chair": SubagentSpec(
            agent_id="area-chair",
            role="Area Chair",
            description=(
                "Supervises convergence loop (T_max=3), detects stagnation/oscillation, "
                "selects best draft argmin U(j), applies Scope Calibration, and makes final acceptance decision."
            ),
            enable_write_tools=True,
            enable_mcp_tools=True,
            enable_subagent_tools=True,
            prompt_file=ws / ".agents" / "prompts" / "area_chair.md",
            allowed_tools=list(rbac.roles.get("area_chair", {}).get("allowed_tools", [])),
            denied_tools=list(rbac.roles.get("area_chair", {}).get("denied_tools", [])),
        ),
    }

    # 各エージェントのプロンプトテキストをロード
    for spec in specs.values():
        if spec.prompt_file.exists():
            spec.system_prompt = spec.prompt_file.read_text(encoding="utf-8")

    return specs


def create_subagent_definitions(workspace_root: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Antigravity プラットフォームおよびオーケストレータ用の定義辞書を生成"""
    specs = get_subagent_specs(workspace_root)
    return {agent_id: spec.to_dict() for agent_id, spec in specs.items()}
