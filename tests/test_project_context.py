# tests/test_project_context.py - Project × Paper 2階層モデル & 動的章構成のテスト
from __future__ import annotations

import json
from pathlib import Path

from backend.engine.audit.audit_paper import PaperAuditor
from backend.engine.build.build_latex import _collect_source_files
from backend.engine.bridge.knowledge_bridge import build_injection_context
from backend.engine.context.project_context import resolve_paper_context


def _copy_real_schema(ws: Path) -> None:
    real_repo = Path(__file__).resolve().parent.parent
    schema_src = real_repo / "templates" / "schemas" / "anchor.schema.json"
    schema_dst = ws / "templates" / "schemas" / "anchor.schema.json"
    schema_dst.parent.mkdir(parents=True, exist_ok=True)
    if schema_src.exists():
        schema_dst.write_text(schema_src.read_text(encoding="utf-8"), encoding="utf-8")


def _minimal_anchor(title: str) -> dict:
    real_repo = Path(__file__).resolve().parent.parent
    sample_anchor = real_repo / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    data = json.loads(sample_anchor.read_text(encoding="utf-8"))
    data["paper_metadata"]["title_ja"] = title
    return data


def test_two_tier_project_and_multi_paper_isolation(tmp_path: Path):
    """projects/<project_id>/papers/<paper_id>/ の 2階層構造で資産共有と論文独立監査が機能すること"""
    ws = tmp_path / "repo"
    ws.mkdir()
    _copy_real_schema(ws)

    proj_dir = ws / "projects" / "vision-lab"
    shared_dir = proj_dir / "shared"
    (shared_dir / "bib").mkdir(parents=True)
    (shared_dir / "survey_notes").mkdir(parents=True)

    (proj_dir / "project.yaml").write_text(
        "project_id: vision-lab\n"
        "source_code:\n"
        "  repos:\n"
        "    - name: detector\n"
        "      path: /tmp/detector\n"
        "shared:\n"
        "  survey_notes_dir: shared/survey_notes\n"
        "  experiments_db: shared/experiments.db\n",
        encoding="utf-8",
    )
    (shared_dir / "bib" / "references.bib").write_text(
        "@article{smith2026,\n  author={Smith},\n  title={Vision},\n  year={2026}\n}\n",
        encoding="utf-8",
    )
    (shared_dir / "survey_notes" / "smith2026.md").write_text(
        "---\ncitation_key: smith2026\ntitle: Vision Study\nwhat_they_did:\n  - 画像認識精度を測定した\n---\n",
        encoding="utf-8",
    )

    # paper-1: 5章構成 (paper.yaml に chapters 指定なし → 実ディレクトリ自動検出)
    p1 = proj_dir / "papers" / "paper-1"
    (p1 / "src").mkdir(parents=True)
    (p1 / "paper.yaml").write_text(
        "format_constraints:\n  writing_phase: ideation\n  max_pages: 6\n",
        encoding="utf-8",
    )
    (p1 / "anchor.json").write_text(json.dumps(_minimal_anchor("Paper 1"), ensure_ascii=False), encoding="utf-8")
    for fname, body in [
        ("00_abstract.md", "---\ntitle: Paper 1\nabstract: |\n  要旨である。\n---\n"),
        ("01_introduction.md", "# 1. はじめに\n\n背景を述べる [@smith2026]．\n"),
        ("02_related_work.md", "# 2. 関連研究\n\n先行研究である．\n"),
        ("03_proposed_method.md", "# 3. 提案手法\n\n手法を述べる．\n"),
        ("04_evaluation.md", "# 4. 評価実験\n\n## 4.3 妥当性への脅威\n\n妥当性を議論する．\n"),
        ("05_conclusion.md", "# 5. むすび\n\n結言である．\n"),
    ]:
        (p1 / "src" / fname).write_text(body, encoding="utf-8")

    # paper-2: 4章構成 (paper.yaml に明示 chapters + strict フェーズ + 空欄スロット残存)
    p2 = proj_dir / "papers" / "paper-2"
    (p2 / "src").mkdir(parents=True)
    (p2 / "paper.yaml").write_text(
        "format_constraints:\n  writing_phase: strict\n  max_pages: 4\n"
        "chapters:\n"
        "  - file: 00_abstract.md\n    title: 要旨\n"
        "  - file: 01_introduction.md\n    title: はじめに\n"
        "  - file: 02_related_work.md\n    title: 関連研究\n"
        "  - file: 03_conclusion.md\n    title: むすび\n",
        encoding="utf-8",
    )
    (p2 / "anchor.json").write_text(json.dumps(_minimal_anchor("Paper 2"), ensure_ascii=False), encoding="utf-8")
    (p2 / "src" / "00_abstract.md").write_text("---\ntitle: Paper 2\nabstract: |\n  第2論文の要旨である。\n---\n", encoding="utf-8")
    (p2 / "src" / "01_introduction.md").write_text('# 1. はじめに\n\n[CITE_SLOT: id=bg1 | need="画像認識精度"]．\n', encoding="utf-8")
    (p2 / "src" / "02_related_work.md").write_text("# 2. 関連研究\n\n整理する．\n", encoding="utf-8")
    (p2 / "src" / "03_conclusion.md").write_text("# 3. むすび\n\n結言である．\n", encoding="utf-8")

    # paper-1 監査: 5章構成でも未作成章エラーなし・BLOCKER=0
    aud1 = PaperAuditor(repo_root=ws, project_id="vision-lab", paper_id="paper-1")
    aud1.run_audit()
    assert not any(f.category == "未作成章" for f in aud1.findings)
    _, nb1, _, _ = aud1.calculate_severity_score()
    assert nb1 == 0
    rep1 = json.loads(aud1.to_json_report())
    assert rep1["summary"]["project_id"] == "vision-lab"
    assert rep1["summary"]["paper_id"] == "paper-1"
    assert len(rep1["chapters"]) == 6

    # paper-2 監査 & 共有 survey_notes 連携
    aud2 = PaperAuditor(repo_root=ws, project_id="vision-lab", paper_id="paper-2")
    aud2.run_audit()
    assert any("未解決スロット (CITE_SLOT)" in f.category for f in aud2.findings)

    ctx2 = aud2.context
    serialized = json.dumps(ctx2.to_dict(), ensure_ascii=False)
    assert "vision-lab" in serialized
    inj = build_injection_context(ctx2.src_dir, ctx2.survey_notes_dir, ctx2.verified_bib_path)
    assert inj["total_slots"] == 1
    assert inj["slots"][0]["matched_notes"][0]["citation_key"] == "smith2026"


def test_collect_source_files_dynamic_chapters(tmp_path: Path):
    """build_latex._collect_source_files が5章構成・4章構成をハードコードなしで収集できること"""
    s5 = tmp_path / "src5"
    s5.mkdir()
    for name in (
        "00_abstract.md",
        "01_introduction.md",
        "02_related_work.md",
        "03_proposed_method.md",
        "04_evaluation.md",
        "05_conclusion.md",
        "06_acknowledgements.md",
    ):
        (s5 / name).write_text(f"# {name}\n", encoding="utf-8")

    abs_f, body_fs, ack_f, app_f = _collect_source_files(s5)
    assert abs_f.name == "00_abstract.md"
    assert [p.name for p in body_fs] == [
        "01_introduction.md",
        "02_related_work.md",
        "03_proposed_method.md",
        "04_evaluation.md",
        "05_conclusion.md",
    ]
    assert ack_f is not None and ack_f.name == "06_acknowledgements.md"
    assert app_f is None


def test_legacy_root_compatibility(tmp_path: Path):
    """project_id/paper_id 未指定時は従来のルート直下構造へ互換フォールバックすること"""
    ws = tmp_path / "legacy"
    (ws / "sample_src").mkdir(parents=True)
    (ws / "sample_src" / "00_abstract.md").write_text("---\ntitle: Legacy\n---\n", encoding="utf-8")
    (ws / "sample_src" / "01_introduction.md").write_text("# 1. はじめに\n", encoding="utf-8")

    ctx = resolve_paper_context(repo_root=ws, target_dir="sample_src")
    assert ctx.project_id is None
    assert ctx.src_dir == (ws / "sample_src").resolve()
    assert [c.file_name for c in ctx.chapters] == ["00_abstract.md", "01_introduction.md"]
