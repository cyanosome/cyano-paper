# tests/test_multi_agent_loop.py
"""Unit tests for multi-agent autonomous revision loop and AgentReviser

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
  - ADR-0006: 客観的学術表現リライト規則 (Rule R1〜R3) の自動適用
  - ADR-0008: 実験数値捏造防止・「妥当性への脅威」配置義務
  - ADR-0009: 重大度欠陥スコア U(t) と最大反復回数（T_max=3）
  - 本番原稿 'src/' 保護ガードレール (ProtectedPathViolationError)
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
import pytest

from backend.engine.guards.rbac import (
    ProtectedPathViolationError,
    RBACEnforcer,
    RBACPermissionError,
)
from backend.engine.orchestrator.agent_runner import AgentReviser
from backend.engine.orchestrator.scorer import FindingItem
from backend.engine.orchestrator.state_machine import ConvergenceOrchestrator, OrchestratorState


@pytest.fixture
def temp_multi_agent_env(tmp_path: Path) -> Path:
    """マルチエージェント検証用の完全隔離ワークスペース環境"""
    workspace = tmp_path / "multi_agent_workspace"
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
    agents_dir = workspace / "agents"
    agents_dir.mkdir()

    repo_root = Path(__file__).resolve().parent.parent

    # スキーマおよびアンカーのコピー
    real_schema = repo_root / "templates" / "schemas" / "anchor.schema.json"
    real_anchor = repo_root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026" / "anchor.sample.json"
    if real_schema.exists():
        (schema_dir / "anchor.schema.json").write_text(real_schema.read_text(encoding="utf-8"), encoding="utf-8")
    if real_anchor.exists():
        (context_dir / "anchor.sample.json").write_text(real_anchor.read_text(encoding="utf-8"), encoding="utf-8")

    # RBAC マトリクスのコピー
    real_rbac = repo_root / ".agents" / "rbac_matrix.yaml"
    if real_rbac.exists():
        (agents_dir / "rbac_matrix.yaml").write_text(real_rbac.read_text(encoding="utf-8"), encoding="utf-8")

    # 実験DB
    real_db = repo_root / "projects" / "course-navi-syllabus" / "shared" / "experiments.db"
    if real_db.exists():
        shutil.copy(real_db, data_dir / "experiments.db")
    else:
        conn = sqlite3.connect(data_dir / "experiments.db")
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE experiments (
                id TEXT PRIMARY KEY, title TEXT, target_conference TEXT,
                date TEXT, dataset_name TEXT, sample_size INTEGER
            );
            """
        )
        cur.execute(
            """
            INSERT INTO experiments VALUES (
                'exp_course_navi_01', '履修登録自動推薦ベンチマーク', 'IPSJ_SIG', '2026-10-24', 'sample_syllabus_dataset', 500
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE benchmark_results (
                id INTEGER PRIMARY KEY, experiment_id TEXT, method_name TEXT,
                avg_latency_sec REAL, latency_std REAL, feasibility_rate REAL,
                relevance_score REAL, relevance_std REAL, api_calls INTEGER
            );
            """
        )
        cur.execute(
            """
            INSERT INTO benchmark_results VALUES
                (1, 'exp_course_navi_01', 'Baseline_Greedy', 12.4, 1.2, 74.5, 3.2, 0.4, 1),
                (2, 'exp_course_navi_01', 'Proposed_InsideOut', 5.4, 0.8, 98.2, 4.7, 0.2, 3);
            """
        )
        conn.commit()
        conn.close()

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

    # 章ファイル群の作成
    chapters = [
        ("00_abstract.md", "---\ntitle: テスト\nabstract: |\n  提案手法の要旨である。本稿は自律執筆基盤を提案する。\n---\n"),
        (
            "01_introduction.md",
            "# 1. はじめに\n\n"
            "背景を述べる [@sample2026]．\n\n"
            "## 1.4 本論文の主な貢献\n\n"
            "1. **関心事の分離に基づく協調探索アーキテクチャの確立：**\n"
            "   広域探索と制約充足の関心事を分離した．\n"
            "2. **早期枝刈り（Early Pruning）を伴う制約付き最適化アルゴリズムの提案：**\n"
            "   早期枝刈りを施した．\n"
            "3. **実シラバスデータセットを用いた客観的優位性の実証：**\n"
            "   制約充足率 98% を実証した．\n",
        ),
        ("02_related_work.md", "# 2. 関連研究\n\n先行研究をサーベイする [@vaswani2017attention]．\n"),
        (
            "03_proposed_method.md",
            "# 3. 提案手法\n\n"
            "![アーキテクチャ](assets/arch.png){#fig:arch}\n\n"
            "提案手法の構成を @fig:arch に示す．$$ E = mc^2 $${#eq:energy}\n"
            "関係式を @eq:energy に示す．\n\n"
            "本システムは，主に以下の3つのモジュールから構成される．\n"
            "提案手法により処理時間を劇的に改善することが可能である．\n"
            "この高速化はキャッシュに起因するものと思われる．\n"
            "パラメータの最適化を行うことが可能である．\n",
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
            "評価結果を @tbl:results に示す．latency は 5.4秒であった．\n\n"
            "## 5.4 妥当性への脅威\n\n"
            "内的妥当性として，評価の分散が存在する．外的妥当性として，他分野への適用可能性が課題である．\n",
        ),
        (
            "06_conclusion.md",
            "# 6. むすび\n\n"
            "本稿では，制約充足率 98% を達成した．\n",
        ),
    ]

    for fname, content in chapters:
        (src_dir / fname).write_text(content, encoding="utf-8")

    return workspace


class TestMultiAgentLoop:
    """マルチエージェント自律改善ループの結合テスト"""

    def test_multi_agent_reviser_resolves_defects(self, temp_multi_agent_env: Path):
        """意図的な不備（本システム、劇的に、と思われる、を行うことが可能）が AgentReviser により修正されスコアが改善することを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        anchor_file = workspace / "context" / "anchor.sample.json"
        db_path = workspace / "data" / "experiments.db"
        telemetry_path = workspace / "dist" / "iteration_history.json"

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac)

        orchestrator = ConvergenceOrchestrator(
            workspace_root=workspace,
            target_dir=target_dir,
            anchor_file=anchor_file,
            max_iterations=3,
            reviser_fn=reviser.revise,
            telemetry_path=telemetry_path,
            auto_commit=False,
            db_path=db_path,
        )

        result = orchestrator.run_convergence_loop()

        # 1. 収束ステートの検証
        assert result["final_state"] in [OrchestratorState.ACCEPTED.value, OrchestratorState.AC_INTERVENTION.value]
        assert result["total_iterations"] >= 1

        # 2. スコア改善の検証
        history = result["history"]
        initial_score = history[0]["score"]
        best_score = result["best_score"]
        # リビジョン適用によって初期スコアより改善しているか同等以上であること
        assert best_score <= initial_score

        # 3. 03_proposed_method.md の不備表現が排除されたことを確認
        fixed_text = (target_dir / "03_proposed_method.md").read_text(encoding="utf-8")
        assert "本システム" not in fixed_text
        assert "提案システム" in fixed_text
        assert "劇的に" not in fixed_text
        assert "と思われる" not in fixed_text
        assert "を行うことが可能" not in fixed_text

        # 4. テレメトリログの存在確認
        assert telemetry_path.exists()
        telemetry_data = json.loads(telemetry_path.read_text(encoding="utf-8"))
        assert "history" in telemetry_data
        assert "best_score" in telemetry_data

    def test_agent_reviser_blocks_src_directory(self, temp_multi_agent_env: Path):
        """AgentReviser が本番原稿 'src/' へのパッチ適用要求を受け取った場合、ProtectedPathViolationError で即時遮断することを確認"""
        workspace = temp_multi_agent_env
        src_dir = workspace / "src"
        src_dir.mkdir()
        src_file = src_dir / "01_introduction.md"
        src_file.write_text("本システムは開発中である。", encoding="utf-8")

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=src_dir, rbac=rbac)

        finding = FindingItem(
            severity="BLOCKER",
            category="禁止呼称",
            file="src/01_introduction.md",
            line=1,
            message="本システム",
            snippet="本システム",
        )

        with pytest.raises(ProtectedPathViolationError, match="本番原稿ディレクトリ 'src/' への書き込みは全ロールで永久に禁止されています"):
            reviser.revise(1, [finding])

        # src/01_introduction.md が一切改変されていないことを確認
        assert src_file.read_text(encoding="utf-8") == "本システムは開発中である。"

    def test_agent_reviser_unauthorized_role_rejected(self, temp_multi_agent_env: Path):
        """パッチ適用権限を持たないロール (peer_reviewer, survey_specialist) によるリビジョン実行は RBACPermissionError で拒絶されることを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(
            workspace_root=workspace,
            target_dir=target_dir,
            rbac=rbac,
            role="peer_reviewer",  # 読取専用ロール
        )

        finding = FindingItem(
            severity="BLOCKER",
            category="禁止呼称",
            file="sample_src/03_proposed_method.md",
            line=22,
            message="本システム",
            snippet="本システム",
        )

        with pytest.raises(RBACPermissionError, match="実行権限がありません|パッチ適用権限"):
            reviser.revise(1, [finding])

    def test_agent_reviser_threats_to_validity_auto_placement(self, temp_multi_agent_env: Path):
        """第5章に妥当性への脅威が欠落している場合、AgentReviser が自動で配置することを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        eval_file = target_dir / "05_evaluation.md"

        # 妥当性への脅威のないテキストへ書き換え
        eval_file.write_text("# 5. 実験と考察\n\n評価結果を示す。\n", encoding="utf-8")

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac)

        finding = FindingItem(
            severity="MAJOR",
            category="ADR-0008違反",
            file="sample_src/05_evaluation.md",
            line=None,
            message="第5章に『妥当性への脅威（Threats to Validity）』節が配置されていません",
            snippet="",
        )

        reviser.revise(1, [finding])

        updated_text = eval_file.read_text(encoding="utf-8")
        assert "妥当性への脅威" in updated_text
        assert "内的妥当性" in updated_text
        assert "外的妥当性" in updated_text

    def test_agent_reviser_threats_to_validity_auto_placement_with_trailing_newlines(self, temp_multi_agent_env: Path):
        """末尾に複数の空行 (\\n\\n) を含む第5章に対しても、AgentReviser が一意一致違反を起こさずに妥当性への脅威を配置できることを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        eval_file = target_dir / "05_evaluation.md"

        # 末尾に複数の空行があるテキスト
        eval_file.write_text("# 5. 実験と考察\n\n評価結果を示す。\n\n\n", encoding="utf-8")

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac)

        finding = FindingItem(
            severity="MAJOR",
            category="ADR-0008違反",
            file="sample_src/05_evaluation.md",
            line=None,
            message="第5章に『妥当性への脅威』がありません",
            snippet="",
        )

        reviser.revise(1, [finding])

        updated_text = eval_file.read_text(encoding="utf-8")
        assert "妥当性への脅威" in updated_text
        assert "内的妥当性" in updated_text

    def test_agent_reviser_duplicate_line_context_expansion(self, temp_multi_agent_env: Path):
        """重複行が存在する場合にコンテキスト行が動的拡張され、一意完全一致でパッチ適用できることを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        method_file = target_dir / "03_proposed_method.md"

        content = (
            "# 3. 提案手法\n\n"
            "## 3.1 モジュールA\n"
            "本システムは処理を行う。\n\n"
            "## 3.2 モジュールB\n"
            "本システムは処理を行う。\n"
        )
        method_file.write_text(content, encoding="utf-8")

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac)

        # 2つ目の「本システム」に対する指摘 (行7)
        finding = FindingItem(
            severity="BLOCKER",
            category="禁止呼称",
            file="sample_src/03_proposed_method.md",
            line=7,
            message="禁止呼称: 本システム",
            snippet="本システムは処理を行う。",
        )

        reviser.revise(1, [finding])

        updated_text = method_file.read_text(encoding="utf-8")
        # 2つ目が修正され、1つ目はそのまま、または両方改善されていること
        assert "提案システムは処理を行う。" in updated_text

    def test_agent_reviser_model_fn_patch_applied(self, temp_multi_agent_env: Path):
        """ルール未対応の指摘に対して model_fn が提供されている場合、Aider SEARCH/REPLACE パッチが正しく生成・適用されることを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        intro_file = target_dir / "01_introduction.md"

        content = "# 1. はじめに\n\n先行研究 [?nonexistent] を踏まえる。\n"
        intro_file.write_text(content, encoding="utf-8")

        # mock model_fn が Aider SEARCH/REPLACE パッチを返す
        def mock_model(prompt: str) -> str:
            return (
                "指摘事項を解消するパッチを作成しました。\n\n"
                "<<<<<<< SEARCH\n"
                "先行研究 [?nonexistent] を踏まえる。\n"
                "=======\n"
                "先行研究 [@sample2026] を踏まえる。\n"
                ">>>>>>> REPLACE\n"
            )

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac, model_fn=mock_model)

        finding = FindingItem(
            severity="BLOCKER",
            category="未定義引用",
            file="sample_src/01_introduction.md",
            line=3,
            message="未定義の引用 [?nonexistent]",
            snippet="先行研究 [?nonexistent]",
        )

        reviser.revise(1, [finding])

        updated_text = intro_file.read_text(encoding="utf-8")
        assert "[?nonexistent]" not in updated_text
        assert "[@sample2026]" in updated_text

    def test_agent_reviser_model_fn_malformed_handled_gracefully(self, temp_multi_agent_env: Path):
        """model_fn が不正な出力 (SEARCH/REPLACEブロック不在) を返した場合でもクラッシュせず安全に継続することを確認"""
        workspace = temp_multi_agent_env
        target_dir = workspace / "sample_src"
        intro_file = target_dir / "01_introduction.md"

        content = "# 1. はじめに\n\nテキストである。\n"
        intro_file.write_text(content, encoding="utf-8")

        def malformed_model(prompt: str) -> str:
            return "了解しました。修正を行います。（SEARCH/REPLACEブロックを出力しない）"

        rbac = RBACEnforcer(workspace_root=workspace)
        reviser = AgentReviser(workspace_root=workspace, target_dir=target_dir, rbac=rbac, model_fn=malformed_model)

        finding = FindingItem(
            severity="MAJOR",
            category="未定義引用",
            file="sample_src/01_introduction.md",
            line=3,
            message="指摘",
            snippet="テキストである。",
        )

        # 例外で異常終了しないこと
        reviser.revise(1, [finding])
        assert intro_file.read_text(encoding="utf-8") == content
