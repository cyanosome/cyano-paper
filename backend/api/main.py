"""backend/api/main.py - Phase 4 Web レビュー・エディタ API エントリポイント"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.auth import get_configured_token
from backend.api.db import ReviewDatabase
from backend.api.routers.comments import router as comments_router
from backend.api.routers.papers import router as papers_router


def create_app(
    workspace_root: Optional[Path] = None,
    database_url: Optional[str] = None,
) -> FastAPI:
    resolved_root = Path(workspace_root or os.environ.get("WORKSPACE_ROOT", ".")).resolve()
    db = ReviewDatabase(database_url=database_url, workspace_root=resolved_root)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        db.init_db()
        yield

    is_prod = os.environ.get("ENVIRONMENT") == "production"
    application = FastAPI(
        title="cyano-paper Academic Writing & Review API",
        version="0.1.0",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        lifespan=lifespan,
    )
    application.state.workspace_root = resolved_root
    application.state.db = db

    domain = os.environ.get("DOMAIN", "app.localhost").strip()
    allowed_origins = [
        f"http://{domain}",
        f"https://{domain}",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/auth/status")
    def auth_status() -> dict[str, bool]:
        return {"auth_required": bool(get_configured_token())}

    application.include_router(papers_router)
    application.include_router(comments_router)
    return application


app = create_app()
