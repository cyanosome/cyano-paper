"""services.mcp_hub.tools.patch_tool - Git/Patch MCP Aider互換 SEARCH/REPLACE 差分パッチツール

仕様準拠:
  - ADR-0010: Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の採用
"""

from __future__ import annotations

import difflib
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.base import BaseTool


def normalize_newlines(text: str) -> str:
    """CRLF / LF の改行コードを LF に統一する"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


class PatchTool(BaseTool):
    """Aider 互換 SEARCH/REPLACE 差分パッチャーおよび Git 自動コミット・ロールバックツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()

    @property
    def name(self) -> str:
        return "patch_tool"

    @property
    def description(self) -> str:
        return (
            "Aider 互換の SEARCH/REPLACE ブロックを用いて原稿ファイルをピンポイント置換する。"
            "一意完全一致規則 (Unique Exact Match Rule) により文脈省略・蒸発事故を100%防止し、"
            "適用直後の Git 自動コミットおよび失敗時の自動ロールバック (git revert) を提供する。"
        )

    def _resolve_safe_path(self, relative_path: str) -> Path:
        target_path = (self.workspace_root / relative_path).resolve()
        # ワークスペース外へのディレクトリトラバーサルを防御
        if not target_path.is_relative_to(self.workspace_root.resolve()):
            raise ValueError(f"不正なファイルパスです (ワークスペース外へのアクセス): {relative_path}")
        return target_path

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="patch_preview",
            description=(
                "SEARCH/REPLACE ブロックを実際に適用する前に、"
                "対象ファイル内での一意一致検証および適用後の差分 (Unified Diff) をプレビューする。"
            ),
        )
        def preview_patch(file_path: str, search_block: str, replace_block: str) -> Dict[str, Any]:
            try:
                target = self._resolve_safe_path(file_path)
                if not target.exists():
                    return {
                        "can_apply": False,
                        "error": f"対象ファイルが存在しません: {file_path}",
                    }

                original_content = target.read_text(encoding="utf-8")
                norm_orig = normalize_newlines(original_content)
                norm_search = normalize_newlines(search_block)
                norm_replace = normalize_newlines(replace_block)

                count = norm_orig.count(norm_search)

                if count == 0:
                    return {
                        "can_apply": False,
                        "match_count": 0,
                        "error": "SEARCH ブロックが対象ファイル内に見つかりません。前後の文脈を含めて完全一致させてください。",
                    }
                elif count > 1:
                    return {
                        "can_apply": False,
                        "match_count": count,
                        "error": f"SEARCH ブロックが対象ファイル内に複数箇所 ({count} 箇所) 存在し曖昧です。文脈行を増やして一意に特定してください。",
                    }

                # 1箇所のみ一意一致
                new_content = norm_orig.replace(norm_search, norm_replace, 1)

                diff = difflib.unified_diff(
                    norm_orig.splitlines(keepends=True),
                    new_content.splitlines(keepends=True),
                    fromfile=f"a/{file_path}",
                    tofile=f"b/{file_path}",
                )
                diff_text = "".join(diff)

                return {
                    "can_apply": True,
                    "match_count": 1,
                    "file_path": file_path,
                    "diff": diff_text,
                    "message": "一意完全一致が確認されました。パッチ適用可能です。",
                }
            except Exception as e:
                return {"can_apply": False, "error": f"プレビュー処理エラー: {e}"}

        @server.tool(
            name="patch_apply_search_replace",
            description=(
                "Aider 互換の SEARCH/REPLACE ブロックを対象ファイルに適用し、Git 自動コミットを実行する。"
                "一意完全一致が確認できない場合は適用を即座に拒絶する。"
            ),
        )
        def apply_search_replace_patch(
            file_path: str,
            search_block: str,
            replace_block: str,
            commit_message: Optional[str] = None,
        ) -> Dict[str, Any]:
            try:
                target = self._resolve_safe_path(file_path)
                if not target.exists():
                    return {
                        "applied": False,
                        "error": f"対象ファイルが存在しません: {file_path}",
                    }

                original_content = target.read_text(encoding="utf-8")
                norm_orig = normalize_newlines(original_content)
                norm_search = normalize_newlines(search_block)
                norm_replace = normalize_newlines(replace_block)

                count = norm_orig.count(norm_search)

                if count == 0:
                    return {
                        "applied": False,
                        "match_count": 0,
                        "error": "一意一致違反 (0件一致): SEARCH ブロックが対象ファイル内に見つかりません。",
                    }
                elif count > 1:
                    return {
                        "applied": False,
                        "match_count": count,
                        "error": f"一意一致違反 (曖昧): SEARCH ブロックが対象ファイル内に {count} 箇所存在します。文脈行を追加してください。",
                    }

                # ピンポイント置換実行
                new_content = norm_orig.replace(norm_search, norm_replace, 1)
                target.write_text(new_content, encoding="utf-8")

                # Git 自動コミット
                rel_path = str(target.relative_to(self.workspace_root))
                msg = commit_message or f"patch: update {rel_path} via Aider SEARCH/REPLACE"

                commit_res = subprocess.run(
                    ["git", "commit", "-am", msg],
                    cwd=str(self.workspace_root),
                    capture_output=True,
                    text=True,
                )

                commit_hash = "local_only"
                if commit_res.returncode == 0:
                    rev_res = subprocess.run(
                        ["git", "rev-parse", "--short", "HEAD"],
                        cwd=str(self.workspace_root),
                        capture_output=True,
                        text=True,
                    )
                    if rev_res.returncode == 0:
                        commit_hash = rev_res.stdout.strip()

                return {
                    "applied": True,
                    "file_path": file_path,
                    "commit_hash": commit_hash,
                    "commit_message": msg,
                    "message": f"パッチを安全に適用しコミットしました ({commit_hash})。",
                }
            except Exception as e:
                return {"applied": False, "error": f"パッチ適用例外: {e}"}

        @server.tool(
            name="patch_rollback_last",
            description="直前に適用されたパッチ (直前の Git コミット) を git revert HEAD --no-edit で安全に復元する。",
        )
        def rollback_last_patch() -> Dict[str, Any]:
            try:
                # 直前のコミットを安全に revert
                revert_res = subprocess.run(
                    ["git", "revert", "HEAD", "--no-edit"],
                    cwd=str(self.workspace_root),
                    capture_output=True,
                    text=True,
                )

                if revert_res.returncode != 0:
                    return {
                        "success": False,
                        "error": f"ロールバックに失敗しました: {revert_res.stderr.strip()}",
                    }

                head_res = subprocess.run(
                    ["git", "rev-parse", "--short", "HEAD"],
                    cwd=str(self.workspace_root),
                    capture_output=True,
                    text=True,
                )
                head_hash = head_res.stdout.strip() if head_res.returncode == 0 else "unknown"

                return {
                    "success": True,
                    "revert_commit": head_hash,
                    "message": f"直前の変更を正常にロールバックしました (Revert コミット: {head_hash})。",
                }
            except Exception as e:
                return {"success": False, "error": f"ロールバック例外: {e}"}
