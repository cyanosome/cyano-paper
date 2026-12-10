"""backend/api/schemas.py - Web API Pydantic リクエスト/レスポンスモデル"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class PaperRef(BaseModel):
    project_id: str
    paper_id: str
    title: str
    society: str
    writing_phase: str


class ProjectSummary(BaseModel):
    project_id: str
    name: str
    papers: List[PaperRef]


class ChapterInfo(BaseModel):
    file_name: str
    title: str
    role: str
    min_chars: int
    max_chars: int
    target_page: float
    exists: bool


class PaperDetail(BaseModel):
    project_id: str
    paper_id: str
    title: str
    society: str
    writing_phase: str
    citation_mode: str
    max_pages: int
    pdf_available: bool
    chapters: List[ChapterInfo]


class ChapterContentResponse(BaseModel):
    project_id: str
    paper_id: str
    chapter_file: str
    content: str
    line_count: int


class ChapterUpdateRequest(BaseModel):
    content: str
    run_audit: bool = True


class AuditFindingOut(BaseModel):
    severity: str
    category: str
    file: str
    line: Optional[int] = None
    message: str
    snippet: str = ""


class AuditResponse(BaseModel):
    summary: Dict[str, Any]
    chapters: List[Dict[str, Any]]
    findings: List[AuditFindingOut]


class ChapterUpdateResponse(BaseModel):
    saved: bool
    chapter_file: str
    audit: Optional[AuditResponse] = None


class BuildResponse(BaseModel):
    success: bool
    pdf_available: bool
    message: str
    size_kb: float = 0.0


class ReplyCreate(BaseModel):
    author_name: str = Field(..., min_length=1, max_length=80)
    body: str = Field(..., min_length=1, max_length=4000)


class ReplyOut(BaseModel):
    id: str
    comment_id: str
    author_name: str
    body: str
    created_at: str


class CommentCreate(BaseModel):
    chapter_file: str = Field(..., min_length=1, max_length=120)
    line_start: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    selected_text: str = Field(default="", max_length=2000)
    author_name: str = Field(..., min_length=1, max_length=80)
    body: str = Field(..., min_length=1, max_length=4000)


class CommentStatusUpdate(BaseModel):
    status: Literal["open", "resolved"]


class CommentOut(BaseModel):
    id: str
    project_id: str
    paper_id: str
    chapter_file: str
    line_start: int
    line_end: int
    selected_text: str
    author_name: str
    body: str
    status: Literal["open", "resolved"]
    created_at: str
    updated_at: str
    replies: List[ReplyOut] = Field(default_factory=list)
