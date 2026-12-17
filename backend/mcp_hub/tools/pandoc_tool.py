"""backend.mcp_hub.tools.pandoc_tool - Build MCP 学術組版・ページ数バジェット検査ツール

仕様準拠:
  - ADR-0001: Pandocと学会公式Wordテンプレートによる自動組版パイプラインの採用
  - ADR-0002: Inside-Out執筆戦略とカンバン式排他制御 (Task Board) の採用
"""

from __future__ import annotations

import yaml

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from backend.mcp_hub.tools.base import BaseTool


class PandocTool(BaseTool):
    """学術組版 (LaTeX / PDF) 生成物の検査、ビルドトリガー、およびページ数バジェット算定ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        from backend.engine.context.project_context import get_default_paper_ids

        def_proj, def_pap = get_default_paper_ids(self.workspace_root)
        default_paper = (
            self.workspace_root / "projects" / def_proj / "papers" / def_pap
            if def_proj and def_pap
            else None
        )
        if (self.workspace_root / "config" / "target_conf.yaml").exists():
            self.dist_dir = self.workspace_root / "dist"
            self.config_path = self.workspace_root / "config" / "target_conf.yaml"
        elif default_paper and (default_paper / "paper.yaml").exists():
            self.dist_dir = default_paper / "dist"
            self.config_path = default_paper / "paper.yaml"
        else:
            self.dist_dir = self.workspace_root / "dist"
            self.config_path = self.workspace_root / "config" / "target_conf.yaml"

    def _resolve_paper_paths(
        self,
        project_id: Optional[str] = None,
        paper_id: Optional[str] = None,
        target_dir: Optional[str] = None,
    ) -> tuple[Path, Path, Optional[Path]]:
        """(dist_dir, config_path, src_dir) を解決する。"""
        if project_id and paper_id:
            from backend.engine.context.project_context import resolve_paper_context
            ctx = resolve_paper_context(
                repo_root=self.workspace_root,
                project_id=project_id,
                paper_id=paper_id,
                target_dir=target_dir,
            )
            return ctx.dist_dir, ctx.config_path, ctx.src_dir
        return self.dist_dir, self.config_path, None

    def _get_writing_phase(self, config_path: Optional[Path] = None) -> str:
        cfg = config_path or self.config_path
        if cfg.exists():
            try:
                with open(cfg, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                if data and isinstance(data, dict):
                    return data.get("format_constraints", {}).get("writing_phase", "ideation").lower().strip()
            except Exception:
                pass
        return "ideation"

    def _set_writing_phase(self, phase: str, config_path: Optional[Path] = None) -> bool:
        phase = phase.lower().strip()
        if phase not in ["ideation", "strict"]:
            raise ValueError(f"無効なフェーズ名です: {phase} (ideation または strict を指定してください)")
        cfg = config_path or self.config_path
        if cfg.exists():
            try:
                with open(cfg, encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                if "format_constraints" not in data or not isinstance(data["format_constraints"], dict):
                    data["format_constraints"] = {}
                data["format_constraints"]["writing_phase"] = phase
                with open(cfg, "w", encoding="utf-8") as f:
                    yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
                return True
            except Exception:
                pass
        return False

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
                "最新の組版生成物 (.pdf / .tex) の状態 (存在有無、ファイルサイズ、最終更新時刻) を検査する。"
                "target 引数には 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def inspect_draft(
            target: str = "sample",
            format: str = "pdf",
            project_id: Optional[str] = None,
            paper_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            dist_dir, _, _ = self._resolve_paper_paths(project_id, paper_id)
            base_name = "sample_draft" if target == "sample" else "paper_draft"
            pdf_file = dist_dir / f"{base_name}.pdf"
            overleaf_tex = dist_dir / f"overleaf_{target}" / "main.tex"
            legacy_tex = dist_dir / f"{base_name}.tex"
            tex_file = overleaf_tex if overleaf_tex.exists() else legacy_tex

            stat_target = tex_file if (format == "tex" and tex_file.exists()) else pdf_file
            exists = pdf_file.exists() or tex_file.exists()

            size_kb = 0.0
            mtime = ""
            if stat_target.exists():
                st = stat_target.stat()
                size_kb = round(st.st_size / 1024, 2)
                mtime = datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()
            elif tex_file.exists():
                st = tex_file.stat()
                size_kb = round(st.st_size / 1024, 2)
                mtime = datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()

            return {
                "exists": exists,
                "target": target,
                "filename": stat_target.name,
                "file_path": str(stat_target),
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
                },
                "message": (
                    f"最新成果物を確認しました: PDF={'あり' if pdf_file.exists() else 'なし'}, "
                    f"TeX={'あり' if tex_file.exists() else 'なし'}"
                ),
            }

        @server.tool(
            name="pandoc_check_page_budget",
            description=(
                "原稿ディレクトリ (デフォルト: 'sample_src') の純粋文字数および図・表・数式点数を集計し、"
                "情報処理学会 6ページ制限に対するバジェット健全度を算出する。"
                "phase 引数に 'ideation' (アイデア発散フェーズ) または 'strict' (厳格バジェットフェーズ) を指定可能。"
            ),
        )
        def check_page_budget(
            target_dir: str = "sample_src",
            phase: Optional[str] = None,
            project_id: Optional[str] = None,
            paper_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            _, cfg_path, resolved_src = self._resolve_paper_paths(project_id, paper_id, target_dir=target_dir)
            current_phase = (phase or self._get_writing_phase(cfg_path)).lower().strip()
            src_path = resolved_src if resolved_src is not None else (self.workspace_root / target_dir)
            if not src_path.exists() and target_dir in {"sample_src", "src"}:
                from backend.engine.context.project_context import get_default_paper_ids

                def_proj, def_pap = get_default_paper_ids(self.workspace_root)
                if def_proj and def_pap:
                    sub = "drafts" if target_dir == "sample_src" else "src"
                    alt = self.workspace_root / "projects" / def_proj / "papers" / def_pap / sub
                    if alt.exists():
                        src_path = alt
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
                    m = re.search(r"abstract:\s*\|\s*(.*?)(?=\n[a-zA-Z0-9_\-]+:|\Z)", cleaned, flags=re.DOTALL)
                    if m:
                        cleaned = m.group(1)

                # Mermaid ブロックの図カウントと本文文字数からの除外
                mermaid_blocks = re.findall(r"```mermaid(?:\s*\{([^}]*)\})?[ \t]*\r?\n[\s\S]*?\r?\n```", cleaned)
                mermaid_figs = len(mermaid_blocks)
                wide_mermaid_figs = sum(1 for attr in mermaid_blocks if ".wide" in attr)
                cleaned_for_chars = re.sub(r"```mermaid[\s\S]*?```", "", cleaned)

                pure_chars = len(re.sub(r"\s+", "", cleaned_for_chars))
                lines = len(cleaned.splitlines())

                # ラベルカウント
                figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\}", cleaned_for_chars)) + mermaid_figs
                wide_figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\.wide[^}]*\}", cleaned_for_chars)) + wide_mermaid_figs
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

            # 文献数 (citation_mode に連動)
            from backend.mcp_hub.tools.bibtex_tool import resolve_active_bib_path
            bib_path = resolve_active_bib_path(self.workspace_root)
            bib_count = len(re.findall(r"@\w+\{", bib_path.read_text(encoding="utf-8"))) if bib_path.exists() else 14

            # 学会プロファイルに基づく幾何学物理行数モデル
            from backend.engine.context.society_profile import load_society_profile
            profile = load_society_profile(self.workspace_root)
            chars_per_line = profile.chars_per_line
            text_lines = total_chars / chars_per_line
            header_lines = profile.header_lines
            ref_lines = bib_count * profile.ref_lines_per_entry
            heading_lines = (sec_count * profile.sec_heading_lines) + (subsec_count * profile.subsec_heading_lines)
            fig_lines = (fig_count * profile.fig_lines) + (wide_fig_count * profile.wide_fig_lines)
            tbl_lines = (tbl_count * profile.tbl_lines) + (wide_tbl_count * profile.wide_tbl_lines)
            eq_lines = eq_count * profile.eq_lines

            total_physical_lines = text_lines + header_lines + ref_lines + heading_lines + fig_lines + tbl_lines + eq_lines
            est_pages = round(total_physical_lines / profile.lines_per_page, 2)
            page_limit = float(profile.max_pages)
            max_lines = profile.max_lines

            is_ideation = current_phase == "ideation"
            if est_pages > page_limit:
                status = "超過 (OVER_BUDGET)"
                phase_status = "発散記述中 (IDEATION_DRAFT)" if is_ideation else "超過 (OVER_BUDGET)"
            elif est_pages < profile.min_recommended_pages:
                status = "不足 (UNDER_BUDGET)"
                phase_status = "アイデア構築中 (IDEATION_IN_PROGRESS)" if is_ideation else "不足 (UNDER_BUDGET)"
            else:
                status = "適正 (ON_TRACK)"
                phase_status = "適正 (ON_TRACK)"

            if is_ideation:
                msg = (
                    f"[Ideation Phase: アイデア優先] 推定 {est_pages} ページ / 目安 {page_limit} ページ "
                    f"(物理行数 {round(total_physical_lines, 1)}/{max_lines}行) - バジェット超過による減点は無効化されています。アイデアの充実・具体化を継続してください。"
                )
            else:
                msg = f"推定 {est_pages} ページ / 上限 {page_limit} ページ (物理行数 {round(total_physical_lines, 1)}/{max_lines}行) - 判定: {status}"

            return {
                "success": True,
                "phase": current_phase,
                "phase_status": phase_status,
                "is_strictly_enforced": not is_ideation,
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
                "message": msg,
            }

        @server.tool(
            name="pandoc_get_writing_phase",
            description="現在の論文執筆フェーズ ('ideation' または 'strict') を取得する。",
        )
        def get_writing_phase(project_id: Optional[str] = None, paper_id: Optional[str] = None) -> Dict[str, Any]:
            _, cfg_path, _ = self._resolve_paper_paths(project_id, paper_id)
            phase = self._get_writing_phase(cfg_path)
            return {
                "success": True,
                "phase": phase,
                "is_ideation": phase == "ideation",
                "description": (
                    "アイデア発散フェーズ (文字数制限なし・減点対象外)"
                    if phase == "ideation"
                    else "文字数厳格判定フェーズ (6ページ制限・バジェット厳格収束)"
                ),
            }

        @server.tool(
            name="pandoc_set_writing_phase",
            description="論文執筆フェーズを切り替える (phase: 'ideation' または 'strict')。",
        )
        def set_writing_phase(
            phase: str,
            project_id: Optional[str] = None,
            paper_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            try:
                _, cfg_path, _ = self._resolve_paper_paths(project_id, paper_id)
                ok = self._set_writing_phase(phase, cfg_path)
                current = self._get_writing_phase(cfg_path)
                return {
                    "success": ok,
                    "phase": current,
                    "message": f"執筆フェーズを '{current}' に更新しました。",
                }
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                }

        @server.tool(
            name="pandoc_build_draft",
            description=(
                "学術組版 (LaTeX Migration Pipeline) を実行して中間LaTeX (.tex) および 学会準拠2段組PDF (.pdf) を生成する。"
                "target 引数に 'sample' (サンプル原稿) または 'paper' (本番原稿) を指定する。"
            ),
        )
        def build_draft(
            target: str = "sample",
            project_id: Optional[str] = None,
            paper_id: Optional[str] = None,
        ) -> Dict[str, Any]:
            try:
                from backend.engine.build.build_latex import build_pipeline
                build_res = build_pipeline(target=target, project_id=project_id, paper_id=paper_id)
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
