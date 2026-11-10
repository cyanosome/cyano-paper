# scripts/check_infra.py
"""Docker Compose インフラ (Traefik + FastMCP Hub) 稼働状態検査スクリプト

機能:
1. Docker デーモン (docker info) の応答確認
2. Traefik ゲートウェイ (proxy/compose.yaml) の稼働確認
3. FastMCP Hub (compose.yaml) コンテナおよび /mcp/health エンドポイントの検査
4. 未稼働時の明確な起動コマンド案内 (Fail-Fast ガイダンス)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import urllib.request
import json
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent


def check_docker_daemon() -> bool:
    """Docker CLI およびデーモンが利用可能か検査"""
    if not shutil.which("docker"):
        print("[FAIL] 'docker' コマンドが PATH に見つかりません。Docker Desktop をインストールしてください。", file=sys.stderr)
        return False

    try:
        res = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
        )
        if res.returncode != 0:
            print("[FAIL] Docker デーモンが応答しません。Docker Desktop を起動してください。", file=sys.stderr)
            return False
        return True
    except Exception as e:
        print(f"[FAIL] Docker デーモン確認中にエラーが発生しました: {e}", file=sys.stderr)
        return False


def check_mcp_health() -> bool:
    """Traefik 経由の FastMCP Hub ヘルスチェック (/mcp/health)"""
    url = "http://localhost/mcp/health"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Antigravity-HealthCheck/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("status") == "ok":
                    return True
    except Exception:
        pass
    return False


def get_container_status(container_name: str) -> str:
    """コンテナのステータスを取得"""
    try:
        res = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Status}}", container_name],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return "not_found"


def get_container_networks(container_name: str) -> list[str]:
    """コンテナが接続している Docker ネットワーク名一覧を取得"""
    try:
        res = subprocess.run(
            ["docker", "inspect", "-f", "{{json .NetworkSettings.Networks}}", container_name],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout.strip())
            if isinstance(data, dict):
                return list(data.keys())
    except Exception:
        pass
    return []


def print_startup_guidance() -> None:
    border = "=" * 72
    print(border, file=sys.stderr)
    print("【重要】Docker Compose インフラが起動していません！", file=sys.stderr)
    print("Antigravity MCP 連携 (http://localhost/mcp) を利用するには以下のコマンドで起動してください：", file=sys.stderr)
    print("", file=sys.stderr)
    print("  # 1. Traefik ゲートウェイおよびネットワークの起動", file=sys.stderr)
    print("  docker compose -f proxy/compose.yaml up -d", file=sys.stderr)
    print("", file=sys.stderr)
    print("  # 2. FastMCP Hub サーバーの起動", file=sys.stderr)
    print("  docker compose up -d", file=sys.stderr)
    print(border, file=sys.stderr)


def check_infrastructure(auto_start: bool = False) -> bool:
    print("=" * 72)
    print("  cyano-paper: Docker Compose インフラ状態検査 (SSOT)")
    print("=" * 72)

    # 1. Docker デーモン
    if not check_docker_daemon():
        print_startup_guidance()
        return False
    print("[OK] Docker デーモン: 稼働中")

    # 2. 各コンテナ状態
    traefik_status = get_container_status("traefik")
    mcp_status = get_container_status("cyano_mcp_hub")

    print(f"  - traefik コンテナステータス: {traefik_status}")
    print(f"  - cyano_mcp_hub コンテナステータス: {mcp_status}")

    # 3. HTTP ヘルスチェック
    is_healthy = check_mcp_health()
    if is_healthy:
        print("[OK] FastMCP Hub (http://localhost/mcp/health): 正常応答 (HTTP 200 OK)")
        print("=" * 72)
        return True

    traefik_networks = get_container_networks("traefik") if traefik_status == "running" else []
    missing_rcn_net = traefik_status == "running" and "rcn-edge-net" not in traefik_networks

    if auto_start:
        print("[INFO] --start オプションが指定されたため、コンテナの起動を試行します...")
        try:
            if missing_rcn_net:
                print("[INFO] traefik コンテナを rcn-edge-net へ接続します...")
                subprocess.run(["docker", "network", "connect", "rcn-edge-net", "traefik"], check=True)
            else:
                subprocess.run(["docker", "compose", "-f", "proxy/compose.yaml", "up", "-d"], cwd=str(ROOT), check=True)
                subprocess.run(["docker", "compose", "up", "-d"], cwd=str(ROOT), check=True)
            # 再度ヘルスチェック
            import time
            time.sleep(3)
            if check_mcp_health():
                print("[OK] コンテナ起動およびヘルスチェックに成功しました。")
                print("=" * 72)
                return True
        except Exception as e:
            print(f"[FAIL] 自動起動に失敗しました: {e}", file=sys.stderr)

    print("[FAIL] FastMCP Hub への接続に失敗しました。")
    if missing_rcn_net:
        print(
            "[DIAG] traefik コンテナがネットワーク 'rcn-edge-net' に接続されていません "
            f"(現在の接続先: {traefik_networks})。\n"
            "       別プロジェクトの共有 Traefik が起動している場合にこの現象が発生します。\n"
            "       以下を実行して traefik を rcn-edge-net に接続してください:\n\n"
            "         docker network connect rcn-edge-net traefik\n",
            file=sys.stderr,
        )
    else:
        print_startup_guidance()
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Docker Compose インフラ検査ユーティリティ")
    parser.add_argument("--start", action="store_true", help="未起動の場合に自動起動を試みる")
    args = parser.parse_args()

    ok = check_infrastructure(auto_start=args.start)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
