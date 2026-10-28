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
    """学術組版 (LaTeX / PDF / Word) 生成物の検査、ビルドトリガー、およびページ数バジェット算定ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.dist_dir = self.workspace_root / "dist"

    @property
    def name(self) -> str:
        return "pandoc_tool"

    @property
    def description(self) -> str:
        return (
            "情報処理学会(IPSJ) 学術組版生成物 (dist/paper_draft.pdf, dist/paper_draft.tex, dist/sample_draft.pdf) の状態検査、"
            "原稿の文字数・物理行数に基づく6Pページ数バジェット判定、"
            "および LaTeX Migration パイプライン (Markdown -> 中間LaTeX -> 2段組PDF) による組版ビルドトリガーを行う。"
        )

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="pandoc_inspect_draft",
            description=(
                "最新の組版生成物 (.pdf / .tex / .docx) の状態 (存在有無、ファイルサイズ、最終更新時刻) を検査する。"
                "target 引数には 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def inspect_draft(target: str = "sample", format: str = "pdf") -> Dict[str, Any]:
            base_name = "sample_draft" if target == "sample" else "paper_draft"
            docx_file = self.dist_dir / f"{base_name}.docx"
            pdf_file = self.dist_dir / f"{base_name}.pdf"
            tex_file = self.dist_dir / f"{base_name}.tex"

            # 後方互換性のため filename は docx_file.name を返しつつ、pdf/tex の状態も完全レポート
            stat_target = pdf_file if (format == "pdf" and pdf_file.exists()) else docx_file
            exists = stat_target.exists() or docx_file.exists() or pdf_file.exists()

            size_kb = 0.0
            mtime = ""
            if stat_target.exists():
                st = stat_target.stat()
                size_kb = round(st.st_size / 1024, 2)
                mtime = datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()
            elif docx_file.exists():
                st = docx_file.stat()
                size_kb = round(st.st_size / 1024, 2)
                mtime = datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()

            return {
                "exists": exists,
                "target": target,
                "filename": docx_file.name,
                "file_path": str(docx_file),
                "size_kb": size_kb,
                "last_modified": mtime,
                "artifacts": {
                    "pdf": {
                        "exists": pdf_file.exists(),
                        "path": str(pdf_file),
                        "size_kb": round(pdf_file.stat().st_size / 1024, 2) if pdf_file.exists() else 0.0,
                    },
                    "tex": {
                        "exists": tex_file.exists(),
                        "path": str(tex_file),
                        "size_kb": round(tex_file.stat().st_size / 1024, 2) if tex_file.exists() else 0.0,
                    },
                    "docx": {
                        "exists": docx_file.exists(),
                        "path": str(docx_file),
                        "size_kb": round(docx_file.stat().st_size / 1024, 2) if docx_file.exists() else 0.0,
                    },
                },
                "message": (
                    f"最新成果物を確認しました: PDF={'あり' if pdf_file.exists() else 'なし'}, "
                    f"TeX={'あり' if tex_file.exists() else 'なし'}, Docx={'あり' if docx_file.exists() else 'なし'}"
                ),
            }

        @server.tool(
            name="pandoc_check_page_budget",
            description=(
                "原稿ディレクトリ (デフォルト: 'sample_src') の純粋文字数および図・表・数式点数を集計し、"
                "情報処理学会 6ページ制限に対するバジェット健全度 (適正 / 不足 / 超過) を幾何学モデルに基づき算出する。"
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
            wide_fig_count = 0
            tbl_count = 0
            wide_tbl_count = 0
            eq_count = 0
            sec_count = 0
            subsec_count = 0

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
                figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\}", cleaned))
                wide_figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\.wide[^}]*\}", cleaned))
                figs_std = figs - wide_figs

                tbls = len(re.findall(r"Table:.*?\{#[^}]*\}", cleaned))
                wide_tbls = len(re.findall(r"Table:.*?\{#[^}]*\.wide[^}]*\}", cleaned))
                tbls_std = tbls - wide_tbls

                eqs = len(re.findall(r"\$\$[\s\S]*?\$\$", cleaned))
                secs = len(re.findall(r"^#\s+(?!#)", cleaned, flags=re.MULTILINE))
                subsecs = len(re.findall(r"^##\s+(?!#)", cleaned, flags=re.MULTILINE))

                fig_count += figs_std
                wide_fig_count += wide_figs
                tbl_count += tbls_std
                wide_tbl_count += wide_tbls
                eq_count += eqs
                sec_count += secs
                subsec_count += subsecs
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

            # 文献数
            bib_path = self.workspace_root / "bib" / "references.bib"
            bib_count = len(re.findall(r"@\w+\{", bib_path.read_text(encoding="utf-8"))) if bib_path.exists() else 14

            # ADR-0012 幾何学物理行数モデル (1行26文字、段落末尾空き率約12%考慮 → 実効約22.9文字/行)
            chars_per_line = 26.0 * 0.88
            text_lines = total_chars / chars_per_line
            header_lines = 35.0
            ref_lines = bib_count * 2.5
            heading_lines = (sec_count * 3.5) + (subsec_count * 2.5)
            fig_lines = (fig_count * 13.0) + (wide_fig_count * 28.0)
            tbl_lines = (tbl_count * 11.0) + (wide_tbl_count * 22.0)
            eq_lines = eq_count * 3.0

            total_physical_lines = text_lines + header_lines + ref_lines + heading_lines + fig_lines + tbl_lines + eq_lines
            est_pages = round(total_physical_lines / 94.0, 2)
            page_limit = 6.0

            if est_pages > page_limit:
                status = "超過 (OVER_BUDGET)"
            elif est_pages < 4.8:
                status = "不足 (UNDER_BUDGET)"
            else:
                status = "適正 (ON_TRACK)"

            return {
                "success": True,
                "target_dir": target_dir,
                "total_chars": total_chars,
                "total_lines": total_lines,
                "physical_lines": round(total_physical_lines, 1),
                "elements": {
                    "figures": fig_count + wide_fig_count,
                    "tables": tbl_count + wide_tbl_count,
                    "equations": eq_count,
                    "references": bib_count,
                },
                "estimated_pages": est_pages,
                "page_limit": page_limit,
                "status": status,
                "chapters": chapter_stats,
                "message": f"推定 {est_pages} ページ / 上限 {page_limit} ページ (物理行数 {round(total_physical_lines, 1)}/564行) - 判定: {status}",
            }

        @server.tool(
            name="pandoc_build_draft",
            description=(
                "学術組版 (LaTeX Migration Pipeline) を実行して中間LaTeX (.tex) および 学会準拠2段組PDF (.pdf) を生成する。"
                "target 引数に 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def build_draft(target: str = "sample") -> Dict[str, Any]:
            try:
                from scripts.build_latex import build_pipeline
                build_res = build_pipeline(target=target)
                if build_res.get("success"):
                    return {
                        "success": True,
                        "target": target,
                        "tex_path": build_res["tex_path"],
                        "pdf_path": build_res["pdf_path"],
                        "size_kb": build_res["size_kb"],
                        "docker_active": True,
                        "message": f"LaTeX 組版ビルドが正常完了しました: {Path(build_res['pdf_path']).name} ({build_res['size_kb']} KB)",
                    }
                else:
                    tex_name = Path(build_res["tex_path"]).name if build_res.get("tex_path") else "tex"
                    return {
                        "success": False,
                        "target": target,
                        "tex_path": build_res.get("tex_path"),
                        "pdf_path": None,
                        "docker_active": False,
                        "error": build_res.get("error"),
                        "message": (
                            f"中間LaTeX ({tex_name}) は生成されましたが、"
                            "Docker Desktop が起動していないため PDF 組版を停止しました。Docker Desktop を起動して再実行してください。"
                        ),
                    }
            except Exception as e:
                return {
                    "success": False,
                    "target": target,
                    "error": str(e),
                    "message": f"組版プロセスの実行中に例外が発生しました: {e}",
                }
