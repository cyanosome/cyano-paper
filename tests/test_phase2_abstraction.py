# tests/test_phase2_abstraction.py - Phase 2 実装リポ連携 & 実験メトリクス・スキーマ駆動化のテスト
from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from backend.engine.orchestrator.triangular_aligner import TriangularAligner
from backend.engine.build.generate_eval_figures import generate_evaluation_figures
from backend.engine.bridge.index_git_history import resolve_repo_path
from backend.engine.bridge.index_system_assets import generate_system_overview
from backend.engine.context.project_context import resolve_target_code_repo
from backend.mcp_hub.tools.git_tool import GitTool
from backend.mcp_hub.tools.metrics_tool import MetricsTool


def _init_dummy_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "detector.py").write_text(
        "class ObjectDetector:\n    def predict(self, img):\n        return []\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "feat(core): add ObjectDetector"], cwd=repo_dir, check=True, capture_output=True)


def test_target_code_repo_resolution_and_generic_indexing(tmp_path: Path, monkeypatch):
    """project.yaml の source_code.repos[] と TARGET_CODE_REPO から任意リポを解決・解析できること"""
    ws = tmp_path / "ws"
    proj_dir = ws / "projects" / "vision-lab"
    proj_dir.mkdir(parents=True)

    dummy_repo = tmp_path / "vision-detector-repo"
    _init_dummy_git_repo(dummy_repo)

    (proj_dir / "project.yaml").write_text(
        f"project_id: vision-lab\nsource_code:\n  repos:\n    - name: main\n      path: {dummy_repo}\n",
        encoding="utf-8",
    )

    resolved = resolve_target_code_repo(ws, project_id="vision-lab")
    assert resolved == dummy_repo.resolve()

    # GitTool が project_id 経由でダミーリポを照会できること
    git_tool = GitTool(workspace_root=ws, project_id="vision-lab")
    res = git_tool._run_git_read_command(["log", "-n", "1", "--oneline"])
    assert res["success"] is True
    assert "ObjectDetector" in res["output"]

    # index_system_assets が他プロジェクトリポでも汎用概要を生成できること
    out_md = proj_dir / "system_overview.md"
    generate_system_overview(resolved, out_md)
    overview = out_md.read_text(encoding="utf-8")
    assert "ObjectDetector" in overview
    assert "detector.py" in overview

    # TARGET_CODE_REPO 環境変数が最優先されること
    env_repo = tmp_path / "env-override-repo"
    _init_dummy_git_repo(env_repo)
    monkeypatch.setenv("TARGET_CODE_REPO", str(env_repo))
    assert resolve_target_code_repo(ws, project_id="vision-lab") == env_repo.resolve()
    assert resolve_repo_path(project_id="vision-lab") == env_repo.resolve()


def test_custom_evaluation_schema_drives_metrics_aligner_and_figures(tmp_path: Path):
    """course-navi 以外の独自 evaluation_schema.yaml で MetricsTool / TriangularAligner / 図表生成が動くこと"""
    ws = tmp_path / "ws"
    proj_dir = ws / "projects" / "vision-lab"
    paper_dir = proj_dir / "papers" / "paper-1"
    (paper_dir / "src").mkdir(parents=True)
    (ws / "config").mkdir(parents=True)

    # 独自評価スキーマ (vision_eval_results + map_at_50 / fps)
    schema_path = proj_dir / "evaluation_schema.yaml"
    schema_path.write_text(
        "required_tables:\n  - vision_eval_results\n"
        "allowed_tables:\n  - vision_eval_results\n"
        "blocked_legacy_experiment_ids: []\n"
        "blocked_legacy_tables: []\n"
        "blocked_legacy_metrics: []\n"
        "allowed_metrics_by_table:\n"
        "  vision_eval_results:\n    - map_at_50\n    - fps\n"
        "metric_aliases:\n"
        "  map_at_50: [mAP, 検出精度]\n"
        "figures:\n"
        "  - id: vision_comp\n"
        "    table: vision_eval_results\n"
        "    group_col: category_id\n"
        "    condition_col: condition_id\n"
        "    groups:\n      - id: Day\n        label: Daytime\n"
        "    conditions:\n      - id: M1\n        label: Baseline\n      - id: M2\n        label: Proposed\n"
        "    panels:\n      - metric: map_at_50\n        title: Detection Accuracy\n        ylabel: mAP@50\n        ylim: [0.0, 1.0]\n",
        encoding="utf-8",
    )

    db_path = ws / "data" / "vision_exp.db"
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("CREATE TABLE experiments (id TEXT PRIMARY KEY, name TEXT);")
    cur.execute("INSERT INTO experiments VALUES ('exp_v1', 'Vision Eval');")
    cur.execute(
        "CREATE TABLE vision_eval_results ("
        "experiment_id TEXT, category_id TEXT, condition_id TEXT, method_name TEXT, map_at_50 REAL, fps REAL);"
    )
    cur.execute("INSERT INTO vision_eval_results VALUES ('exp_v1', 'Day', 'M1', 'Baseline', 0.71, 30.0);")
    cur.execute("INSERT INTO vision_eval_results VALUES ('exp_v1', 'Day', 'M2', 'Proposed', 0.88, 42.5);")
    conn.commit()
    conn.close()

    (paper_dir / "paper.yaml").write_text(
        "evaluation:\n  active_experiment_id: exp_v1\n  experiments_db: data/vision_exp.db\n",
        encoding="utf-8",
    )

    # 1. MetricsTool 検証
    server = MCPServer("test-vision")
    mtool = MetricsTool(workspace_root=ws, project_id="vision-lab", paper_id="paper-1")
    mtool.register(server)
    tools = {t.name: t.fn for t in server._tool_manager.list_tools()}

    summary = tools["metrics_get_experiment_summary"]()
    assert summary["found"] is True
    assert len(summary["vision_eval_results"]) == 2

    verify = tools["metrics_verify_claim_value"](
        method_name="Proposed", metric_name="map_at_50", claimed_value=0.88
    )
    assert verify["verified"] is True
    assert verify["table"] == "vision_eval_results"

    # 2. TriangularAligner 検証
    (paper_dir / "anchor.json").write_text(
        json.dumps(
            {
                "contributions": [
                    {
                        "id": "C1",
                        "title": "高精度物体検出",
                        "claim_ja": "物体検出精度を向上させる。",
                        "expected_metric": "map_at_50",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (paper_dir / "src" / "01_introduction.md").write_text("# 1. はじめに\n\n物体検出の検出精度を高める。\n", encoding="utf-8")
    (paper_dir / "src" / "05_evaluation.md").write_text("# 5. 実験\n\nmAPは0.88を達成した。\n", encoding="utf-8")
    (paper_dir / "src" / "06_conclusion.md").write_text("# 6. むすび\n\n物体検出の検出精度向上を確認した。\n", encoding="utf-8")

    anchor_data = json.loads((paper_dir / "anchor.json").read_text(encoding="utf-8"))
    aligner = TriangularAligner(
        workspace_root=ws, db_path=db_path, project_id="vision-lab", paper_id="paper-1"
    )
    records, findings = aligner.run_alignment(
        anchor_data=anchor_data,
        sec1_text=(paper_dir / "src" / "01_introduction.md").read_text(encoding="utf-8"),
        sec5_text=(paper_dir / "src" / "05_evaluation.md").read_text(encoding="utf-8"),
        sec6_text=(paper_dir / "src" / "06_conclusion.md").read_text(encoding="utf-8"),
    )
    assert len(records) == 1
    assert records[0].status == "ALIGNED"
    assert not any(f.severity == "BLOCKER" for f in findings)

    # 3. generate_eval_figures スキーマ駆動 PNG 生成検証
    out_png = paper_dir / "assets" / "vision_comp.png"
    generate_evaluation_figures(
        db_path=str(db_path),
        out_png_path=str(out_png),
        schema_path=str(schema_path),
        project_id="vision-lab",
        paper_id="paper-1",
    )
    assert out_png.exists() and out_png.stat().st_size > 1000
