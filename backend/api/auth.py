"""backend/api/auth.py - ForwardAuth (X-Auth-Request-Email) 認証 & 論文単位認可"""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Optional, Set

import yaml
from fastapi import Header, HTTPException, Query, Request, status


def get_configured_token() -> str:
    return os.environ.get("REVIEW_ACCESS_TOKEN", "").strip()


def is_production_env() -> bool:
    return os.environ.get("ENVIRONMENT", "").strip().lower() == "production"


def get_admin_emails() -> Set[str]:
    raw = os.environ.get("ADMIN_EMAILS", "")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def extract_authenticated_email(
    x_auth_request_email: Optional[str] = Header(default=None, alias="X-Auth-Request-Email"),
    x_forwarded_email: Optional[str] = Header(default=None, alias="X-Forwarded-Email"),
) -> Optional[str]:
    """oauth2-proxy 等が付与する認証済みメールアドレスヘッダを取得する。"""
    email = (x_auth_request_email or x_forwarded_email or "").strip().lower()
    if email:
        return email
    dev_email = os.environ.get("DEV_USER_EMAIL", "").strip().lower()
    if dev_email and not is_production_env():
        return dev_email
    return None


def require_review_token(
    x_review_token: Optional[str] = Header(default=None, alias="X-Review-Token"),
    token: Optional[str] = Query(default=None),
    x_auth_request_email: Optional[str] = Header(default=None, alias="X-Auth-Request-Email"),
    x_forwarded_email: Optional[str] = Header(default=None, alias="X-Forwarded-Email"),
) -> Optional[str]:
    """
    ForwardAuth ヘッダ (X-Auth-Request-Email) または REVIEW_ACCESS_TOKEN を検証する。
    本番環境 (ENVIRONMENT=production) では認証ヘッダまたは有効なトークンが必須。
    """
    email = extract_authenticated_email(x_auth_request_email, x_forwarded_email)
    if email:
        return email

    expected = get_configured_token()
    if expected:
        provided = (x_review_token or token or "").strip()
        if provided and hmac.compare_digest(provided, expected):
            return None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing authentication credentials.",
        )

    if is_production_env():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication header (X-Auth-Request-Email) is required.",
        )

    return None


def load_paper_allowed_emails(workspace_root: Path, project_id: str, paper_id: str) -> Optional[Set[str]]:
    """
    paper.yaml の access.allowed_emails または同階層の access.yaml から許可メールアドレス一覧を読み込む。
    未設定の場合は None を返す。
    """
    paper_dir = workspace_root / "projects" / project_id / "papers" / paper_id
    for filename in ("access.yaml", "paper.yaml"):
        cfg_path = paper_dir / filename
        if not cfg_path.exists():
            continue
        try:
            data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        access_cfg = data.get("access") if filename == "paper.yaml" else data
        if isinstance(access_cfg, dict) and "allowed_emails" in access_cfg:
            emails = access_cfg.get("allowed_emails") or []
            if isinstance(emails, list):
                return {str(e).strip().lower() for e in emails if str(e).strip()}
    return None


def require_paper_access(
    project_id: str,
    paper_id: str,
    request: Request,
    x_review_token: Optional[str] = Header(default=None, alias="X-Review-Token"),
    token: Optional[str] = Query(default=None),
    x_auth_request_email: Optional[str] = Header(default=None, alias="X-Auth-Request-Email"),
    x_forwarded_email: Optional[str] = Header(default=None, alias="X-Forwarded-Email"),
) -> Optional[str]:
    """
    論文単位のアクセス権限を検証する FastAPI 依存関数。
    1. ForwardAuth ヘッダまたはトークンで認証する
    2. paper.yaml / access.yaml の allowed_emails と照合する
    """
    email = require_review_token(
        x_review_token=x_review_token,
        token=token,
        x_auth_request_email=x_auth_request_email,
        x_forwarded_email=x_forwarded_email,
    )

    workspace_root = Path(request.app.state.workspace_root).resolve()
    allowed = load_paper_allowed_emails(workspace_root, project_id, paper_id)

    if email is None:
        # ローカル開発モード（メールヘッダなし）かつ allowed_emails 未設定時のみ許可
        if allowed is not None and len(allowed) > 0:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication header (X-Auth-Request-Email) is required for this paper.",
            )
        return None

    if email in get_admin_emails():
        return email

    if allowed is None:
        if is_production_env():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this paper is not configured for your account.",
            )
        return email

    if email not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this paper.",
        )

    return email
