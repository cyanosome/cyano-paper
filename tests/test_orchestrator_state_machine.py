# tests/test_orchestrator_state_machine.py - ConvergenceOrchestrator ステートマシンテスト
from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
import pytest

from backend.engine.orchestrator.scorer import DefectScorer
from backend.engine.orchestrator.state_machine import ConvergenceOrchestrator, OrchestratorState


@pytest.fixture
def temp_orchestrator_env(tmp_path: Path) -> Path:
    """オーケストレータ検証用の独立したワークスペース環境を作成"""
    workspace = tmp_path / "orchestrator_workspace"
    workspace.mkdir()

    src_dir = workspace / "sample_src"
    src_dir.mkdir()
    bib_dir = workspace / "bib"
    bib_dir.mkdir()
    context_dir = workspace / "context"
    context_dir.mkdir()
    schema_dir = context_dir / "schema"
    schema_dir.mkdir()
    data_dir = workspace / "data"
    data_dir.mkdir()
    dist_dir = workspace / "dist"
    dist_dir.mkdir()

    repo_root = Path(__file__).resolve().parent.parent

    # スキーマおよびアンカーのコピー
    real_schema = repo_root / "templates" / "schemas" / "anchor.schema.json"
    real_anchor = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    if real_schema.exists():
        (schema_dir / "anchor.schema.json").write_text(real_schema.read_text(encoding="utf-8"), encoding="utf-8")
    anchor_data = {}
    if real_anchor.exists():
        anchor_text = real_anchor.read_text(encoding="utf-8")
        (context_dir / "anchor.sample.json").write_text(anchor_text, encoding="utf-8")
        anchor_data = json.loads(anchor_text)

    contribs = anchor_data.get("contributions", [])
    intro_contrib_lines = "\n".join(
        f"{i}. **{c['title']}：**\n   {c['title']} を示す。"
        for i, c in enumerate(contribs, 1)
    )
    eval_contrib_lines = "\n".join(
        f"{c['title']} に関する {c.get('expected_metric', 'metric')} を計測した。レイテンシは 5.4秒、有効性評価を確認した。"
        for c in contribs
    )
    concl_contrib_lines = "\n".join(
        f"本稿では {c['title']} について総括した。"
        for c in contribs
    )

    # 実験DB
    real_db = repo_root / "projects" / "course-navi-syllabus" / "shared" / "experiments.db"
    if real_db.exists():
        shutil.copy(real_db, data_dir / "experiments.db")

    # references.bib
    (bib_dir / "references.bib").write_text(
        """
@article{sample2026,
  author = {情報 太郎},
  title = {テスト論文},
  year = {2026}
}
@inproceedings{vaswani2017attention,
  author = {Ashish Vaswani},
  title = {Attention is All you Need},
  year = {2017}
}
""",
        encoding="utf-8",
    )

    # クリーンな章ファイル群の作成 (ADR-0007, ADR-0008, ADR-0009 準拠)
    chapters = [
        ("00_abstract.md", "---\ntitle: テスト\nabstract: |\n  提案手法の要旨である。本稿は自律執筆基盤を提案する。\n---\n"),
        (
            "01_introduction.md",
            "# 1. はじめに\n\n"
            "背景を述べる [@sample2026]．\n\n"
            "## 1.4 本論文の主な貢献\n\n"
            f"{intro_contrib_lines}\n",
        ),
        ("02_related_work.md", "# 2. 関連研究\n\n先行研究をサーベイする [@vaswani2017attention]．\n"),
        (
            "03_proposed_method.md",
            "# 3. 提案手法\n\n"
            "![アーキテクチャ](assets/arch.png){#fig:arch}\n\n"
            "提案手法の構成を @fig:arch に示す．$$ E = mc^2 $${#eq:energy}\n"
            "関係式を @eq:energy に示す．\n",
        ),
        (
            "04_implementation.md",
            "# 4. 実装\n\n"
            "Table: 実装環境 {#tbl:env}\n\n"
            "| OS | Linux |\n\n"
            "環境を @tbl:env に示す．\n",
        ),
        (
            "05_evaluation.md",
            "# 5. 実験と考察\n\n"
            "Table: 評価結果 {#tbl:results}\n\n"
            "| 提案手法 | 5.4秒 | 98.2% |\n\n"
            "評価結果を @tbl:results に示す．latency は 5.4秒であった．\n"
            f"{eval_contrib_lines}\n\n"
            "## 5.5 妥当性への脅威\n\n"
            "内的妥当性と外的妥当性を議論する．\n",
        ),
        (
            "06_conclusion.md",
            "# 6. おわりに\n\n"
            f"{concl_contrib_lines}\n",
        ),
    ]

    for fname, content in chapters:
        (src_dir / fname).write_text(content, encoding="utf-8")

    return workspace


def test_immediate_accept_clean_draft(temp_orchestrator_env: Path):
    """クリーンな原稿に対する 1 イテレーション即時採択 (ACCEPTED) 検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"
    telemetry_file = temp_orchestrator_env / "dist" / "iteration_history.json"

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        telemetry_path=telemetry_file,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    assert result["final_state"] == OrchestratorState.ACCEPTED.value
    assert result["total_iterations"] == 1
    assert result["best_score"] <= DefectScorer.ACCEPT_THRESHOLD
    assert result["ac_intervention"] is None
    assert telemetry_file.exists()

    with open(telemetry_file, encoding="utf-8") as f:
        log_data = json.load(f)
    assert log_data["final_state"] == "ACCEPTED"
    assert len(log_data["history"]) == 1


def test_multi_turn_convergence_reviser(temp_orchestrator_env: Path):
    """3反復以内でのリライト修正による段階的収束検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    # 初期ドラフトに軽微な修正指摘 (MINOR: を行うことが可能) を6件仕込む (6 * 0.5 = 3.0 > 1.5)
    intro = src_dir / "01_introduction.md"
    intro.write_text(
        intro.read_text(encoding="utf-8")
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n選択を行うことが可能である．\n変更を行うことが可能である．\n指定を行うことが可能である．\n取得を行うことが可能である．\n",
        encoding="utf-8",
    )

    # リバイザー関数: 反復ごとにMINOR指摘を2件ずつ改訂し、十分な文字差分(>1.5%)を出してスコアを単調減少させる
    def mock_reviser(iteration: int, findings: list):
        content = intro.read_text(encoding="utf-8")
        if iteration == 1:
            revised = content.replace(
                "確認を行うことが可能である．\n参照を行うことが可能である．\n",
                "本手法によりユーザーは結果を容易に確認できる．また関連情報も即座に参照できる．\n",
            )
            intro.write_text(revised, encoding="utf-8")
        elif iteration == 2:
            revised = content.replace(
                "選択を行うことが可能である．\n変更を行うことが可能である．\n",
                "ユーザーは適切な探索パスを選択できる．さらに必要に応じてパラメータを変更できる．\n",
            )
            intro.write_text(revised, encoding="utf-8")

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        reviser_fn=mock_reviser,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    assert result["final_state"] == OrchestratorState.ACCEPTED.value
    assert result["total_iterations"] == 3
    assert result["best_score"] <= DefectScorer.ACCEPT_THRESHOLD


def test_ac_intervention_on_stagnation(temp_orchestrator_env: Path):
    """停滞発生時 (Δedit < 1.5% かつ U(t) > 1.5) の即時 Area Chair 介入発火検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    # 未解決引用 (BLOCKER: 10.0) を注入し、reviser なしで放置
    intro = src_dir / "01_introduction.md"
    intro.write_text(
        intro.read_text(encoding="utf-8") + "\n架空引用 [@unresolved_key_2026] を追加．\n",
        encoding="utf-8",
    )

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    # 原稿が全く変化しないため第2反復で停滞検知され AC 介入が発火すること
    assert result["final_state"] == OrchestratorState.AC_INTERVENTION.value
    assert result["total_iterations"] == 2
    assert result["ac_intervention"] is not None
    assert result["ac_intervention"]["reason"] == "stagnation"


def test_ac_intervention_on_score_degradation(temp_orchestrator_env: Path):
    """スコア悪化時 (U(t) >= U(t-1)) の AC 介入および最良ドラフト選択検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    # 初期ドラフト: MINOR 4件 (Score = 2.0)
    intro = src_dir / "01_introduction.md"
    intro.write_text(
        intro.read_text(encoding="utf-8")
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n選択を行うことが可能である．\n変更を行うことが可能である．\n",
        encoding="utf-8",
    )

    # リバイザー: 修正しようとして誤って BLOCKER (未解決引用) を混入させてスコア悪化
    def bad_reviser(iteration: int, findings: list):
        if iteration == 1:
            content = intro.read_text(encoding="utf-8")
            intro.write_text(content + "\n破壊的編集 [@fatal_ghost_citation_2026] を混入．\n", encoding="utf-8")

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        reviser_fn=bad_reviser,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    assert result["final_state"] == OrchestratorState.AC_INTERVENTION.value
    assert result["total_iterations"] == 2
    assert result["ac_intervention"]["reason"] == "score_degradation"
    # 第1イテレーションの方がスコアが低いため、最良ドラフトとして第1イテレーションが選出されること
    assert result["best_iteration"] == 1
    assert result["best_score"] == 2.0


def test_ac_intervention_on_max_iterations(temp_orchestrator_env: Path):
    """T_max = 3 到達時の強制打ち切りと Area Chair 介入発火検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    # 初期ドラフト: MINOR 8件 (Score = 4.0)
    intro = src_dir / "01_introduction.md"
    intro.write_text(
        intro.read_text(encoding="utf-8")
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n選択を行うことが可能である．\n変更を行うことが可能である．\n指定を行うことが可能である．\n取得を行うことが可能である．\n設定を行うことが可能である．\n登録を行うことが可能である．\n",
        encoding="utf-8",
    )

    # 毎反復で 2 件ずつ改善するが、3反復目でも 4 件残り U(3) = 2.0 > 1.5 で未達
    def slow_reviser(iteration: int, findings: list):
        content = intro.read_text(encoding="utf-8")
        if iteration == 1:
            intro.write_text(
                content.replace(
                    "確認を行うことが可能である．\n参照を行うことが可能である．\n",
                    "本提案手法を適用することにより，ユーザーは検証結果を視覚的に確認できる．また関連する学術リファレンス情報も高速に参照できる．\n",
                ),
                encoding="utf-8",
            )
        elif iteration == 2:
            intro.write_text(
                content.replace(
                    "選択を行うことが可能である．\n変更を行うことが可能である．\n",
                    "ユーザーは提示された複数のパス候補から最適な選択肢を柔軟に選択できる．さらに自身の研究関心に応じて探索制約を変更できる．\n",
                ),
                encoding="utf-8",
            )

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        reviser_fn=slow_reviser,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    # 最大反復回数3回に到達して AC 介入が発火すること
    assert result["final_state"] == OrchestratorState.AC_INTERVENTION.value
    assert result["total_iterations"] == 3
    assert result["ac_intervention"]["reason"] == "max_iterations"


def test_ac_intervention_on_oscillation(temp_orchestrator_env: Path):
    """先祖返り・振動発生時の AC 即時エスカレーション検証"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    intro = src_dir / "01_introduction.md"
    orig_text = intro.read_text(encoding="utf-8")
    draft_a = (
        orig_text
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n指定を行うことが可能である．\n取得を行うことが可能である．\n選択を行うことが可能である．\n変更を行うことが可能である．\n"
    )
    draft_b = (
        orig_text
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n指定を行うことが可能である．\n取得を行うことが可能である．\nユーザーは提示された複数のパス候補から最適な選択肢を柔軟に選択できる．さらに自身の研究関心に応じて探索制約を変更できる．\n"
    )

    intro.write_text(draft_a, encoding="utf-8")

    def oscillating_reviser(iteration: int, findings: list):
        if iteration == 1:
            # Turn 1 -> Turn 2: AからBへ変更
            intro.write_text(draft_b, encoding="utf-8")
        elif iteration == 2:
            # Turn 2 -> Turn 3: Bから再びAへ先祖返り
            intro.write_text(draft_a, encoding="utf-8")

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        reviser_fn=oscillating_reviser,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    assert result["final_state"] == OrchestratorState.AC_INTERVENTION.value
    assert result["total_iterations"] == 3
    assert result["ac_intervention"]["reason"] == "revert_oscillation"


def test_target_dir_not_found_raises(temp_orchestrator_env: Path):
    """存在しない対象ディレクトリを指定した場合に FileNotFoundError を送出すること"""
    non_existent = temp_orchestrator_env / "ghost_directory"
    with pytest.raises(FileNotFoundError) as exc_info:
        ConvergenceOrchestrator(
            workspace_root=temp_orchestrator_env,
            target_dir=non_existent,
        )
    assert "対象ディレクトリが存在しません" in str(exc_info.value)


def test_reviser_creates_extra_file_snapshot_cleanup(temp_orchestrator_env: Path):
    """リバイザーが反復途中で不正な余剰ファイルを作成した場合、最良ドラフト復元時に削除されること"""
    src_dir = temp_orchestrator_env / "sample_src"
    anchor_file = temp_orchestrator_env / "context" / "anchor.sample.json"

    intro = src_dir / "01_introduction.md"
    intro.write_text(
        intro.read_text(encoding="utf-8")
        + "\n確認を行うことが可能である．\n参照を行うことが可能である．\n選択を行うことが可能である．\n変更を行うことが可能である．\n",
        encoding="utf-8",
    )

    extra_file = src_dir / "99_unwanted_spurious.md"

    def dirty_reviser(iteration: int, findings: list):
        if iteration == 1:
            # 余剰ファイルを作成し、未解決引用でスコア悪化させる
            extra_file.write_text("# 余剰ファイル\n不正な内容 [@ghost_cite]\n", encoding="utf-8")

    orchestrator = ConvergenceOrchestrator(
        workspace_root=temp_orchestrator_env,
        target_dir=src_dir,
        anchor_file=anchor_file,
        max_iterations=3,
        reviser_fn=dirty_reviser,
        auto_commit=False,
    )

    result = orchestrator.run_convergence_loop()

    # スコア悪化で AC 介入が発火し、最良ドラフト (第1反復) が復元されること
    assert result["final_state"] == OrchestratorState.AC_INTERVENTION.value
    assert result["best_iteration"] == 1
    # 復元時に第2反復で作成された余剰ファイルがクリーンアップされていること
    assert not extra_file.exists()


