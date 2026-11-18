# scripts/check_antigravity.py
"""Antigravity 統合環境 (Language Server / Plugins / Agents / MCP) 決定論的検証スクリプト

機能:
1. Antigravity 言語サーバー ($env:ANTIGRAVITY_LS_ADDRESS) の死活監視
2. RefreshMcpServers RPC による最新設定の即座反映
3. GetMcpServerStates RPC による MCP サーバー接続状態および全ツール検出検証
4. GetAllPlugins RPC によるワークスペース公式プラグインおよび全サブエージェント登録検証
5. 成功時 exit 0 / 異常時 exit 1 による CI/CD・スクリプト完全互換
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# Windows 文字コード対策
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent

# 期待されるツール一覧 (29件)
EXPECTED_TOOLS = {
    "system_info",
    "bibtex_list_citations",
    "bibtex_get_citation",
    "bibtex_validate_citations_in_text",
    "bibtex_search_citations",
    "metrics_query_readonly",
    "metrics_get_experiment_summary",
    "metrics_verify_claim_value",
    "pandoc_inspect_draft",
    "pandoc_check_page_budget",
    "pandoc_get_writing_phase",
    "pandoc_set_writing_phase",
    "pandoc_build_draft",
    "patch_preview",
    "patch_apply_search_replace",
    "patch_rollback_last",
    "anchor_validate_draft",
    "anchor_generate_scaffold",
    "anchor_extract_from_proposal",
    "anchor_commit_immutable",
    "novelty_search_candidates",
    "novelty_assess_threats",
    "novelty_generate_triage_report",
    "literature_search_for_chapters",
    "literature_resolve_bibtex",
    "literature_stage_candidate",
    "literature_list_candidates",
    "literature_promote_candidates",
    "literature_build_chapter_evidence_pack",
}

# 期待されるサブエージェント一覧 (4件)
EXPECTED_AGENTS = {
    "survey_specialist",
    "section_drafter",
    "peer_reviewer",
    "area_chair",
}


def call_ls_rpc(endpoint: str, data: dict | None = None) -> dict:
    ls_address = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf_token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")

    if not ls_address or not csrf_token:
        raise RuntimeError("環境変数 ANTIGRAVITY_LS_ADDRESS または ANTIGRAVITY_CSRF_TOKEN が設定されていません。")

    url = f"http://{ls_address}/exa.language_server_pb.LanguageServerService/{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "x-codeium-csrf-token": csrf_token,
    }
    body = json.dumps(data or {}).encode("utf-8")

    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            content = resp.read().decode("utf-8")
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        raise RuntimeError(f"RPC {endpoint} エラー (HTTP {e.code}): {err_body}") from e
    except Exception as e:
        raise RuntimeError(f"RPC {endpoint} 接続失敗: {e}") from e


def check_ls_health() -> bool:
    ls_address = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    if not ls_address:
        print("[FAIL] ANTIGRAVITY_LS_ADDRESS が未定義です。", file=sys.stderr)
        return False

    url = f"http://{ls_address}/healthz"
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                print(f"[OK] Language Server 稼働中: {ls_address} (Instance: {data.get('instanceId', 'unknown')})")
                return True
    except Exception as e:
        print(f"[FAIL] Language Server ヘルスチェック失敗: {e}", file=sys.stderr)
    return False


def check_mcp_states() -> bool:
    print("\n--- MCP Server 認識・接続検証 ---")
    try:
        # まず最新の設定をリフレッシュ
        call_ls_rpc("RefreshMcpServers", {})
    except Exception as e:
        print(f"[WARN] RefreshMcpServers 呼び出し警告: {e}", file=sys.stderr)

    try:
        res = call_ls_rpc("GetMcpServerStates", {})
        states = res.get("states", [])
        if not states:
            print("[FAIL] MCP サーバーが Antigravity に登録されていません。", file=sys.stderr)
            return False

        all_ready = True
        total_discovered_tools: set[str] = set()

        for s in states:
            spec = s.get("spec", {})
            name = spec.get("serverName") or spec.get("originalServerName") or "unknown"
            url = spec.get("serverUrl", "stdio")
            status = s.get("status", "UNKNOWN")
            err = s.get("error")
            tools = [t.get("name") for t in s.get("tools", [])]
            total_discovered_tools.update(tools)

            if status == "MCP_SERVER_STATUS_READY":
                print(f"[OK] Server '{name}' ({url}) -> STATUS: {status} (ツール数: {len(tools)})")
            else:
                print(f"[FAIL] Server '{name}' ({url}) -> STATUS: {status} (Error: {err})", file=sys.stderr)
                all_ready = False

        # 必須ツールの充足確認
        missing_tools = EXPECTED_TOOLS - total_discovered_tools
        if missing_tools:
            print(f"[FAIL] 未検出のMCPツールが存在します: {missing_tools}", file=sys.stderr)
            return False

        print(f"[OK] 全必須ツール ({len(EXPECTED_TOOLS)}/{len(EXPECTED_TOOLS)}) を Antigravity が認識完了。")
        return all_ready

    except Exception as e:
        print(f"[FAIL] MCP 検証中に例外が発生しました: {e}", file=sys.stderr)
        return False


def check_plugins_and_agents() -> bool:
    print("\n--- Workspace Plugin & Agent 認識検証 ---")
    workspace_uri = f"file:///{ROOT.as_posix()}"
    try:
        res = call_ls_rpc("GetAllPlugins", {"workspaceUris": [workspace_uri]})
        plugins = res.get("plugins", [])
        if not plugins:
            print(f"[FAIL] ワークスペース ({workspace_uri}) でプラグインが検出されませんでした。", file=sys.stderr)
            return False

        target_plugin = None
        for p in plugins:
            if p.get("name") == "cyano-paper":
                target_plugin = p
                break

        if not target_plugin:
            found_names = [p.get("name") for p in plugins]
            print(f"[FAIL] プラグイン 'cyano-paper' が見つかりません (検出: {found_names})", file=sys.stderr)
            return False

        print(f"[OK] プラグイン 'cyano-paper' 認識完了 (Path: {target_plugin.get('path')})")

        # Agents の検証
        discovered_agents: set[str] = set()
        for a in target_plugin.get("agents", []):
            name = a.get("agent", {}).get("name")
            desc = a.get("agent", {}).get("description", "")
            if name:
                discovered_agents.add(name)
                print(f"  - Agent: [{name}] ({desc[:45]}...)")

        missing_agents = EXPECTED_AGENTS - discovered_agents
        if missing_agents:
            print(f"[FAIL] 未登録のAgentが存在します: {missing_agents}", file=sys.stderr)
            return False

        print(f"[OK] 全サブエージェント ({len(EXPECTED_AGENTS)}/{len(EXPECTED_AGENTS)}) を Antigravity が認識完了。")
        return True

    except Exception as e:
        print(f"[FAIL] プラグイン・Agent検証中に例外が発生しました: {e}", file=sys.stderr)
        return False


def main() -> int:
    print("=" * 72)
    print("  Antigravity IDE 決定論的統合環境ステータス検証")
    print("=" * 72)

    ok_ls = check_ls_health()
    if not ok_ls:
        print("\n[RESULT] FAIL (Language Server 未起動または接続不可)")
        return 1

    ok_mcp = check_mcp_states()
    ok_plugin = check_plugins_and_agents()

    print("=" * 72)
    if ok_mcp and ok_plugin:
        print("  [SUCCESS] Antigravity は Agent・MCP・Tools を 100% 正確に認識しています！")
        print("=" * 72)
        return 0
    else:
        print("  [FAILURE] 認識不整合が検出されました。上記のログを確認してください。")
        print("=" * 72)
        return 1


if __name__ == "__main__":
    sys.exit(main())
