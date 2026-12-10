"""backend/api/db.py - PostgreSQL (本番) / SQLite (ローカルテスト) コメント永続化レイヤ"""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import quote_plus

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None


def resolve_database_url(workspace_root: Optional[Path] = None) -> str:
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        return explicit

    pg_pw = os.environ.get("POSTGRES_APP_PASSWORD") or os.environ.get("POSTGRES_PASSWORD")
    if pg_pw:
        host = os.environ.get("POSTGRES_HOST", "postgres")
        port = os.environ.get("POSTGRES_PORT", "5432")
        db = os.environ.get("POSTGRES_DB", "app_db")
        user = os.environ.get("POSTGRES_APP_USER") or os.environ.get("POSTGRES_USER", "app_user")
        return f"postgresql://{quote_plus(user)}:{quote_plus(pg_pw)}@{host}:{port}/{db}"

    root = workspace_root or Path(os.environ.get("WORKSPACE_ROOT", ".")).resolve()
    return f"sqlite:///{root / '.local_review.db'}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewDatabase:
    """PostgreSQL / SQLite 両対応のレビューコメントリポジトリ"""

    def __init__(self, database_url: Optional[str] = None, workspace_root: Optional[Path] = None) -> None:
        self.database_url = database_url or resolve_database_url(workspace_root)
        self.is_postgres = self.database_url.startswith("postgres")

    @contextmanager
    def _connect(self) -> Iterator[Any]:
        if self.is_postgres:
            if psycopg is None:
                raise RuntimeError("psycopg がインストールされていません。")
            conn = psycopg.connect(self.database_url, row_factory=dict_row)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            db_path = self.database_url.removeprefix("sqlite:///")
            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _ph(self) -> str:
        return "%s" if self.is_postgres else "?"

    def init_db(self) -> None:
        ddl_comments = """
        CREATE TABLE IF NOT EXISTS review_comments (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            paper_id TEXT NOT NULL,
            chapter_file TEXT NOT NULL,
            line_start INTEGER NOT NULL,
            line_end INTEGER NOT NULL,
            selected_text TEXT NOT NULL DEFAULT '',
            author_name TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
        ddl_replies = """
        CREATE TABLE IF NOT EXISTS comment_replies (
            id TEXT PRIMARY KEY,
            comment_id TEXT NOT NULL REFERENCES review_comments(id) ON DELETE CASCADE,
            author_name TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
        ddl_idx = """
        CREATE INDEX IF NOT EXISTS idx_review_comments_paper
        ON review_comments (project_id, paper_id, chapter_file);
        """
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(ddl_comments)
            cur.execute(ddl_replies)
            cur.execute(ddl_idx)

    def list_comments(
        self,
        project_id: str,
        paper_id: str,
        chapter_file: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        ph = self._ph()
        where = [f"project_id = {ph}", f"paper_id = {ph}"]
        params: List[Any] = [project_id, paper_id]
        if chapter_file:
            where.append(f"chapter_file = {ph}")
            params.append(chapter_file)
        if status_filter:
            where.append(f"status = {ph}")
            params.append(status_filter)

        sql = f"SELECT * FROM review_comments WHERE {' AND '.join(where)} ORDER BY line_start ASC, created_at ASC;"
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(sql, tuple(params))
            comments = [dict(r) for r in cur.fetchall()]
            if not comments:
                return []

            c_ids = [c["id"] for c in comments]
            placeholders = ", ".join([ph] * len(c_ids))
            cur.execute(
                f"SELECT * FROM comment_replies WHERE comment_id IN ({placeholders}) ORDER BY created_at ASC;",
                tuple(c_ids),
            )
            replies_by_cid: Dict[str, List[Dict[str, Any]]] = {}
            for r in cur.fetchall():
                rd = dict(r)
                replies_by_cid.setdefault(rd["comment_id"], []).append(rd)

            for c in comments:
                c["replies"] = replies_by_cid.get(c["id"], [])
            return comments

    def create_comment(
        self,
        project_id: str,
        paper_id: str,
        chapter_file: str,
        line_start: int,
        line_end: int,
        selected_text: str,
        author_name: str,
        body: str,
    ) -> Dict[str, Any]:
        ph = self._ph()
        cid = str(uuid.uuid4())
        now = _now_iso()
        l_start = min(line_start, line_end)
        l_end = max(line_start, line_end)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO review_comments
                (id, project_id, paper_id, chapter_file, line_start, line_end, selected_text, author_name, body, status, created_at, updated_at)
                VALUES ({', '.join([ph] * 12)});
                """,
                (cid, project_id, paper_id, chapter_file, l_start, l_end, selected_text, author_name, body, "open", now, now),
            )
        return {
            "id": cid,
            "project_id": project_id,
            "paper_id": paper_id,
            "chapter_file": chapter_file,
            "line_start": l_start,
            "line_end": l_end,
            "selected_text": selected_text,
            "author_name": author_name,
            "body": body,
            "status": "open",
            "created_at": now,
            "updated_at": now,
            "replies": [],
        }

    def update_comment_status(
        self,
        project_id: str,
        paper_id: str,
        comment_id: str,
        new_status: str,
    ) -> Optional[Dict[str, Any]]:
        ph = self._ph()
        now = _now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"UPDATE review_comments SET status = {ph}, updated_at = {ph} WHERE id = {ph} AND project_id = {ph} AND paper_id = {ph};",
                (new_status, now, comment_id, project_id, paper_id),
            )
            cur.execute(
                f"SELECT * FROM review_comments WHERE id = {ph} AND project_id = {ph} AND paper_id = {ph};",
                (comment_id, project_id, paper_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            out = dict(row)
            cur.execute(
                f"SELECT * FROM comment_replies WHERE comment_id = {ph} ORDER BY created_at ASC;",
                (comment_id,),
            )
            out["replies"] = [dict(r) for r in cur.fetchall()]
            return out

    def add_reply(
        self,
        project_id: str,
        paper_id: str,
        comment_id: str,
        author_name: str,
        body: str,
    ) -> Optional[Dict[str, Any]]:
        ph = self._ph()
        rid = str(uuid.uuid4())
        now = _now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT id FROM review_comments WHERE id = {ph} AND project_id = {ph} AND paper_id = {ph};",
                (comment_id, project_id, paper_id),
            )
            if not cur.fetchone():
                return None
            cur.execute(
                f"INSERT INTO comment_replies (id, comment_id, author_name, body, created_at) VALUES ({', '.join([ph] * 5)});",
                (rid, comment_id, author_name, body, now),
            )
            cur.execute(
                f"UPDATE review_comments SET updated_at = {ph} WHERE id = {ph};",
                (now, comment_id),
            )
        return {
            "id": rid,
            "comment_id": comment_id,
            "author_name": author_name,
            "body": body,
            "created_at": now,
        }
