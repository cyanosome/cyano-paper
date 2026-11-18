# scripts/setup_subagents.py
"""Antigravity サブエージェント初期化・仕様整合ユーティリティ

機能:
1. agents/subagents.py の定義および agents/prompts/*.md のプロンプトを検証
2. Antigravity IDE (define_subagent / invoke_subagent) 互換の定義辞書を出力
3. .agents/subagents.json を生成・更新して IDE 連携を確立
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.setup.subagents_config import get_subagent_specs


def get_workspace_root() -> Path:
    return ROOT


def export_subagent_definitions(output_path: Path | None = None) -> dict:
    root = get_workspace_root()
    specs = get_subagent_specs(workspace_root=root)

    definitions = {}
    for agent_id, spec in specs.items():
        definitions[agent_id] = {
            "name": spec.agent_id,
            "role": spec.role,
            "description": spec.description,
            "enable_write_tools": spec.enable_write_tools,
            "enable_mcp_tools": spec.enable_mcp_tools,
            "enable_subagent_tools": spec.enable_subagent_tools,
            "system_prompt": spec.system_prompt,
            "allowed_tools": spec.allowed_tools,
            "denied_tools": spec.denied_tools,
        }

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(definitions, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[setup_subagents] サブエージェント定義を保存しました: {output_path}")

    return definitions


def verify_subagents() -> bool:
    root = get_workspace_root()
    specs = get_subagent_specs(workspace_root=root)

    print("=" * 72)
    print("  Antigravity Subagents 仕様整合性検証")
    print("=" * 72)

    required_roles = ["area-chair", "survey-specialist", "section-drafter", "peer-reviewer"]
    all_ok = True

    for r in required_roles:
        if r not in specs:
            print(f"[MISSING] ロール '{r}' が未定義です", file=sys.stderr)
            all_ok = False
            continue

        spec = specs[r]
        if not spec.system_prompt.strip():
            print(f"[EMPTY_PROMPT] ロール '{r}' のシステムプロンプトが空です", file=sys.stderr)
            all_ok = False
        else:
            prompt_len = len(spec.system_prompt)
            print(f"[OK] [{r:18s}] Role: {spec.role:24s} | Prompt: {prompt_len:5d} 字 | Write: {str(spec.enable_write_tools):5s} | MCP: {str(spec.enable_mcp_tools):5s}")

    print("=" * 72)
    return all_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Antigravity Subagents Setup & Verification")
    parser.add_argument("--export", action="store_true", help=".agents/subagents.json を生成・更新する")
    parser.add_argument("--verify", action="store_true", help="サブエージェント仕様の整合性を検証する")
    parser.add_argument("--out", default=None, help="出力先パス (デフォルト: .agents/subagents.json)")

    args = parser.parse_args()

    root = get_workspace_root()
    out_path = Path(args.out) if args.out else root / ".agents" / "subagents.json"

    if args.verify or (not args.export and not args.verify):
        ok = verify_subagents()
        if not ok:
            return 1

    if args.export or not args.verify:
        export_subagent_definitions(out_path)

    return 0


if __name__ == "__main__":
    sys.exit(main())
