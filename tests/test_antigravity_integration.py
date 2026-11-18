# tests/test_antigravity_integration.py
"""Antigravity IDE 統合環境 (方式1) の自動テスト

検証内容:
1. .agents/mcp_config.json の設定整合性 (Docker SSOT / http://localhost/mcp)
2. プロジェクトルートの常時オンルール (AGENTS.md / GEMINI.md)
3. 4-Agent サブエージェント定義 (.agents/subagents.json & setup_subagents.py)
4. .agents/skills/ のスキル群の配置
5. scripts/check_infra.py のインフラ検査機能
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from cli.setup.setup_subagents import verify_subagents, export_subagent_definitions
from cli.setup.check_infra import check_mcp_health, get_container_status


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def test_mcp_config_schema_and_ssot(repo_root: Path) -> None:
    """mcp_config.json が Docker 単一真実源 (http://localhost/mcp) に準拠していることを検証"""
    config_path = repo_root / ".agents" / "mcp_config.json"
    assert config_path.exists(), ".agents/mcp_config.json が存在しません"

    data = json.loads(config_path.read_text(encoding="utf-8"))
    assert "mcpServers" in data
    assert "rcn-mcp-hub" in data["mcpServers"]

    server_cfg = data["mcpServers"]["rcn-mcp-hub"]
    assert server_cfg.get("url") == "http://localhost/mcp"
    # 冗長なローカル Stdio / 併記がないことを検証 (SSOT)
    assert "command" not in server_cfg


def test_agents_rule_files(repo_root: Path) -> None:
    """AGENTS.md および GEMINI.md が存在し、必須規約を包含していることを検証"""
    agents_md = repo_root / "AGENTS.md"
    gemini_md = repo_root / "GEMINI.md"

    assert agents_md.exists(), "AGENTS.md が存在しません"
    assert gemini_md.exists(), "GEMINI.md が存在しません"

    content_agents = agents_md.read_text(encoding="utf-8")
    assert "Docker Compose SSOT" in content_agents
    assert "4-Agent" in content_agents
    assert "Lead Architect / Area Chair" in content_agents
    assert "Survey Specialist" in content_agents
    assert "Technical Section Drafter" in content_agents
    assert "Peer Reviewer & Style Guard" in content_agents
    assert "ideation" in content_agents
    assert "strict" in content_agents
    assert "ProtectedPathViolationError" in content_agents

    content_gemini = gemini_md.read_text(encoding="utf-8")
    assert "AGENTS.md" in content_gemini


def test_subagent_definitions_verification(repo_root: Path) -> None:
    """setup_subagents.py の仕様検証およびエクスポート結果を検証"""
    assert verify_subagents() is True

    subagents_json = repo_root / ".agents" / "subagents.json"
    assert subagents_json.exists(), ".agents/subagents.json が存在しません"

    data = json.loads(subagents_json.read_text(encoding="utf-8"))
    for role_id in ["area-chair", "survey-specialist", "section-drafter", "peer-reviewer"]:
        assert role_id in data
        assert len(data[role_id]["system_prompt"]) > 500
        assert "allowed_tools" in data[role_id]
        assert "denied_tools" in data[role_id]


def test_agent_skills_placement(repo_root: Path) -> None:
    """.agents/skills/ 配下に全専門スキルが存在することを検証"""
    skills_dir = repo_root / ".agents" / "skills"
    assert skills_dir.exists(), ".agents/skills が存在しません"

    expected_skills = [
        "academic-paper-orchestrate",
        "academic-paper-draft",
        "academic-paper-review",
        "academic-paper-survey",
        "academic-paper-init-anchor",
        "academic-paper-phase",
    ]

    import yaml
    for sk in expected_skills:
        skill_file = skills_dir / sk / "SKILL.md"
        assert skill_file.exists(), f"スキルファイルが存在しません: {skill_file}"
        content = skill_file.read_text(encoding="utf-8")
        assert len(content) > 100

        # YAML Frontmatter 検証
        assert content.startswith("---"), f"{skill_file.name} に YAML frontmatter の開始 (---) がありません"
        parts = content.split("---", 2)
        assert len(parts) >= 3, f"{skill_file.name} に YAML frontmatter の終了 (---) がありません"
        frontmatter_yaml = parts[1].strip()
        data = yaml.safe_load(frontmatter_yaml)
        assert isinstance(data, dict), f"{skill_file.name} の frontmatter が辞書形式ではありません"
        assert "name" in data, f"{skill_file.name} の frontmatter に 'name' がありません"
        assert data["name"] == sk, f"{skill_file.name} の name ('{data.get('name')}') がフォルダ名 ('{sk}') と一致しません"
        assert "description" in data, f"{skill_file.name} の frontmatter に 'description' がありません"
        assert len(data["description"].strip()) > 10, f"{skill_file.name} の description が短すぎます"


def test_infra_health_check() -> None:
    """Docker 稼働中環境における FastMCP Hub のヘルスチェック検証"""
    # コンテナが動いている環境では HTTP 200 OK が返る
    is_healthy = check_mcp_health()
    assert is_healthy is True

    status_traefik = get_container_status("traefik")
    assert status_traefik == "running"

    status_mcp = get_container_status("cyano_mcp_hub")
    assert status_mcp == "running"
