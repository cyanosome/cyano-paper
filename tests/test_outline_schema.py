"""tests/test_outline_schema.py - outline/ スキーマ・同期・manuscript 後方互換テスト."""

from __future__ import annotations

from pathlib import Path

from backend.engine.context.project_context import resolve_paper_context
from backend.engine.outline import (
    apply_sync_to_outline,
    parse_outline_markdown,
    render_outline_markdown,
    summarize_outline_status,
    validate_outline_references,
)


def test_parse_and_render_roundtrip_plan_a() -> None:
    src = (
        "# 実装\n\n"
        "## システム構成\n\n"
        "- [P0][x] Docker Compose で5サービスを分離した [@docker_compose_docs] <!-- id: impl-01 -->\n"
        "- [P2][!] 補足ログ設定 <!-- id: impl-02 --> <!-- reason: strict で省略 -->\n"
        "- 優先度・IDなしの生メモ\n"
    )
    doc = parse_outline_markdown(src, file_name="04_implementation.md")
    assert len(doc.items) == 3

    assert doc.items[0].id == "impl-01"
    assert doc.items[0].priority == "P0"
    assert doc.items[0].status == "covered"
    assert doc.items[0].cite_keys == ["docker_compose_docs"]

    assert doc.items[1].id == "impl-02"
    assert doc.items[1].priority == "P2"
    assert doc.items[1].status == "omitted"
    assert doc.items[1].omit_reason == "strict で省略"

    assert doc.items[2].priority == "P1"
    assert doc.items[2].status == "pending"
    assert doc.items[2].id.startswith("04_implementatio-")

    rendered = render_outline_markdown(doc)
    doc2 = parse_outline_markdown(rendered, file_name="04_implementation.md")
    assert [i.id for i in doc2.items] == [i.id for i in doc.items]
    assert [i.priority for i in doc2.items] == ["P0", "P2", "P1"]


def test_validate_and_sync_outline_with_manuscript(tmp_path: Path) -> None:
    outline_dir = tmp_path / "outline"
    manuscript_dir = tmp_path / "manuscript"
    outline_dir.mkdir()
    manuscript_dir.mkdir()

    bib_path = tmp_path / "references.bib"
    bib_path.write_text(
        '@webpage{docker_docs, author={{Docker}}, title={Docker}, organization={Docker}, url={https://docker.com}, refdate={2026-12-14}}\n',
        encoding="utf-8",
    )

    (outline_dir / "04_impl.md").write_text(
        "# 実装\n"
        "- [P0][ ] Docker Compose 構成 [@docker_docs] <!-- id: i-01 -->\n"
        "- [P2][ ] 未記載の詳細項目 [@missing_key] <!-- id: i-02 -->\n",
        encoding="utf-8",
    )
    (manuscript_dir / "04_impl.md").write_text(
        "# 実装\n\n提案システムは Docker Compose を採用した [@docker_docs]． <!-- ref: i-01 -->\n",
        encoding="utf-8",
    )

    val = validate_outline_references(outline_dir, bib_path, manuscript_dir=manuscript_dir)
    assert val["valid"] is False
    assert len(val["missing_cites"]) == 1
    assert val["missing_cites"][0]["key"] == "missing_key"

    sync_res = apply_sync_to_outline(outline_dir, manuscript_dir, strict_mode=True, write_back=True)
    assert sync_res["counts"]["covered"] == 1
    assert sync_res["counts"]["omitted"] == 1

    summary = summarize_outline_status(outline_dir)
    assert summary["total"] == 2
    assert summary["by_priority"]["P0"]["covered"] == 1
    assert summary["by_priority"]["P2"]["omitted"] == 1
    assert len(summary["omitted_items"]) == 1
    assert summary["omitted_items"][0]["id"] == "i-02"


def test_resolve_paper_context_manuscript_and_legacy_compat(tmp_path: Path) -> None:
    proj_dir = tmp_path / "projects" / "p1"
    (proj_dir / "shared" / "bib").mkdir(parents=True)
    (proj_dir / "shared" / "bib" / "references.bib").write_text("", encoding="utf-8")
    (proj_dir / "shared" / "bib" / "verified_references.bib").write_text("", encoding="utf-8")

    # 1. Legacy paper with src/ only -> shared mode
    (proj_dir / "shared" / "experiments.db").write_text("", encoding="utf-8")
    (proj_dir / "shared" / "survey_notes").mkdir(parents=True)
    p_legacy = proj_dir / "papers" / "legacy"
    (p_legacy / "src").mkdir(parents=True)
    (p_legacy / "paper.yaml").write_text("target:\n  society: IPSJ\n", encoding="utf-8")
    ctx_legacy = resolve_paper_context(tmp_path, project_id="p1", paper_id="legacy")
    assert ctx_legacy.src_dir == (p_legacy / "src").resolve()
    assert ctx_legacy.context_mode == "shared"
    assert ctx_legacy.experiments_db_path == (proj_dir / "shared" / "experiments.db").resolve()
    assert ctx_legacy.survey_notes_dir == (proj_dir / "shared" / "survey_notes").resolve()

    # 2. New paper with outline/ + manuscript/ -> outline_only isolation
    p_new = proj_dir / "papers" / "new_paper"
    (p_new / "outline").mkdir(parents=True)
    (p_new / "manuscript").mkdir(parents=True)
    (p_new / "src").mkdir(parents=True)
    (p_new / "paper.yaml").write_text("target:\n  society: IPSJ\n", encoding="utf-8")
    ctx_new = resolve_paper_context(tmp_path, project_id="p1", paper_id="new_paper")
    assert ctx_new.src_dir == (p_new / "manuscript").resolve()
    assert ctx_new.outline_dir == (p_new / "outline").resolve()
    assert ctx_new.context_mode == "outline_only"
    assert ctx_new.experiments_db_path is None
    assert ctx_new.survey_notes_dir is None
