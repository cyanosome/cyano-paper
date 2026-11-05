"""services.mcp_hub.tools.git_tool - 実装リポジトリ (course-navigator) のローカル Git 差分・履歴照会ツール

仕様・目的:
  - 論文執筆エージェント（section_drafter, peer_reviewer, area_chair）向けに、
    実装リポジトリのブランチ間差分、特定コミットのコード変更、ファイル履歴を
    安全かつ決定論的（読取専用）に照会する FastMCP ツール群を提供する。
"""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer

from services.mcp_hub.tools.base import BaseTool

logger = logging.getLogger("mcp_hub.tools.git")


class GitTool(BaseTool):
    """実装リポジトリの決定論的ローカル Git 照会ツール"""

    def __init__(self, workspace_root: Path, repo_path: Optional[Path] = None) -> None:
        self.workspace_root = workspace_root
        self._repo_path = repo_path or self._resolve_repo_path()

    @property
    def name(self) -> str:
        return "git_tool"

    @property
    def description(self) -> str:
        return (
            "実装リポジトリ (course-navigator) のブランチ一覧、ブランチ間差分 (diff)、"
            "コミット詳細 (show)、および特定コミット時点のファイル内容を決定論的に照会する読取専用ツール群"
        )

    def _resolve_repo_path(self) -> Path:
        """実装リポジトリのパスを優先順位に従って解決する"""
        candidates: List[Path] = []

        env_path = os.environ.get("COURSE_NAVIGATOR_REPO")
        if env_path:
            candidates.append(Path(env_path).resolve())

        candidates.append(self.workspace_root / "external" / "course-navigator")
        candidates.append(self.workspace_root.parent / "course-navigator")
        candidates.append(Path("C:/dev/course-navigator"))

        for c in candidates:
            if c.exists() and (c / ".git").exists():
                return c

        return candidates[0] if candidates else self.workspace_root.parent / "course-navigator"

    def _run_git_read_command(self, args: List[str], max_chars: int = 15000) -> Dict[str, Any]:
        """安全な読取専用 Git コマンドを実行する"""
        if not (self._repo_path.exists() and (self._repo_path / ".git").exists()):
            return {
                "success": False,
                "error": f"実装リポジトリが見つかりません: {self._repo_path}",
                "output": "",
            }

        cmd = ["git", "-C", str(self._repo_path)] + args
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
            )
            if result.returncode != 0:
                return {
                    "success": False,
                    "error": result.stderr.strip() or f"Git command failed with exit code {result.returncode}",
                    "output": "",
                }

            out = result.stdout
            truncated = False
            if len(out) > max_chars:
                out = out[:max_chars] + f"\n\n... [出力が {max_chars} 文字を超えたため切り詰められました。path 引数で対象ファイルを絞り込んでください] ..."
                truncated = True

            return {
                "success": True,
                "error": None,
                "output": out,
                "truncated": truncated,
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"実行時例外: {e}",
                "output": "",
            }

    def register(self, server: MCPServer) -> None:
        """MCPServer インスタンスへ Git 照会ツールを登録する"""

        @server.tool(
            name="git_list_branches",
            description="実装リポジトリのローカルおよびリモートブランチ一覧を取得する",
        )
        def git_list_branches() -> dict:
            cmd_res = self._run_git_read_command(["branch", "-a"])
            if not cmd_res["success"]:
                return cmd_res

            branches = []
            for line in cmd_res["output"].splitlines():
                line = line.strip()
                if not line or "->" in line:
                    continue
                is_current = line.startswith("*")
                name = line.lstrip("* ").strip()
                branches.append({"name": name, "is_current": is_current})

            return {
                "success": True,
                "repo_path": str(self._repo_path),
                "branches": branches,
            }

        @server.tool(
            name="git_inspect_diff",
            description=(
                "2つのブランチ間（またはコミット間）の差分 (git diff) を取得する。"
                "例: branch_a='test/ingestion-nagasaki', branch_b='dev/ingestion-kansai'。"
                "stat_only=True でファイル名と変更行数サマリーのみを取得可能。"
            ),
        )
        def git_inspect_diff(
            branch_a: str,
            branch_b: str,
            path: Optional[str] = None,
            stat_only: bool = False,
        ) -> dict:
            args = ["diff"]
            if stat_only:
                args.append("--stat")
            args.append(f"{branch_a}..{branch_b}")
            if path:
                args.extend(["--", path])

            res = self._run_git_read_command(args)
            res["branch_a"] = branch_a
            res["branch_b"] = branch_b
            res["path"] = path
            return res

        @server.tool(
            name="git_show_commit",
            description="指定したコミットのコミットメッセージ・変更差分 (git show) を取得する",
        )
        def git_show_commit(commit_hash: str, stat_only: bool = False) -> dict:
            args = ["show"]
            if stat_only:
                args.append("--stat")
            args.append(commit_hash)

            res = self._run_git_read_command(args)
            res["commit_hash"] = commit_hash
            return res

        @server.tool(
            name="git_inspect_file_at_commit",
            description="特定のコミットまたはブランチ時点の特定ファイル内容 (git show <ref>:<path>) を取得する",
        )
        def git_inspect_file_at_commit(ref: str, file_path: str) -> dict:
            # git show <ref>:<path>
            # Windows パス区切りをスラッシュに正規化
            norm_path = file_path.replace("\\", "/")
            args = ["show", f"{ref}:{norm_path}"]
            res = self._run_git_read_command(args)
            res["ref"] = ref
            res["file_path"] = norm_path
            return res

        @server.tool(
            name="git_search_commits",
            description="コミットメッセージからキーワードに合致するコミット一覧を全ブランチ横断で検索する",
        )
        def git_search_commits(query: str, max_results: int = 15) -> dict:
            args = [
                "log",
                "--all",
                f"-n{max_results}",
                f"--grep={query}",
                "--date=short",
                "--pretty=format:%h - %ad: %s (%an)",
            ]
            res = self._run_git_read_command(args)
            commits = [line.strip() for line in res["output"].splitlines() if line.strip()]
            return {
                "success": res["success"],
                "query": query,
                "count": len(commits),
                "commits": commits,
            }
