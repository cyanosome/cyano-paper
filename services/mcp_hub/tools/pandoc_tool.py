"""services.mcp_hub.tools.pandoc_tool - Build MCP 学術組版・ページ数バジェット検査ツール

仕様準拠:
  - ADR-0001: Pandocと学会公式Wordテンプレートによる自動組版パイプラインの採用
  - ADR-0002: Inside-Out執筆戦略とカンバン式排他制御 (Task Board) の採用
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.base import BaseTool


class PandocTool(BaseTool):
    """Word 組版生成物の検査、ビルドトリガー、およびページ数バジェット算定ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.dist_dir = self.workspace_root / "dist"

    @property
    def name(self) -> str:
        return "pandoc_tool"

    @property
    def description(self) -> str:
        return (
            "学術組版生成物 (dist/paper_draft.docx, dist/sample_draft.docx) の状態検査、"
            "原稿の文字数・図表数に基づくページ数バジェット (最大6P厳格制約) 判定、"
            "および Docker / ローカル Pandoc による Word 組版ビルドトリガーを行う。"
        )

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="pandoc_inspect_draft",
            description=(
                "最新の組版生成物 (.docx) の状態 (存在有無、ファイルサイズ、最終更新時刻) を検査する。"
                "target 引数には 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def inspect_draft(target: str = "sample") -> Dict[str, Any]:
            filename = "sample_draft.docx" if target == "sample" else "paper_draft.docx"
            file_path = self.dist_dir / filename

            if not file_path.exists():
                return {
                    "exists": False,
                    "target": target,
                    "filename": filename,
                    "file_path": str(file_path),
                    "message": f"生成物 '{filename}' はまだビルドされていません。",
                }

            stat = file_path.stat()
            size_kb = round(stat.st_size / 1024, 2)
            mtime = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()

            return {
                "exists": True,
                "target": target,
                "filename": filename,
                "file_path": str(file_path),
                "size_kb": size_kb,
                "last_modified": mtime,
                "message": f"生成物 '{filename}' ({size_kb} KB, 最終更新: {mtime}) を確認しました。",
            }

        @server.tool(
            name="pandoc_check_page_budget",
            description=(
                "原稿ディレクトリ (デフォルト: 'sample_src') の純粋文字数および図・表・数式点数を集計し、"
                "情報処理学会 6ページ制限に対するバジェット健全度 (適正 / 不足 / 超過) を算出する。"
            ),
        )
        def check_page_budget(target_dir: str = "sample_src") -> Dict[str, Any]:
            src_path = self.workspace_root / target_dir
            if not src_path.exists():
                return {
                    "success": False,
                    "error": f"原稿ディレクトリが見つかりません: {src_path}",
                }

            md_files = sorted(list(src_path.glob("*.md")))
            total_chars = 0
            total_lines = 0
            fig_count = 0
            tbl_count = 0
            eq_count = 0

            chapter_stats: List[Dict[str, Any]] = []

            for f in md_files:
                text = f.read_text(encoding="utf-8")
                # コメント除去
                cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
                # frontmatter 除去 (abstract のみ残す)
                if f.name.startswith("00_"):
                    m = re.search(r"abstract:\s*\|\s*(.*?)(?=\n[a-zA-Z0-9_\-]+:|\z)", cleaned, flags=re.DOTALL)
                    if m:
                        cleaned = m.group(1)

                pure_chars = len(re.sub(r"\s+", "", cleaned))
                lines = len(cleaned.splitlines())

                # ラベルカウント
                figs = len(re.findall(r"\{#fig:[a-zA-Z0-9_\-:]+\}", cleaned))
                tbls = len(re.findall(r"\{#tbl:[a-zA-Z0-9_\-:]+\}", cleaned))
                eqs = len(re.findall(r"\{#eq:[a-zA-Z0-9_\-:]+\}", cleaned))

                fig_count += figs
                tbl_count += tbls
                eq_count += eqs
                total_chars += pure_chars
                total_lines += lines

                chapter_stats.append(
                    {
                        "file": f.name,
                        "chars": pure_chars,
                        "lines": lines,
                        "figures": figs,
                        "tables": tbls,
                        "equations": eqs,
                    }
                )

            # ページ数換算 (1ページあたり約 1,800 文字、図表1点あたり約 0.25 ページ分換算)
            text_pages = total_chars / 1800.0
            elements_pages = (fig_count + tbl_count) * 0.25
            est_pages = round(text_pages + elements_pages, 2)

            page_limit = 6.0
            if est_pages > page_limit:
                status = "超過 (OVER_BUDGET)"
            elif est_pages < 4.0:
                status = "不足 (UNDER_BUDGET)"
            else:
                status = "適正 (ON_TRACK)"

            return {
                "success": True,
                "target_dir": target_dir,
                "total_chars": total_chars,
                "total_lines": total_lines,
                "elements": {
                    "figures": fig_count,
                    "tables": tbl_count,
                    "equations": eq_count,
                },
                "estimated_pages": est_pages,
                "page_limit": page_limit,
                "status": status,
                "chapters": chapter_stats,
                "message": f"推定 {est_pages} ページ / 上限 {page_limit} ページ - 判定: {status}",
            }

        @server.tool(
            name="pandoc_build_draft",
            description=(
                "学術組版を実行して Word 文書 (.docx) を生成する。"
                "target 引数に 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def build_draft(target: str = "sample") -> Dict[str, Any]:
            cmd_arg = "build-sample" if target == "sample" else "build"
            try:
                # Docker Compose による組版実行
                result = subprocess.run(
                    ["docker", "compose", "run", "--rm", "pandoc", cmd_arg],
                    cwd=str(self.workspace_root),
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                success = result.returncode == 0
                return {
                    "success": success,
                    "target": target,
                    "returncode": result.returncode,
                    "stdout": result.stdout.strip(),
                    "stderr": result.stderr.strip(),
                    "message": (
                        f"組版ビルドが正常完了しました ({cmd_arg})"
                        if success
                        else f"組版ビルドに失敗しました (exit code {result.returncode})"
                    ),
                }
            except Exception as e:
                return {
                    "success": False,
                    "target": target,
                    "error": str(e),
                    "message": f"組版プロセスの実行中に例外が発生しました: {e}",
                }
