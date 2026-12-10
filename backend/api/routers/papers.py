"""backend/api/routers/papers.py - プロジェクト・論文・Markdown・監査・PDF エンドポイント"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import List, Optional

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from backend.api.auth import require_review_token
from backend.api.schemas import (
    AuditFindingOut,
    AuditResponse,
    BuildResponse,
    ChapterContentResponse,
    ChapterInfo,
    ChapterUpdateRequest,
    ChapterUpdateResponse,
    PaperDetail,
    PaperRef,
    ProjectSummary,
)
from backend.engine.audit.audit_paper import PaperAuditor
from backend.engine.build.build_latex import build_pipeline
from backend.engine.context.project_context import PaperContext, resolve_paper_context

router = APIRouter(tags=["papers"], dependencies=[Depends(require_review_token)])


def _get_workspace_root(request: Request) -> Path:
    return Path(request.app.state.workspace_root).resolve()


def _resolve_ctx(root: Path, project_id: str, paper_id: str) -> PaperContext:
    p_dir = root / "projects" / project_id / "papers" / paper_id
    if not p_dir.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Paper not found: {project_id}/{paper_id}")
    return resolve_paper_context(repo_root=root, project_id=project_id, paper_id=paper_id)


def _safe_chapter_path(ctx: PaperContext, chapter_file: str) -> Path:
    if not chapter_file or Path(chapter_file).name != chapter_file or not chapter_file.endswith(".md"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid chapter file name.")
    target = (ctx.src_dir / chapter_file).resolve()
    src_resolved = ctx.src_dir.resolve()
    if src_resolved not in target.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal is not allowed.")
    return target


def _find_pdf_path(ctx: PaperContext) -> Optional[Path]:
    order = (
        ("sample_draft.pdf", "paper_draft.pdf")
        if ctx.src_dir.name == "drafts"
        else ("paper_draft.pdf", "sample_draft.pdf")
    )
    for name in order:
        cand = ctx.dist_dir / name
        if cand.exists():
            return cand
    return None


def _run_audit_for_ctx(root: Path, ctx: PaperContext) -> AuditResponse:
    auditor = PaperAuditor(
        repo_root=root,
        project_id=ctx.project_id,
        paper_id=ctx.paper_id,
        target_dir=ctx.src_dir.name,
    )
    auditor.run_audit()
    data = json.loads(auditor.to_json_report())
    return AuditResponse(
        summary=data["summary"],
        chapters=data["chapters"],
        findings=[AuditFindingOut(**f) for f in data["findings"]],
    )


def _read_paper_title(ctx: PaperContext) -> str:
    if ctx.anchor_path.exists():
        try:
            anc = json.loads(ctx.anchor_path.read_text(encoding="utf-8"))
            title = anc.get("paper_metadata", {}).get("title_ja") or anc.get("paper_metadata", {}).get("title_en")
            if title:
                return str(title)
        except Exception:
            pass
    return ctx.paper_id or "untitled"


@router.get("/projects", response_model=List[ProjectSummary])
def list_projects(request: Request) -> List[ProjectSummary]:
    root = _get_workspace_root(request)
    projects_dir = root / "projects"
    if not projects_dir.exists():
        return []

    out: List[ProjectSummary] = []
    for p_dir in sorted(projects_dir.iterdir()):
        if not p_dir.is_dir():
            continue
        proj_id = p_dir.name
        proj_name = proj_id
        proj_yaml = p_dir / "project.yaml"
        if proj_yaml.exists():
            try:
                ydata = yaml.safe_load(proj_yaml.read_text(encoding="utf-8")) or {}
                if isinstance(ydata, dict) and ydata.get("name"):
                    proj_name = str(ydata["name"])
            except Exception:
                pass

        papers_dir = p_dir / "papers"
        paper_refs: List[PaperRef] = []
        if papers_dir.exists():
            for pap in sorted(papers_dir.iterdir()):
                if not pap.is_dir():
                    continue
                ctx = resolve_paper_context(repo_root=root, project_id=proj_id, paper_id=pap.name)
                paper_refs.append(
                    PaperRef(
                        project_id=proj_id,
                        paper_id=pap.name,
                        title=_read_paper_title(ctx),
                        society=ctx.society,
                        writing_phase=ctx.writing_phase,
                    )
                )
        out.append(ProjectSummary(project_id=proj_id, name=proj_name, papers=paper_refs))
    return out


@router.get("/projects/{project_id}/papers/{paper_id}", response_model=PaperDetail)
def get_paper_detail(project_id: str, paper_id: str, request: Request) -> PaperDetail:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    chapters = [
        ChapterInfo(
            file_name=c.file_name,
            title=c.title,
            role=c.role,
            min_chars=c.min_chars,
            max_chars=c.max_chars,
            target_page=c.target_page,
            exists=(ctx.src_dir / c.file_name).exists(),
        )
        for c in ctx.chapters
    ]
    return PaperDetail(
        project_id=project_id,
        paper_id=paper_id,
        title=_read_paper_title(ctx),
        society=ctx.society,
        writing_phase=ctx.writing_phase,
        citation_mode=ctx.citation_mode,
        max_pages=ctx.max_pages,
        pdf_available=_find_pdf_path(ctx) is not None,
        chapters=chapters,
    )


@router.get("/projects/{project_id}/papers/{paper_id}/files/{chapter_file}", response_model=ChapterContentResponse)
def get_chapter_file(project_id: str, paper_id: str, chapter_file: str, request: Request) -> ChapterContentResponse:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    target = _safe_chapter_path(ctx, chapter_file)
    if not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Chapter file not found: {chapter_file}")
    content = target.read_text(encoding="utf-8")
    return ChapterContentResponse(
        project_id=project_id,
        paper_id=paper_id,
        chapter_file=chapter_file,
        content=content,
        line_count=len(content.splitlines()),
    )


@router.put("/projects/{project_id}/papers/{paper_id}/files/{chapter_file}", response_model=ChapterUpdateResponse)
def update_chapter_file(
    project_id: str,
    paper_id: str,
    chapter_file: str,
    payload: ChapterUpdateRequest,
    request: Request,
) -> ChapterUpdateResponse:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    target = _safe_chapter_path(ctx, chapter_file)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")

    audit_res = _run_audit_for_ctx(root, ctx) if payload.run_audit else None
    return ChapterUpdateResponse(saved=True, chapter_file=chapter_file, audit=audit_res)


@router.post("/projects/{project_id}/papers/{paper_id}/audit", response_model=AuditResponse)
def run_paper_audit(project_id: str, paper_id: str, request: Request) -> AuditResponse:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    return _run_audit_for_ctx(root, ctx)


@router.get("/projects/{project_id}/papers/{paper_id}/pdf")
def get_paper_pdf(project_id: str, paper_id: str, request: Request) -> FileResponse:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    pdf_path = _find_pdf_path(ctx)
    if pdf_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compiled PDF not found. Run build first.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
        content_disposition_type="inline",
    )


@router.post("/projects/{project_id}/papers/{paper_id}/build", response_model=BuildResponse)
def build_paper_pdf(project_id: str, paper_id: str, request: Request) -> BuildResponse:
    root = _get_workspace_root(request)
    ctx = _resolve_ctx(root, project_id, paper_id)
    target = "sample" if ctx.src_dir.name == "drafts" else "paper"
    res = build_pipeline(target=target, project_id=project_id, paper_id=paper_id)
    return BuildResponse(
        success=bool(res.get("success")),
        pdf_available=_find_pdf_path(ctx) is not None,
        message=str(res.get("message") or ""),
        size_kb=float(res.get("size_kb") or 0.0),
    )
