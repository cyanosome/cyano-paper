"""backend/api/routers/comments.py - レビューコメント・スレッド返信・解決管理エンドポイント"""
from __future__ import annotations

from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from backend.api.auth import require_paper_access
from backend.api.db import ReviewDatabase
from backend.api.schemas import (
    CommentCreate,
    CommentOut,
    CommentStatusUpdate,
    ReplyCreate,
    ReplyOut,
)

router = APIRouter(tags=["comments"], dependencies=[Depends(require_paper_access)])


def _get_db(request: Request) -> ReviewDatabase:
    return request.app.state.db


@router.get("/projects/{project_id}/papers/{paper_id}/comments", response_model=List[CommentOut])
def list_comments(
    project_id: str,
    paper_id: str,
    request: Request,
    chapter_file: Optional[str] = Query(default=None),
    status_filter: Optional[Literal["open", "resolved"]] = Query(default=None, alias="status"),
) -> List[CommentOut]:
    db = _get_db(request)
    rows = db.list_comments(project_id, paper_id, chapter_file=chapter_file, status_filter=status_filter)
    return [CommentOut(**r) for r in rows]


@router.post(
    "/projects/{project_id}/papers/{paper_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_comment(
    project_id: str,
    paper_id: str,
    payload: CommentCreate,
    request: Request,
) -> CommentOut:
    db = _get_db(request)
    created = db.create_comment(
        project_id=project_id,
        paper_id=paper_id,
        chapter_file=payload.chapter_file,
        line_start=payload.line_start,
        line_end=payload.line_end,
        selected_text=payload.selected_text,
        author_name=payload.author_name,
        body=payload.body,
    )
    return CommentOut(**created)


@router.patch("/projects/{project_id}/papers/{paper_id}/comments/{comment_id}", response_model=CommentOut)
def update_comment_status(
    project_id: str,
    paper_id: str,
    comment_id: str,
    payload: CommentStatusUpdate,
    request: Request,
) -> CommentOut:
    db = _get_db(request)
    updated = db.update_comment_status(project_id, paper_id, comment_id, payload.status)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    return CommentOut(**updated)


@router.post(
    "/projects/{project_id}/papers/{paper_id}/comments/{comment_id}/replies",
    response_model=ReplyOut,
    status_code=status.HTTP_201_CREATED,
)
def add_reply(
    project_id: str,
    paper_id: str,
    comment_id: str,
    payload: ReplyCreate,
    request: Request,
) -> ReplyOut:
    db = _get_db(request)
    reply = db.add_reply(project_id, paper_id, comment_id, payload.author_name, payload.body)
    if reply is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent comment not found.")
    return ReplyOut(**reply)
