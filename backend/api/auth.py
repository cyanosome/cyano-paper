"""backend/api/auth.py - 共有レビューリンク (案A: REVIEW_ACCESS_TOKEN) 認証"""
from __future__ import annotations

import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException, Query, status


def get_configured_token() -> str:
    return os.environ.get("REVIEW_ACCESS_TOKEN", "").strip()


def require_review_token(
    x_review_token: Optional[str] = Header(default=None, alias="X-Review-Token"),
    token: Optional[str] = Query(default=None),
) -> None:
    """
    REVIEW_ACCESS_TOKEN が設定されている場合のみ、ヘッダまたはクエリパラメータのトークンを検証する。
    未設定時はローカル開発モードとしてアクセスを許可する。
    """
    expected = get_configured_token()
    if not expected:
        return

    provided = (x_review_token or token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing review access token.",
        )
