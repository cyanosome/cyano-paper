# tests/test_web_api.py - Phase 4 Step 1 FastAPI Web レビュー・エディタ API テスト
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.main import create_app


def _setup_sample_workspace(ws: Path) -> None:
    real_repo = Path(__file__).resolve().parent.parent
    schema_dst = ws / "templates" / "schemas" / "anchor.schema.json"
    schema_dst.parent.mkdir(parents=True, exist_ok=True)
    schema_dst.write_text(
        (real_repo / "templates" / "schemas" / "anchor.schema.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    proj = ws / "projects" / "demo-proj"
    shared_bib = proj / "shared" / "bib"
    shared_bib.mkdir(parents=True)
    (shared_bib / "references.bib").write_text(
        "@article{ref2026,\n  author={Taro},\n  title={Demo},\n  year={2026}\n}\n",
        encoding="utf-8",
    )
    (proj / "project.yaml").write_text("project_id: demo-proj\nname: Demo Project\n", encoding="utf-8")

    paper = proj / "papers" / "p1"
    (paper / "drafts").mkdir(parents=True)
    (paper / "dist").mkdir(parents=True)
    (paper / "paper.yaml").write_text(
        "target:\n  society: IPSJ\nformat_constraints:\n  writing_phase: ideation\n  max_pages: 6\n",
        encoding="utf-8",
    )
    sample_anc = json.loads(
        (real_repo / "projects" / "sample-project" / "papers" / "sample-paper" / "anchor.sample.json").read_text(encoding="utf-8")
    )
    sample_anc["paper_metadata"]["title_ja"] = "デモ論文タイトル"
    (paper / "anchor.json").write_text(json.dumps(sample_anc, ensure_ascii=False), encoding="utf-8")

    (paper / "drafts" / "00_abstract.md").write_text("---\ntitle: Demo\nabstract: |\n  要旨である。\n---\n", encoding="utf-8")
    (paper / "drafts" / "01_introduction.md").write_text("# 1. はじめに\n\n背景を述べる [@ref2026]．\n", encoding="utf-8")
    (paper / "dist" / "sample_draft.pdf").write_bytes(b"%PDF-1.4\n%MockPDF\n")


def test_web_api_auth_token_enforcement(tmp_path: Path, monkeypatch):
    """REVIEW_ACCESS_TOKEN 設定時にヘッダ/クエリのトークン検証が機能すること"""
    _setup_sample_workspace(tmp_path)
    monkeypatch.setenv("REVIEW_ACCESS_TOKEN", "secret-token-123")
    app = create_app(workspace_root=tmp_path, database_url=f"sqlite:///{tmp_path / 'rev.db'}")

    with TestClient(app) as client:
        assert client.get("/auth/status").json() == {"auth_required": True}
        assert client.get("/projects").status_code == 404
        assert client.get("/projects/demo-proj/papers/p1").status_code == 401
        assert client.get("/projects/demo-proj/papers/p1", headers={"X-Review-Token": "wrong"}).status_code == 401
        assert client.get("/projects/demo-proj/papers/p1", headers={"X-Review-Token": "secret-token-123"}).status_code == 200
        assert client.get("/projects/demo-proj/papers/p1?token=secret-token-123").status_code == 200


def test_web_api_papers_files_audit_and_pdf(tmp_path: Path, monkeypatch):
    """プロジェクト/論文取得、Markdown 読み書き＋即時監査、PDF配信、パストラバーサル拒絶を検証"""
    _setup_sample_workspace(tmp_path)
    monkeypatch.delenv("REVIEW_ACCESS_TOKEN", raising=False)
    app = create_app(workspace_root=tmp_path, database_url=f"sqlite:///{tmp_path / 'rev.db'}")

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/projects").status_code == 404

        detail = client.get("/projects/demo-proj/papers/p1").json()
        assert detail["pdf_available"] is True
        assert [c["file_name"] for c in detail["chapters"]] == ["00_abstract.md", "01_introduction.md"]

        ch = client.get("/projects/demo-proj/papers/p1/files/01_introduction.md").json()
        assert "背景を述べる" in ch["content"]

        # パストラバーサル・非Markdown拒絶
        assert client.get("/projects/demo-proj/papers/p1/files/..%2Fpaper.yaml").status_code in {400, 404}
        assert client.get("/projects/demo-proj/papers/p1/files/paper.yaml").status_code == 400

        # Markdown 更新 + 即時監査
        upd = client.put(
            "/projects/demo-proj/papers/p1/files/01_introduction.md",
            json={"content": "# 1. はじめに\n\nこれは本システムです。\n", "run_audit": True},
        )
        assert upd.status_code == 200
        upd_data = upd.json()
        assert upd_data["saved"] is True
        assert upd_data["audit"]["summary"]["n_blocker"] >= 1

        # PDF 配信
        pdf_res = client.get("/projects/demo-proj/papers/p1/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"].startswith("application/pdf")


def test_web_api_comments_lifecycle_and_replies(tmp_path: Path, monkeypatch):
    """コメント作成・フィルタ・返信・Resolved切替が永続化されること"""
    _setup_sample_workspace(tmp_path)
    monkeypatch.delenv("REVIEW_ACCESS_TOKEN", raising=False)
    app = create_app(workspace_root=tmp_path, database_url=f"sqlite:///{tmp_path / 'rev.db'}")

    with TestClient(app) as client:
        c1 = client.post(
            "/projects/demo-proj/papers/p1/comments",
            json={
                "chapter_file": "01_introduction.md",
                "line_start": 3,
                "line_end": 3,
                "selected_text": "背景を述べる",
                "author_name": "吉田先生",
                "body": "ここに定量的な背景引用を追加してください。",
            },
        )
        assert c1.status_code == 201
        cid = c1.json()["id"]
        assert c1.json()["status"] == "open"

        # 返信追加
        rep = client.post(
            f"/projects/demo-proj/papers/p1/comments/{cid}/replies",
            json={"author_name": "山田", "body": "承知しました。追記します。"},
        )
        assert rep.status_code == 201

        # open 一覧
        open_list = client.get("/projects/demo-proj/papers/p1/comments?status=open").json()
        assert len(open_list) == 1
        assert len(open_list[0]["replies"]) == 1
        assert open_list[0]["replies"][0]["author_name"] == "山田"

        # resolved へ更新
        patch_res = client.patch(
            f"/projects/demo-proj/papers/p1/comments/{cid}",
            json={"status": "resolved"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "resolved"

        assert client.get("/projects/demo-proj/papers/p1/comments?status=open").json() == []
        assert len(client.get("/projects/demo-proj/papers/p1/comments?status=resolved").json()) == 1


def test_web_api_forward_auth_paper_acl(tmp_path: Path, monkeypatch):
    """X-Auth-Request-Email ヘッダによる論文単位のアクセス制御 (200 / 401 / 403) を検証"""
    _setup_sample_workspace(tmp_path)
    monkeypatch.delenv("REVIEW_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")

    paper_yaml = tmp_path / "projects" / "demo-proj" / "papers" / "p1" / "paper.yaml"
    paper_yaml.write_text(
        "target:\n  society: IPSJ\nformat_constraints:\n  writing_phase: ideation\n  max_pages: 6\n"
        "access:\n  allowed_emails:\n    - alice@example.com\n",
        encoding="utf-8",
    )

    app = create_app(workspace_root=tmp_path, database_url=f"sqlite:///{tmp_path / 'rev.db'}")
    with TestClient(app) as client:
        # ヘッダなし -> 401
        assert client.get("/projects/demo-proj/papers/p1").status_code == 401
        # 未許可ユーザー -> 403
        assert (
            client.get(
                "/projects/demo-proj/papers/p1",
                headers={"X-Auth-Request-Email": "bob@example.com"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/projects/demo-proj/papers/p1/comments",
                headers={"X-Auth-Request-Email": "bob@example.com"},
            ).status_code
            == 403
        )
        # 許可ユーザー（大文字小文字無視） -> 200
        assert (
            client.get(
                "/projects/demo-proj/papers/p1",
                headers={"X-Auth-Request-Email": "Alice@Example.com"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/projects/demo-proj/papers/p1/comments",
                headers={"X-Auth-Request-Email": "Alice@Example.com"},
            ).status_code
            == 200
        )
