# tests/test_audit_paper.py - audit_paper.py の単体テストおよび決定論的ゲート検証
from __future__ import annotations

import json
from pathlib import Path
import pytest
from backend.engine.audit.audit_paper import PaperAuditor, Finding, ChapterBudget


@pytest.fixture
def temp_workspace(tmp_path: Path):
    """テスト用の独立した論文ワークスペースを作成"""
    workspace = tmp_path / "paper_workspace"
    workspace.mkdir()

    src_dir = workspace / "src"
    src_dir.mkdir()

    bib_dir = workspace / "bib"
    bib_dir.mkdir()

    config_dir = workspace / "config"
    config_dir.mkdir()

    context_dir = workspace / "context"
    context_dir.mkdir()
    schema_dir = context_dir / "schema"
    schema_dir.mkdir()

    # templates/schemas/anchor.schema.json & anchor.sample.json を本番からコピー
    real_repo = Path(__file__).resolve().parent.parent
    real_schema = real_repo / "templates" / "schemas" / "anchor.schema.json"
    real_anchor = real_repo / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    if real_schema.exists():
        (schema_dir / "anchor.schema.json").write_text(real_schema.read_text(encoding="utf-8"), encoding="utf-8")
    if real_anchor.exists():
        (context_dir / "anchor.sample.json").write_text(real_anchor.read_text(encoding="utf-8"), encoding="utf-8")

    # bib/references.bib
    bib_content = """
@article{valid2026,
  author = {情報 太郎},
  title = {テスト論文},
  year = {2026}
}
@inproceedings{vaswani2017attention,
  author = {Ashish Vaswani},
  title = {Attention is All you Need},
  year = {2017}
}
@misc{unused_ref2025,
  author = {未使用 著者},
  title = {未使用文献},
  year = {2025}
}
"""
    (bib_dir / "references.bib").write_text(bib_content, encoding="utf-8")

    # 基本の全章ファイル作成 (クリーンな原稿)
    chapters = [
        ("00_abstract.md", "---\ntitle: テスト\nabstract: |\n  提案手法の要旨である。本稿は自律執筆基盤を提案する。\n---\n"),
        ("01_introduction.md", "# 1. はじめに\n\n提案手法の背景を述べる [@valid2026]．\n"),
        ("02_related_work.md", "# 2. 関連研究\n\n先行研究をサーベイする [@vaswani2017attention]．\n"),
        ("03_proposed_method.md", "# 3. 提案手法\n\n![全体構成図](assets/arch.png){#fig:arch}\n\n提案手法の概要を @fig:arch に示す．$$ E = mc^2 $${#eq:energy}\nエネルギーを @eq:energy に定義する．\n"),
        ("04_implementation.md", "# 4. 実装\n\nTable: 実装環境 {#tbl:env}\n\n| OS | Linux |\n\n環境を @tbl:env に示す．\n"),
        ("05_evaluation.md", "# 5. 実験と考察\n\n実験結果を評価した．\n\n## 5.3 妥当性への脅威\n\n内的妥当性と外的妥当性を議論する．\n"),
        ("06_conclusion.md", "# 6. おわりに\n\n本稿の結言である．\n"),
    ]

    for fname, content in chapters:
        (src_dir / fname).write_text(content, encoding="utf-8")

    return workspace


def test_clean_workspace_passes_blockers(temp_workspace: Path):
    """クリーンな原稿は BLOCKER が 0 件となること"""
    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    score, n_blocker, n_major, n_minor = auditor.calculate_severity_score()
    assert n_blocker == 0
    # 未使用文献の INFO が 1 件 (unused_ref2025)
    unused_infos = [f for f in auditor.findings if f.category == "未使用文献"]
    assert len(unused_infos) == 1
    assert "unused_ref2025" in unused_infos[0].message


def test_missing_citation_detected_as_blocker(temp_workspace: Path):
    """未登録引用キーは BLOCKER (ADR-0006) として検知されること"""
    intro = temp_workspace / "src" / "01_introduction.md"
    intro.write_text("# 1. はじめに\n\n架空の引用を追加 [@hallucinated_paper_2026]．\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    blockers = [f for f in auditor.findings if f.category == "未解決引用 [?]"]
    assert len(blockers) == 1
    assert "hallucinated_paper_2026" in blockers[0].message
    assert blockers[0].severity == "BLOCKER"

    score, nb, nm, nmin = auditor.calculate_severity_score()
    assert nb >= 1
    assert score >= 10.0


def test_multiple_citations_in_single_block(temp_workspace: Path):
    """セミコロン区切りの複数引用 [@key1; @key2] の個別検査"""
    intro = temp_workspace / "src" / "01_introduction.md"
    intro.write_text("# 1. はじめに\n\n複数引用 [@valid2026; @missing_key_two] を実施．\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    missing = [f for f in auditor.findings if f.category == "未解決引用 [?]"]
    assert len(missing) == 1
    assert "missing_key_two" in missing[0].message


def test_missing_cross_reference_label(temp_workspace: Path):
    """未定義の図表・数式ラベル参照は BLOCKER となること"""
    method = temp_workspace / "src" / "03_proposed_method.md"
    method.write_text("# 3. 提案手法\n\n存在しない図 @fig:nonexistent_plot を参照．\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    missing_refs = [f for f in auditor.findings if f.category == "未定義相互参照"]
    assert len(missing_refs) >= 1
    assert any("nonexistent_plot" in f.message for f in missing_refs)
    assert missing_refs[0].severity == "BLOCKER"


def test_prohibited_terms_detected_as_blocker(temp_workspace: Path):
    """禁止呼称（本システム、自作ツール等）および敬体は BLOCKER となること"""
    concl = temp_workspace / "src" / "06_conclusion.md"
    concl.write_text("# 6. おわりに\n\n本システムは有用でした。\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    blockers = [f for f in auditor.findings if f.severity == "BLOCKER"]
    categories = [f.category for f in blockers]
    assert "禁止呼称" in categories
    assert "敬体混入" in categories


def test_academic_rewrite_rules_r1_and_r2(temp_workspace: Path):
    """Rule R1 (主観推量) および Rule R2 (感情的副詞) は MAJOR として検知されること"""
    concl = temp_workspace / "src" / "06_conclusion.md"
    concl.write_text("# 6. おわりに\n\n劇的に性能が向上したと思われる．\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    majors = [f for f in auditor.findings if f.severity == "MAJOR"]
    categories = [f.category for f in majors]
    assert "Rule R1 (主観推量)" in categories
    assert "Rule R2 (感情的副詞)" in categories


def test_threats_to_validity_rule(temp_workspace: Path):
    """第5章に「妥当性への脅威」がない場合は MAJOR (ADR-0008) となること"""
    eval_file = temp_workspace / "src" / "05_evaluation.md"
    eval_file.write_text("# 5. 実験と考察\n\n実験結果を報告する．\n", encoding="utf-8")

    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    threat_findings = [f for f in auditor.findings if f.category == "ADR-0008違反"]
    assert len(threat_findings) == 1
    assert "妥当性への脅威" in threat_findings[0].message


def test_json_report_structure(temp_workspace: Path):
    """JSON出力が仕様に合致していること"""
    auditor = PaperAuditor(repo_root=temp_workspace)
    auditor.run_audit()

    report_str = auditor.to_json_report()
    data = json.loads(report_str)

    assert "summary" in data
    assert "chapters" in data
    assert "findings" in data
    assert "score_u_t" in data["summary"]
    assert "passed" in data["summary"]
    assert len(data["chapters"]) == 7


def test_strict_phase_enables_four_deterministic_guards(temp_workspace: Path):
    """strict フェーズ時のみ 4大決定論的ガードが PaperAuditor に統合適用されること"""
    rel = temp_workspace / "src" / "02_related_work.md"
    rel.write_text(
        "# 2. 関連研究\n\n"
        "選択過負荷(Choice Over Load)に対する直交要因比較実験は一切存在しない。\n\n"
        "| 手法 | 特徴 |\n| --- | --- |\n| A | B |\n",
        encoding="utf-8",
    )

    # ideation では 4大ガードは発動しない
    ideation_auditor = PaperAuditor(repo_root=temp_workspace, phase="ideation")
    ideation_auditor.run_audit()
    ideation_cats = [f.category for f in ideation_auditor.findings]
    assert not any("PAREN_REDUNDANCY" in c or "TERM_DRIFT" in c or "EXCESSIVE_TABLES" in c for c in ideation_cats)

    # strict では 4大ガードすべてが発動し、U(t) に加算される
    strict_auditor = PaperAuditor(repo_root=temp_workspace, phase="strict")
    strict_auditor.run_audit()
    strict_cats = [f.category for f in strict_auditor.findings]
    assert any("PAREN_REDUNDANCY" in c for c in strict_cats)
    assert any("TERM_DRIFT" in c for c in strict_cats)
    assert any("非中立・メタ表現" in c for c in strict_cats)
    assert any("EXCESSIVE_TABLES" in c for c in strict_cats)
