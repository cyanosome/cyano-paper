# tests/test_lint_guards.py - 汎用論文執筆システム 4大決定論的ガードの単体テスト
from __future__ import annotations

from pathlib import Path

from backend.engine.guards.lint_guards import (
    LintPolicy,
    check_coined_terms,
    check_excessive_tables_and_structure,
    check_non_neutral_claims,
    check_parenthetical_redundancy,
    extract_ssot_vocabulary,
    infer_chapter_role,
    load_lint_policy,
    mask_non_prose,
    run_all_guards,
)


def test_phase_gating_ideation_skips_all_guards():
    """ideation フェーズでは 4大ガードがすべてスキップされること"""
    bad_text = (
        "# 2. 関連研究\n\n"
        "選択過負荷(Choice Over Load)の課題は一切存在しない。\n"
        "直交要因比較実験は既存手法を凌駕する。\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
    )
    findings = run_all_guards(
        phase="ideation",
        chapter_role="related_work",
        rel_path="src/02_related_work.md",
        raw_text=bad_text,
        full_corpus_masked=mask_non_prose(bad_text),
        ssot_corpus="",
        explicit_terms=set(),
        max_pages=6,
        policy=LintPolicy(),
    )
    assert findings == []


def test_parenthetical_redundancy_detection_and_acronym_exception():
    """不要な括弧併記を検知しつつ、再利用される初出略語と数式・コードは許容すること"""
    raw = (
        "# 1. はじめに\n\n"
        "選択過負荷(Choice Over Load)が問題である。\n"
        "大規模言語モデル（LLM）を用いる。LLMは対話を支援する。\n"
        "再定義の大規模言語モデル（LLM）は重複である。\n"
        "検索（Retrieval）と一度きりの独自手法（XYZ）も不要である。\n"
        "数式 $f(x) = g(y)$ とコード `run(arg)` と引用 [@vaswani2017attention] は対象外。\n"
    )
    masked_full = mask_non_prose(raw)
    findings = check_parenthetical_redundancy("introduction", "src/01_introduction.md", raw, masked_full)
    msgs = [f.message for f in findings]

    assert any("Choice Over Load" in m for m in msgs)
    assert any("Retrieval" in m for m in msgs)
    assert any("XYZ" in m for m in msgs)
    # LLM は2回目のみ検知され、1回目の定義は許容される（計1件のみ）
    llm_hits = [m for m in msgs if "LLM" in m]
    assert len(llm_hits) == 1
    # 数式・コード・統計値は誤検知しない
    assert not any("f(x)" in m or "run(arg)" in m for m in msgs)


def test_coined_terms_respects_ssot_vocabulary(tmp_path: Path):
    """SSOT（00_abstract.md / anchor.json / policy）未登録の造語のみ検知すること"""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "00_abstract.md").write_text(
        "---\ntitle: テスト\nabstract: |\n  公開シラバス知識グラフを用いた履修探索システムを提案する。\nkeywords:\n  - 履修探索システム\n---\n",
        encoding="utf-8",
    )
    policy = LintPolicy(allowed_terms=["独自承認複合名詞"])
    ssot_corpus, explicit_terms = extract_ssot_vocabulary(tmp_path, src_dir, policy=policy)

    text = (
        "# 3. 提案手法\n\n"
        "公開シラバス知識グラフと独自承認複合名詞は許容される。\n"
        "しかし直交要因比較実験および意味的シード科目は造語候補である。\n"
    )
    findings = check_coined_terms("proposed_method", "src/03_proposed_method.md", text, ssot_corpus, explicit_terms, policy)
    msgs = [f.message for f in findings]

    assert any("直交要因比較実験" in m for m in msgs)
    assert any("意味的シード科目" in m for m in msgs)
    assert not any("公開シラバス知識グラフ" in m for m in msgs)
    assert not any("独自承認複合名詞" in m for m in msgs)


def test_non_neutral_claims_and_role_specific_rules():
    """全否定・誇張・メタ記述・関連研究過小評価・考察断定を適切に検知すること"""
    rel_text = (
        "# 2. 関連研究\n\n"
        "既存研究は一切存在しない。本手法は先行研究を凌駕する。\n"
        "同研究はオフライン評価にとどまる。本節では差異を述べる。\n"
    )
    rel_findings = check_non_neutral_claims("related_work", "src/02_related_work.md", rel_text)
    cats = [f.category for f in rel_findings]
    assert any("全否定・ゼロ強調" in c for c in cats)
    assert any("誇張対比" in c for c in cats)
    assert any("先行研究過小評価" in c for c in cats)
    assert any("メタ記述" in c for c in cats)

    # 考察章での断定解決表現
    eval_text = "# 5. 考察\n\n統合クエリによって課題を解決した．\n"
    eval_findings = check_non_neutral_claims("evaluation", "src/05_evaluation.md", eval_text)
    assert any("考察無根拠断定" in f.category for f in eval_findings)


def test_excessive_tables_and_compact_structure():
    """章別表上限超過・過大テーブル・6P制限下のIntroduction構造冗長性を検知すること"""
    policy = LintPolicy()

    rel_with_table = (
        "# 2. 関連研究\n\n"
        "| 研究 | 手法 | 課題 | 対象 | 評価指標 |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| A | B | C | D | E |\n"
    )
    rel_findings = check_excessive_tables_and_structure(
        "related_work", "src/02_related_work.md", rel_with_table, max_pages=6, policy=policy
    )
    assert any(f.severity == "MAJOR" and "過剰な表" in f.category for f in rel_findings)
    assert any(f.severity == "MINOR" and "過大テーブル警告" in f.category for f in rel_findings)

    intro_text = (
        "# 1. はじめに\n\n"
        "## 1.1 研究背景\n\n"
        "本論文の構成は以下の通りである。\n"
    )
    intro_findings = check_excessive_tables_and_structure(
        "introduction", "src/01_introduction.md", intro_text, max_pages=6, policy=policy
    )
    assert len(intro_findings) == 2
    assert all("構成冗長性" in f.category for f in intro_findings)


def test_infer_chapter_role_and_load_policy(tmp_path: Path):
    """章役割推論と lint_policy.yaml 読み込みが汎用的に動作すること"""
    assert infer_chapter_role("04_evaluation.md") == "evaluation"
    assert infer_chapter_role("02_related_work.md") == "related_work"

    tpl_dir = tmp_path / "templates" / "defaults"
    tpl_dir.mkdir(parents=True)
    (tpl_dir / "lint_policy.yaml").write_text(
        "allowed_terms:\n  - テスト承認用語\ntable_limits_by_role:\n  related_work: 1\nlong_kanji_threshold: 8\n",
        encoding="utf-8",
    )
    loaded = load_lint_policy(tmp_path)
    assert "テスト承認用語" in loaded.allowed_terms
    assert loaded.table_limits_by_role["related_work"] == 1
    assert loaded.long_kanji_threshold == 8
