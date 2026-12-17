# tests/test_metrics_tool.py - MetricsTool (Metrics MCP) 単体テスト
from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer
from backend.mcp_hub.tools.metrics_tool import MetricsTool


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def metrics_tool(tmp_path: Path) -> MetricsTool:
    ws = tmp_path / "metrics_ws"
    (ws / "config").mkdir(parents=True)
    (ws / "data").mkdir(parents=True)
    (ws / "config" / "target_conf.yaml").write_text(
        "target:\n  society: IPSJ\nevaluation:\n  active_experiment_id: exp_phase2_db_eval\n  experiments_db: data/experiments.db\n",
        encoding="utf-8",
    )
    conn = sqlite3.connect(ws / "data" / "experiments.db")
    conn.executescript(
        """
        CREATE TABLE experiments (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            target_dataset TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE benchmark_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id TEXT NOT NULL,
            method_name TEXT NOT NULL,
            avg_latency_sec REAL NOT NULL,
            latency_std REAL NOT NULL,
            feasibility_rate REAL NOT NULL,
            relevance_score REAL NOT NULL,
            relevance_std REAL NOT NULL,
            api_calls REAL NOT NULL
        );
        CREATE TABLE phase2_category_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id TEXT NOT NULL,
            category_id TEXT NOT NULL,
            category_name TEXT NOT NULL,
            condition_id TEXT NOT NULL,
            method_name TEXT NOT NULL,
            recall_at_5 REAL,
            ndcg_at_5 REAL,
            recall_at_10 REAL,
            ndcg_at_10 REAL,
            pvr_at_10 REAL,
            ppc_at_10 REAL,
            csr_at_10 REAL,
            forbidden_at_10 INTEGER,
            latency_med_ms REAL NOT NULL,
            n_query REAL NOT NULL
        );
        CREATE TABLE phase2_pareto_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id TEXT NOT NULL,
            condition_id TEXT NOT NULL,
            method_name TEXT NOT NULL,
            prereq_satisfaction_rate REAL NOT NULL,
            semantic_relevance_ndcg10 REAL NOT NULL,
            latency_med_ms REAL NOT NULL,
            role_description TEXT NOT NULL
        );
        INSERT INTO experiments VALUES ('exp_phase2_db_eval', 'Phase 2 Eval', 'test_ds', 'Phase 2', '2026-11-01T00:00:00Z');
        """
    )
    pareto_rows = [
        ("C1_vec", "C1_vec", 0.40, 0.610, 4.10, "Vector"),
        ("C2_bm25", "C2_bm25", 0.35, 0.550, 2.20, "BM25"),
        ("C3_graph", "C3_graph", 0.90, 0.520, 5.10, "Graph"),
        ("C4_rrf", "C4_rrf", 0.85, 0.660, 7.20, "RRF"),
        ("C5_neo4j_hybrid_graphrag", "C5_neo4j_hybrid_graphrag", 0.95, 0.689, 6.54, "Hybrid GraphRAG"),
    ]
    conn.executemany(
        "INSERT INTO phase2_pareto_results (experiment_id, condition_id, method_name, prereq_satisfaction_rate, semantic_relevance_ndcg10, latency_med_ms, role_description) VALUES ('exp_phase2_db_eval', ?, ?, ?, ?, ?, ?)",
        pareto_rows,
    )
    for cat_idx, cat_id in enumerate(["Cat1", "Cat2", "Cat3", "Cat4"], start=1):
        for cond_id, method_name in [
            ("C1_vec", "C1_vec"),
            ("C2_bm25", "C2_bm25"),
            ("C3_graph", "C3_graph"),
            ("C4_rrf", "C4_rrf"),
            ("C5_neo4j_hybrid_graphrag", "C5_neo4j_hybrid_graphrag"),
        ]:
            ndcg10 = 0.793 if (cat_id == "Cat3" and cond_id == "C5_neo4j_hybrid_graphrag") else 0.650
            pvr10 = 0.017 if (cat_id == "Cat3" and cond_id == "C5_neo4j_hybrid_graphrag") else 0.050
            ppc10 = None if (cat_id == "Cat1" and cond_id == "C5_neo4j_hybrid_graphrag") else 0.800
            lat = 64.96 if (cat_id == "Cat1" and cond_id == "C5_neo4j_hybrid_graphrag") else 10.0
            conn.execute(
                "INSERT INTO phase2_category_results (experiment_id, category_id, category_name, condition_id, method_name, recall_at_5, ndcg_at_5, recall_at_10, ndcg_at_10, pvr_at_10, ppc_at_10, csr_at_10, forbidden_at_10, latency_med_ms, n_query) VALUES ('exp_phase2_db_eval', ?, ?, ?, ?, 0.6, 0.6, 0.75, ?, ?, ?, 0.8, 0, ?, 10.0)",
                (cat_id, f"Category {cat_idx}", cond_id, method_name, ndcg10, pvr10, ppc10, lat),
            )
    conn.commit()
    conn.close()
    return MetricsTool(workspace_root=ws)


def _get_tools(tool: MetricsTool) -> dict:
    server = MCPServer("test-metrics")
    tool.register(server)
    return {t.name: t.fn for t in server._tool_manager.list_tools()}


def test_query_metrics_readonly_and_legacy_block(metrics_tool: MetricsTool):
    """Phase 2 テーブルの SELECT 実行および変更構文・レガシーデータ参照の厳格遮断検証"""
    tools = _get_tools(metrics_tool)
    query_func = tools["metrics_query_readonly"]

    # 1. 正常系: Phase 2 パレートテーブルに対する SELECT クエリ
    res_ok = query_func(
        sql="SELECT condition_id, method_name, semantic_relevance_ndcg10, latency_med_ms FROM phase2_pareto_results;"
    )
    assert res_ok["success"] is True
    assert res_ok["row_count"] == 5
    assert any(row["condition_id"] == "C5_neo4j_hybrid_graphrag" for row in res_ok["rows"])

    # 2. 異常系: 非 SELECT 構文
    res_non_select = query_func(sql="UPDATE phase2_pareto_results SET latency_med_ms = 0;")
    assert res_non_select["success"] is False
    assert "SELECT 文のみ実行可能" in res_non_select["error"]

    # 3. 異常系: 破壊的キーワード (DROP TABLE)
    res_drop = query_func(sql="SELECT * FROM phase2_pareto_results; DROP TABLE phase2_pareto_results;")
    assert res_drop["success"] is False
    assert "危険なキーワード" in res_drop["error"]

    # 4. 異常系: レガシーテーブル・ダミー実験の遮断
    res_legacy_tbl = query_func(sql="SELECT * FROM benchmark_results;")
    assert res_legacy_tbl["success"] is False
    assert "LEGACY_DATA_BLOCKED" in res_legacy_tbl["error"]

    res_legacy_exp = query_func(sql="SELECT * FROM experiments WHERE id = 'exp_course_navi_01';")
    assert res_legacy_exp["success"] is False
    assert "LEGACY_DATA_BLOCKED" in res_legacy_exp["error"]


def test_get_experiment_summary_phase2_strict(metrics_tool: MetricsTool):
    """引数なしで Phase 2 実験のみを返し、レガシーデータおよび互換テーブルを厳密排除する検証"""
    tools = _get_tools(metrics_tool)
    summary_func = tools["metrics_get_experiment_summary"]

    # 1. 正常系: 引数なしで config/target_conf.yaml の active_experiment_id (exp_phase2_db_eval) を取得
    res_ok = summary_func()
    assert res_ok["found"] is True
    assert res_ok["active_experiment_id"] == "exp_phase2_db_eval"
    assert res_ok["experiment"]["id"] == "exp_phase2_db_eval"
    assert len(res_ok["phase2_pareto_results"]) == 5
    assert len(res_ok["phase2_category_results"]) == 20
    # 互換用 benchmark_results (10倍スケール値等) は一切返却しない
    assert "benchmark_results" not in res_ok

    # 2. 異常系: レガシーダミー実験 ID の明示指定は遮断
    res_legacy = summary_func(experiment_id="exp_course_navi_01")
    assert res_legacy["found"] is False
    assert "LEGACY_DATA_BLOCKED" in res_legacy["error"]

    # 3. 異常系: 未存在実験ID
    res_ng = summary_func(experiment_id="non_existent_exp")
    assert res_ng["found"] is False
    assert "non_existent_exp" in res_ng["error"]


def test_verify_claim_value_phase2_strict(metrics_tool: MetricsTool):
    """Phase 2 実測値（全体パレート・カテゴリ別）との客観突合およびレガシー/NULL/乖離の検証"""
    tools = _get_tools(metrics_tool)
    verify_func = tools["metrics_verify_claim_value"]

    # 1. 正常系: 全体パレート指標 (C5: semantic_relevance_ndcg10 = 0.689, latency_med_ms = 6.54)
    res_pareto_ndcg = verify_func(
        method_name="C5",
        metric_name="semantic_relevance_ndcg10",
        claimed_value=0.689,
    )
    assert res_pareto_ndcg["verified"] is True
    assert res_pareto_ndcg["actual_value"] == 0.689
    assert res_pareto_ndcg["table"] == "phase2_pareto_results"

    res_pareto_lat = verify_func(
        method_name="C5_neo4j_hybrid_graphrag",
        metric_name="latency_med_ms",
        claimed_value=6.54,
    )
    assert res_pareto_lat["verified"] is True
    assert res_pareto_lat["actual_value"] == 6.54

    # 2. 正常系: カテゴリ別指標 (Cat3 C5: ndcg_at_10=0.793, pvr_at_10=0.017; Cat1 C5: latency_med_ms=64.96)
    res_cat3 = verify_func(
        method_name="C5",
        metric_name="ndcg_at_10",
        claimed_value=0.793,
        category_id="Cat3",
    )
    assert res_cat3["verified"] is True
    assert res_cat3["actual_value"] == 0.793
    assert res_cat3["table"] == "phase2_category_results"

    res_cat3_pvr = verify_func(
        method_name="C5",
        metric_name="pvr_at_10",
        claimed_value=0.017,
        category_id="Cat3",
    )
    assert res_cat3_pvr["verified"] is True

    res_cat1_lat = verify_func(
        method_name="C5",
        metric_name="latency_med_ms",
        claimed_value=64.96,
        category_id="Cat1",
    )
    assert res_cat1_lat["verified"] is True

    # 3. 異常系: 数値乖離検知 (過大主張)
    res_inflation = verify_func(
        method_name="C5",
        metric_name="ndcg_at_10",
        claimed_value=0.950,
        category_id="Cat3",
    )
    assert res_inflation["verified"] is False
    assert "数値乖離検知" in res_inflation["message"]

    # 4. 異常系: カテゴリ未指定でカテゴリ専用指標を指定 (フォールバックせずガイド付きエラー)
    res_missing_cat = verify_func(
        method_name="C5",
        metric_name="ndcg_at_10",
        claimed_value=0.793,
    )
    assert res_missing_cat["verified"] is False
    assert "category_id" in res_missing_cat["error"]

    # 5. 異常系: NULL 値の指標 (Cat1 の ppc_at_10 は NULL)
    res_null = verify_func(
        method_name="C5",
        metric_name="ppc_at_10",
        claimed_value=0.5,
        category_id="Cat1",
    )
    assert res_null["verified"] is False
    assert "NULL" in res_null["error"]

    # 6. 異常系: レガシー指標名 (avg_latency_sec) の指定を遮断
    res_legacy_metric = verify_func(
        method_name="C5",
        metric_name="avg_latency_sec",
        claimed_value=5.4,
    )
    assert res_legacy_metric["verified"] is False
    assert "LEGACY_DATA_BLOCKED" in res_legacy_metric["error"]


def test_fail_fast_on_missing_config_or_db_or_tables(tmp_path: Path, repo_root: Path):
    """設定ファイル・キー・DB・正規テーブル欠損時にフォールバックせず期待パスを明示して Fail-Fast すること"""
    # 1. config/target_conf.yaml 不在時
    ws_no_cfg = tmp_path / "ws_no_cfg"
    ws_no_cfg.mkdir()
    res_no_cfg = _get_tools(MetricsTool(workspace_root=ws_no_cfg))["metrics_get_experiment_summary"]()
    assert res_no_cfg["found"] is False
    assert "config/target_conf.yaml" in res_no_cfg["error"]

    # 2. evaluation.active_experiment_id 欠落時 (実DBがあってもフォールバックしない)
    ws_no_key = tmp_path / "ws_no_key"
    (ws_no_key / "config").mkdir(parents=True)
    (ws_no_key / "data").mkdir(parents=True)
    shutil.copy(repo_root / "projects" / "sample-project" / "shared" / "experiments.db", ws_no_key / "data" / "experiments.db")
    (ws_no_key / "config" / "target_conf.yaml").write_text("target:\n  society: IPSJ\n", encoding="utf-8")
    res_no_key = _get_tools(MetricsTool(workspace_root=ws_no_key))["metrics_get_experiment_summary"]()
    assert res_no_key["found"] is False
    assert "evaluation" in res_no_key["error"]

    # 3. data/experiments.db 不在時
    ws_no_db = tmp_path / "ws_no_db"
    (ws_no_db / "config").mkdir(parents=True)
    (ws_no_db / "config" / "target_conf.yaml").write_text(
        "evaluation:\n  active_experiment_id: exp_phase2_db_eval\n  experiments_db: data/experiments.db\n",
        encoding="utf-8",
    )
    res_no_db = _get_tools(MetricsTool(workspace_root=ws_no_db))["metrics_get_experiment_summary"]()
    assert res_no_db["found"] is False
    assert "data/experiments.db" in res_no_db["error"]

    # 4. phase2 テーブル欠損 (benchmark_results のみのレガシー DB へフォールバックしない)
    ws_legacy_only = tmp_path / "ws_legacy_only"
    (ws_legacy_only / "config").mkdir(parents=True)
    (ws_legacy_only / "data").mkdir(parents=True)
    (ws_legacy_only / "config" / "target_conf.yaml").write_text(
        "evaluation:\n  active_experiment_id: exp_phase2_db_eval\n  experiments_db: data/experiments.db\n",
        encoding="utf-8",
    )
    conn = sqlite3.connect(ws_legacy_only / "data" / "experiments.db")
    conn.execute("CREATE TABLE experiments (id TEXT PRIMARY KEY, name TEXT, target_dataset TEXT, description TEXT, created_at TEXT);")
    conn.execute("INSERT INTO experiments VALUES ('exp_phase2_db_eval', 'test', 'ds', 'desc', '2026-11-11');")
    conn.execute("CREATE TABLE benchmark_results (id INTEGER PRIMARY KEY, experiment_id TEXT, method_name TEXT);")
    conn.commit()
    conn.close()

    res_missing_tbl = _get_tools(MetricsTool(workspace_root=ws_legacy_only))["metrics_get_experiment_summary"]()
    assert res_missing_tbl["found"] is False
    assert "phase2_pareto_results" in res_missing_tbl["error"]
    assert "phase2_category_results" in res_missing_tbl["error"]
