# tests/test_two_track_workflow.py - 空欄スロット先行執筆 & 外部調査基盤アダプタのテスト
from __future__ import annotations

import json
from pathlib import Path

from backend.engine.audit.audit_paper import PaperAuditor
from backend.engine.bridge.knowledge_bridge import (
    build_injection_context,
    check_zotero_bib_sync,
    load_external_survey_notes,
)
from backend.engine.guards.slot_validator import (
    check_citation_stacking,
    check_slots_for_phase,
    extract_slots,
)


def test_extract_slots_and_ignore_code_blocks():
    """型付きスロットが正確に抽出され、コードブロック・HTMLコメント内は無視されること"""
    raw = (
        "# 1. はじめに\n\n"
        '背景の根拠 [CITE_SLOT: id=bg_1 | need="情報不足と選択負荷"] である．\n'
        "<!-- [SURVEY_SLOT: id=ignored_comment | theme=\"x\"] -->\n"
        "```markdown\n"
        "[FACT_SLOT: id=ignored_code | need=\"y\"]\n"
        "```\n"
        '関連研究比較 [SURVEY_SLOT: id=rw_kg | theme="知識グラフ推薦" | max_chars=350]．\n'
    )
    slots = extract_slots(raw, rel_path="01_introduction.md")
    assert len(slots) == 2
    assert slots[0].slot_type == "CITE_SLOT"
    assert slots[0].slot_id == "bg_1"
    assert slots[0].attrs["need"] == "情報不足と選択負荷"
    assert slots[1].slot_type == "SURVEY_SLOT"
    assert slots[1].attrs["max_chars"] == "350"


def test_slots_phase_gating_ideation_vs_strict():
    """ideation では INFO、strict では BLOCKER として検知されること"""
    raw = '# 2. 関連研究\n\n[SURVEY_SLOT: id=rw_1 | theme="Hybrid RAG"]\n'

    ideation_findings = check_slots_for_phase("ideation", "src/02_related_work.md", raw)
    assert len(ideation_findings) == 1
    assert ideation_findings[0].severity == "INFO"

    strict_findings = check_slots_for_phase("strict", "src/02_related_work.md", raw)
    assert len(strict_findings) == 1
    assert strict_findings[0].severity == "BLOCKER"


def test_citation_stacking_detection():
    """1箇所に3件以上の文献を束ねる並列引用のみ strict 時に警告されること"""
    raw = (
        "# 2. 関連研究\n\n"
        "許容される2件引用 [@paper_a; @paper_b]．\n"
        "雑な3件一括引用 [@paper_a; @paper_b; @paper_c]．\n"
    )
    assert check_citation_stacking("ideation", "src/02_related_work.md", raw) == []

    strict_hits = check_citation_stacking("strict", "src/02_related_work.md", raw)
    assert len(strict_hits) == 1
    assert strict_hits[0].severity == "MINOR"
    assert "3 件" in strict_hits[0].message


def test_knowledge_bridge_handles_missing_dir_safely(tmp_path: Path):
    """外部調査ノートディレクトリが存在しない場合も安全に空コンテキストを返すこと"""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "01_introduction.md").write_text('[CITE_SLOT: id=bg_1 | need="知識グラフ"]\n', encoding="utf-8")

    notes = load_external_survey_notes(tmp_path / "nonexistent_notes")
    assert notes == {}

    ctx = build_injection_context(src_dir, tmp_path / "nonexistent_notes")
    assert ctx["total_slots"] == 1
    assert ctx["total_external_notes"] == 0
    assert ctx["slots"][0]["matched_notes"] == []


def test_knowledge_bridge_maps_external_notes_and_zotero_sync(tmp_path: Path):
    """Zotero/Drive エクスポートを模したノートと .bib を読み込み、スロットへ適合マッピングできること"""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "02_related_work.md").write_text(
        '# 2. 関連研究\n\n[SURVEY_SLOT: id=rw_kg | theme="知識グラフ ハイブリッド推薦"]\n',
        encoding="utf-8",
    )

    notes_dir = tmp_path / "survey_notes"
    notes_dir.mkdir()
    (notes_dir / "yamada2026.md").write_text(
        "---\n"
        "citation_key: yamada2026\n"
        "title: 知識グラフを用いたハイブリッド推薦\n"
        "what_they_did:\n"
        "  - 知識グラフと協調フィルタリングを統合した\n"
        "what_they_did_not:\n"
        "  - 対話型生成による説明は行っていない\n"
        "tags:\n"
        "  - 知識グラフ\n"
        "---\n概要メモ。\n",
        encoding="utf-8",
    )
    (notes_dir / "other2025.json").write_text(
        json.dumps(
            {
                "citation_key": "other2025",
                "title": "画像分類の高速化",
                "summary": "CNNの量子化手法",
                "what_they_did": ["画像推論を高速化した"],
                "what_they_did_not": ["教育推薦は対象外"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    zotero_bib = tmp_path / "zotero_export.bib"
    zotero_bib.write_text("@article{yamada2026, title={KG}}\n@article{new_in_zotero, title={New}}\n", encoding="utf-8")
    verified_bib = tmp_path / "verified_references.bib"
    verified_bib.write_text("@article{yamada2026, title={KG}}\n", encoding="utf-8")

    sync = check_zotero_bib_sync(zotero_bib, verified_bib)
    assert sync["in_both"] == ["yamada2026"]
    assert sync["only_in_zotero_export"] == ["new_in_zotero"]

    ctx = build_injection_context(src_dir, notes_dir, verified_bib)
    assert ctx["total_slots"] == 1
    assert ctx["total_external_notes"] == 2
    matched = ctx["slots"][0]["matched_notes"]
    assert matched[0]["citation_key"] == "yamada2026"
    assert matched[0]["verified_in_bib"] is True
    assert "対話型生成による説明は行っていない" in matched[0]["what_they_did_not"]


def test_paper_auditor_blocks_unresolved_slots_in_strict(tmp_path: Path):
    """PaperAuditor が strict フェーズ時に未解決スロットを BLOCKER として遮断すること"""
    ws = tmp_path / "ws"
    (ws / "src").mkdir(parents=True)
    (ws / "bib").mkdir()
    (ws / "bib" / "references.bib").write_text("@article{valid2026, title={T}}\n", encoding="utf-8")

    for fname, content in [
        ("00_abstract.md", "---\ntitle: テスト\nabstract: |\n  要旨である。\n---\n"),
        ("01_introduction.md", '# 1. はじめに\n\n背景 [CITE_SLOT: id=bg_1 | need="根拠"] である．\n'),
        ("02_related_work.md", "# 2. 関連研究\n\n先行研究を述べる [@valid2026]．\n"),
        ("03_proposed_method.md", "# 3. 提案手法\n\n手法を述べる．\n"),
        ("04_implementation.md", "# 4. 実装\n\n実装を述べる．\n"),
        ("05_evaluation.md", "# 5. 実験\n\n## 5.3 妥当性への脅威\n\n議論する．\n"),
        ("06_conclusion.md", "# 6. おわりに\n\n結言である．\n"),
    ]:
        (ws / "src" / fname).write_text(content, encoding="utf-8")

    ideation_auditor = PaperAuditor(repo_root=ws, phase="ideation")
    ideation_auditor.run_audit()
    assert not any(f.severity == "BLOCKER" and "スロット" in f.category for f in ideation_auditor.findings)
    assert any(f.severity == "INFO" and "作業中スロット (CITE_SLOT)" in f.category for f in ideation_auditor.findings)

    strict_auditor = PaperAuditor(repo_root=ws, phase="strict")
    strict_auditor.run_audit()
    assert any(f.severity == "BLOCKER" and "未解決スロット (CITE_SLOT)" in f.category for f in strict_auditor.findings)
