# tests/test_orchestrator_scorer.py - DefectScorer 重大度欠陥スコアおよび進行度検知単体テスト
from __future__ import annotations

import pytest
from backend.engine.orchestrator.scorer import DefectScorer, FindingItem


def test_score_calculation_weights():
    """ADR-0009: 重大度重み (BLOCKER=10.0, MAJOR=3.0, MINOR=0.5, INFO=0.0) の合算検証"""
    findings = [
        FindingItem(severity="BLOCKER", category="引用", file="01.md", line=1, message="未解決引用"),
        FindingItem(severity="MAJOR", category="文体", file="02.md", line=10, message="主観的推測"),
        FindingItem(severity="MAJOR", category="バジェット", file="03.md", line=None, message="超過"),
        FindingItem(severity="MINOR", category="表現", file="04.md", line=5, message="冗長表現"),
        FindingItem(severity="MINOR", category="表現", file="04.md", line=8, message="サ変冗長"),
        FindingItem(severity="MINOR", category="表現", file="04.md", line=12, message="語彙調整"),
        FindingItem(severity="INFO", category="情報", file="ref.bib", line=None, message="未使用文献"),
    ]

    result = DefectScorer.calculate_score(findings)
    # 10.0 * 1 + 3.0 * 2 + 0.5 * 3 = 10.0 + 6.0 + 1.5 = 17.5
    assert result.score == 17.5
    assert result.n_blocker == 1
    assert result.n_major == 2
    assert result.n_minor == 3
    assert result.is_accepted is False


def test_acceptance_threshold_boundary():
    """採択基準境界値 (U(t) <= 1.5 ∧ N_BLOCKER=0 ∧ N_MAJOR=0) の検証"""
    # 1. MINOR 3件: score = 1.5 -> 採択
    minors_3 = [
        FindingItem("MINOR", "cat", "f.md", 1, "m1"),
        FindingItem("MINOR", "cat", "f.md", 2, "m2"),
        FindingItem("MINOR", "cat", "f.md", 3, "m3"),
    ]
    res_3 = DefectScorer.calculate_score(minors_3)
    assert res_3.score == 1.5
    assert res_3.is_accepted is True

    # 2. MINOR 4件: score = 2.0 -> 不採択
    minors_4 = minors_3 + [FindingItem("MINOR", "cat", "f.md", 4, "m4")]
    res_4 = DefectScorer.calculate_score(minors_4)
    assert res_4.score == 2.0
    assert res_4.is_accepted is False

    # 3. MAJOR 1件: score = 3.0 -> 不採択
    major_1 = [FindingItem("MAJOR", "cat", "f.md", 1, "m1")]
    res_m = DefectScorer.calculate_score(major_1)
    assert res_m.score == 3.0
    assert res_m.is_accepted is False

    # 4. BLOCKER 1件: score = 10.0 -> 不採択
    blocker_1 = [FindingItem("BLOCKER", "cat", "f.md", 1, "b1")]
    res_b = DefectScorer.calculate_score(blocker_1)
    assert res_b.score == 10.0
    assert res_b.is_accepted is False

    # 5. 指摘ゼロ: score = 0.0 -> 採択
    res_clean = DefectScorer.calculate_score([])
    assert res_clean.score == 0.0
    assert res_clean.is_accepted is True

    # 6. 辞書型入力のダックタイピング対応
    dict_findings = [{"severity": "MINOR"}, {"severity": "MINOR"}]
    res_dict = DefectScorer.calculate_score(dict_findings)
    assert res_dict.score == 1.0
    assert res_dict.is_accepted is True


def test_edit_distance_computation():
    """difflib SequenceMatcher による正規化編集非類似度 (0.0 - 1.0) の検証"""
    # 両者空
    assert DefectScorer.compute_edit_distance("", "") == 0.0
    # 完全一致
    text = "これはテスト原稿の共通本文です。"
    assert DefectScorer.compute_edit_distance(text, text) == 0.0
    # 完全相違
    diff_a = "あああああああああああああああ"
    diff_b = "いいいいいいいいいいいいいいい"
    dist = DefectScorer.compute_edit_distance(diff_a, diff_b)
    assert dist == 1.0
    # 微小差分
    orig = "本稿ではマルチエージェントシステムを提案する．"
    mod = "本稿ではマルチエージェントシステムを実証する．"
    dist_mod = DefectScorer.compute_edit_distance(orig, mod)
    assert 0.0 < dist_mod < 0.2


def test_evaluate_progression_initial_turn():
    """初回イテレーション時の進行度判定"""
    scores = [12.0]
    drafts = ["初期ドラフト本文"]
    prog = DefectScorer.evaluate_progression(scores, drafts)
    assert prog.iteration == 1
    assert prog.score == 12.0
    assert prog.delta_prev == 1.0
    assert prog.delta_two_prev is None
    assert prog.is_stagnated is False
    assert prog.is_oscillating is False
    assert prog.is_degraded is False


def test_evaluate_progression_stagnation():
    """停滞検知 (Δedit < 0.015 かつ U(t) > 1.5) の検証"""
    scores = [10.0, 10.0]
    drafts = [
        "十分に長い共通ドラフト本文行1\n十分に長い共通ドラフト本文行2\n十分に長い共通ドラフト本文行3\n",
        "十分に長い共通ドラフト本文行1\n十分に長い共通ドラフト本文行2\n十分に長い共通ドラフト本文行3\n",
    ]
    prog = DefectScorer.evaluate_progression(scores, drafts)
    assert prog.iteration == 2
    assert prog.delta_prev == 0.0
    assert prog.is_stagnated is True

    # スコアが合格基準内の場合 (U(t) <= 1.5) は停滞とみなさない
    scores_ok = [1.0, 1.0]
    prog_ok = DefectScorer.evaluate_progression(scores_ok, drafts)
    assert prog_ok.is_stagnated is False


def test_evaluate_progression_oscillation():
    """先祖返り・振動検知 (Δ(t, t-2) < Δ(t, t-1) * 0.3) の検証"""
    draft_v1 = "第1章はじめに: 本稿では提案手法Aを詳細に解説する．\n" * 10
    draft_v2 = "第1章はじめに: 本稿では既存手法Bとの比較を徹底的に述べる．\n" * 10
    draft_v3 = "第1章はじめに: 本稿では提案手法Aを詳細に解説する．!\n" * 10  # v1とほぼ同一

    scores = [15.0, 12.0, 13.0]
    drafts = [draft_v1, draft_v2, draft_v3]

    prog = DefectScorer.evaluate_progression(scores, drafts)
    assert prog.iteration == 3
    assert prog.is_oscillating is True


def test_evaluate_progression_degradation():
    """スコア悪化検知 (U(t) >= U(t-1)) の検証"""
    scores_worse = [5.0, 8.0]
    drafts = ["ドラフトA", "ドラフトB"]
    prog_worse = DefectScorer.evaluate_progression(scores_worse, drafts)
    assert prog_worse.iteration == 2
    assert prog_worse.is_degraded is True

    scores_better = [8.0, 5.0]
    prog_better = DefectScorer.evaluate_progression(scores_better, drafts)
    assert prog_better.is_degraded is False


def test_score_calculation_case_insensitivity_and_whitespace():
    """小文字・前後の空白を含む重大度表記でも正しくスコア集計されること"""
    findings = [
        FindingItem("blocker", "cat", "f1.md", 1, "m1"),
        FindingItem("  major  ", "cat", "f2.md", 2, "m2"),
        FindingItem("Minor", "cat", "f3.md", 3, "m3"),
    ]
    res = DefectScorer.calculate_score(findings)
    # 10.0 * 1 + 3.0 * 1 + 0.5 * 1 = 13.5
    assert res.score == 13.5
    assert res.n_blocker == 1
    assert res.n_major == 1
    assert res.n_minor == 1
    assert res.is_accepted is False
    assert findings[0].weight == 10.0
    assert findings[1].weight == 3.0
    assert findings[2].weight == 0.5


def test_edit_distance_with_none_inputs():
    """None が渡された場合でも TypeError を起こさず安全に処理できること"""
    assert DefectScorer.compute_edit_distance(None, None) == 0.0
    assert DefectScorer.compute_edit_distance("abc", None) == 1.0
    assert DefectScorer.compute_edit_distance(None, "abc") == 1.0

