#!/usr/bin/env python3
"""scripts/init_experiments_db.py - 実験データベース初期化・シードスクリプト

仕様準拠:
  - ADR-0008: 実験数値捏造防止 (Zero-Hallucination) と「妥当性への脅威」必須配置
  - Phase 2: 関西大学シラバス知識グラフ Database 比較実験（PostgreSQL vs Neo4j vs Hybrid GraphRAG）実測データ登録
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def init_experiments_db(db_path: Path | None = None) -> Path:
    repo_root = Path(__file__).resolve().parent.parent
    if db_path is None:
        db_path = repo_root / "data" / "experiments.db"

    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 1. 基本テーブル定義
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            target_dataset TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS benchmark_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id TEXT NOT NULL,
            method_name TEXT NOT NULL,
            avg_latency_sec REAL NOT NULL,
            latency_std REAL NOT NULL,
            feasibility_rate REAL NOT NULL,
            relevance_score REAL NOT NULL,
            relevance_std REAL NOT NULL,
            api_calls REAL NOT NULL,
            FOREIGN KEY (experiment_id) REFERENCES experiments (id)
        );
        """
    )

    # 2. Phase 2 専用テーブル定義 (直交要因実験・カテゴリ別詳細メトリクス)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS phase2_category_results (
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
            n_query REAL NOT NULL,
            FOREIGN KEY (experiment_id) REFERENCES experiments (id)
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS phase2_pareto_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id TEXT NOT NULL,
            condition_id TEXT NOT NULL,
            method_name TEXT NOT NULL,
            prereq_satisfaction_rate REAL NOT NULL,
            semantic_relevance_ndcg10 REAL NOT NULL,
            latency_med_ms REAL NOT NULL,
            role_description TEXT NOT NULL,
            FOREIGN KEY (experiment_id) REFERENCES experiments (id)
        );
        """
    )

    # 3. 初期シードデータ (exp_course_navi_01: 後方互換性用)
    exp_id_01 = "exp_course_navi_01"
    cur.execute(
        """
        INSERT OR REPLACE INTO experiments (id, name, target_dataset, description, created_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            exp_id_01,
            "学術コースナビゲーション協調探索ベンチマーク評価",
            "情報学系大学シラバスデータ（全320科目，関連エッジ数 1,240）",
            "単一LLMプロンプト直接生成、貪欲探索法（Greedy）、および提案手法（MAS協調探索）の客観的比較評価",
            "2026-10-25T09:53:38.067766+00:00",
        ),
    )

    cur.execute("DELETE FROM benchmark_results WHERE experiment_id = ?;", (exp_id_01,))
    records_01 = [
        (exp_id_01, "単一LLMプロンプト", 14.2, 2.1, 65.4, 3.2, 0.4, 1.0),
        (exp_id_01, "貪欲探索法（Greedy）", 1.8, 0.3, 88.0, 2.9, 0.6, 0.0),
        (exp_id_01, "提案手法（MAS協調探索）", 5.4, 0.8, 98.2, 4.7, 0.3, 4.2),
    ]
    cur.executemany(
        """
        INSERT INTO benchmark_results (
            experiment_id, method_name, avg_latency_sec, latency_std,
            feasibility_rate, relevance_score, relevance_std, api_calls
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        records_01,
    )

    # 4. Phase 2 実測データ投入 (exp_phase2_db_eval)
    exp_id_p2 = "exp_phase2_db_eval"
    cur.execute(
        """
        INSERT OR REPLACE INTO experiments (id, name, target_dataset, description, created_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            exp_id_p2,
            "関西大学シラバス知識グラフ Database 比較実験 (Phase 2)",
            "関西大学 環境都市工学部（2026年度開講 1,029科目・卒業要件 136件・科目群系統DAG 22本・SIMILAR_TO 5,145本）",
            "PostgreSQL (pgvector HNSW) と Neo4j 5.x における 5 手法（C1〜C5）の直交要因比較（全24問×5回反復測定）",
            datetime.now(timezone.utc).isoformat(),
        ),
    )

    # benchmark_results にも互換データ（秒単位レイテンシ、前提充足度、NDCG）を投入
    cur.execute("DELETE FROM benchmark_results WHERE experiment_id = ?;", (exp_id_p2,))
    records_p2_benchmark = [
        (exp_id_p2, "C1: pg_pure_vector", 0.00189, 0.0001, 64.2, 5.48, 0.55, 1.0),
        (exp_id_p2, "C2: pg_vector_metadata", 0.00197, 0.0001, 66.3, 6.33, 0.92, 1.0),
        (exp_id_p2, "C3: neo4j_pure_graph", 0.00392, 0.0005, 87.9, 5.94, 0.92, 1.0),
        (exp_id_p2, "C4: neo4j_vector_only (校正群)", 0.00649, 0.0003, 64.6, 5.54, 0.58, 1.0),
        (exp_id_p2, "C5: neo4j_hybrid_graphrag (提案)", 0.00654, 0.0012, 77.1, 6.89, 0.79, 1.0),
    ]
    cur.executemany(
        """
        INSERT INTO benchmark_results (
            experiment_id, method_name, avg_latency_sec, latency_std,
            feasibility_rate, relevance_score, relevance_std, api_calls
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        records_p2_benchmark,
    )

    # phase2_category_results 投入
    cur.execute("DELETE FROM phase2_category_results WHERE experiment_id = ?;", (exp_id_p2,))
    cat_records = [
        # Cat 1: 意味・抽象テーマ探索 (Q01〜Q06)
        (exp_id_p2, "Cat1", "意味・抽象テーマ探索", "C1_pg_pure_vector", "C1: pg_pure_vector", 0.556, 0.505, 0.667, 0.552, 0.750, None, None, 0, 2.04, 1.0),
        (exp_id_p2, "Cat1", "意味・抽象テーマ探索", "C2_pg_vector_metadata", "C2: pg_vector_metadata", 0.556, 0.505, 0.667, 0.552, 0.750, None, None, 0, 1.99, 1.0),
        (exp_id_p2, "Cat1", "意味・抽象テーマ探索", "C3_neo4j_pure_graph", "C3: neo4j_pure_graph", 0.444, 0.402, 0.500, 0.429, 0.433, None, None, 0, 3.93, 1.0),
        (exp_id_p2, "Cat1", "意味・抽象テーマ探索", "C4_neo4j_vector_only", "C4: neo4j_vector_only", 0.556, 0.510, 0.667, 0.557, 0.750, None, None, 0, 6.37, 1.0),
        (exp_id_p2, "Cat1", "意味・抽象テーマ探索", "C5_neo4j_hybrid_graphrag", "C5: neo4j_hybrid_graphrag", 0.278, 0.279, 0.611, 0.429, 0.767, None, None, 0, 64.96, 1.0),

        # Cat 2: 属性制約付き探索 (Q07〜Q12)
        (exp_id_p2, "Cat2", "属性制約付き探索", "C1_pg_pure_vector", "C1: pg_pure_vector", 0.611, 0.534, 0.708, 0.585, 0.150, None, 0.250, 12, 1.91, 1.0),
        (exp_id_p2, "Cat2", "属性制約付き探索", "C2_pg_vector_metadata", "C2: pg_vector_metadata", 0.875, 0.868, 1.000, 0.924, 0.067, None, 0.950, 0, 1.89, 1.0),
        (exp_id_p2, "Cat2", "属性制約付き探索", "C3_neo4j_pure_graph", "C3: neo4j_pure_graph", 0.944, 0.896, 1.000, 0.922, 0.033, None, 0.600, 0, 2.81, 1.0),
        (exp_id_p2, "Cat2", "属性制約付き探索", "C4_neo4j_vector_only", "C4: neo4j_vector_only", 0.611, 0.534, 0.708, 0.583, 0.150, None, 0.250, 12, 6.81, 1.0),
        (exp_id_p2, "Cat2", "属性制約付き探索", "C5_neo4j_hybrid_graphrag", "C5: neo4j_hybrid_graphrag", 0.875, 0.868, 1.000, 0.924, 0.067, None, 0.950, 0, 3.95, 1.0),

        # Cat 3: 前提条件・履修シーケンス探索 (Q13〜Q18)
        (exp_id_p2, "Cat3", "前提条件・履修シーケンス探索", "C1_pg_pure_vector", "C1: pg_pure_vector", 0.542, 0.546, 0.583, 0.565, 0.367, 0.583, None, 2, 1.89, 1.0),
        (exp_id_p2, "Cat3", "前提条件・履修シーケンス探索", "C2_pg_vector_metadata", "C2: pg_vector_metadata", 0.542, 0.546, 0.583, 0.565, 0.367, 0.583, None, 2, 2.01, 1.0),
        (exp_id_p2, "Cat3", "前提条件・履修シーケンス探索", "C3_neo4j_pure_graph", "C3: neo4j_pure_graph", 0.264, 0.233, 0.597, 0.382, 0.017, 0.597, None, 0, 3.40, 1.0),
        (exp_id_p2, "Cat3", "前提条件・履修シーケンス探索", "C4_neo4j_vector_only", "C4: neo4j_vector_only", 0.542, 0.556, 0.583, 0.576, 0.350, 0.583, None, 2, 6.86, 1.0),
        (exp_id_p2, "Cat3", "前提条件・履修シーケンス探索", "C5_neo4j_hybrid_graphrag", "C5: neo4j_hybrid_graphrag", 0.694, 0.704, 0.861, 0.793, 0.017, 0.861, None, 0, 4.19, 1.0),

        # Cat 4: カリキュラム補完・代替探索 (Q19〜Q24)
        (exp_id_p2, "Cat4", "カリキュラム補完・代替探索", "C1_pg_pure_vector", "C1: pg_pure_vector", 0.556, 0.413, 0.722, 0.490, 0.167, None, None, 0, 1.82, 1.0),
        (exp_id_p2, "Cat4", "カリキュラム補完・代替探索", "C2_pg_vector_metadata", "C2: pg_vector_metadata", 0.556, 0.413, 0.722, 0.490, 0.167, None, None, 0, 1.86, 1.0),
        (exp_id_p2, "Cat4", "カリキュラム補完・代替探索", "C3_neo4j_pure_graph", "C3: neo4j_pure_graph", 0.639, 0.555, 0.833, 0.643, 0.000, None, None, 0, 5.81, 1.0),
        (exp_id_p2, "Cat4", "カリキュラム補完・代替探索", "C4_neo4j_vector_only", "C4: neo4j_vector_only", 0.556, 0.421, 0.722, 0.498, 0.167, None, None, 0, 6.38, 1.0),
        (exp_id_p2, "Cat4", "カリキュラム補完・代替探索", "C5_neo4j_hybrid_graphrag", "C5: neo4j_hybrid_graphrag", 0.528, 0.460, 0.889, 0.609, 0.067, None, None, 0, 6.83, 1.0),
    ]

    cur.executemany(
        """
        INSERT INTO phase2_category_results (
            experiment_id, category_id, category_name, condition_id, method_name,
            recall_at_5, ndcg_at_5, recall_at_10, ndcg_at_10, pvr_at_10, ppc_at_10, csr_at_10,
            forbidden_at_10, latency_med_ms, n_query
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        cat_records,
    )

    # phase2_pareto_results 投入
    cur.execute("DELETE FROM phase2_pareto_results WHERE experiment_id = ?;", (exp_id_p2,))
    pareto_records = [
        (exp_id_p2, "C1_pg_pure_vector", "C1: pg_pure_vector", 0.642, 0.548, 1.89, "超低遅延だがトポロジー違反最多 (Vectorベースライン)"),
        (exp_id_p2, "C2_pg_vector_metadata", "C2: pg_vector_metadata", 0.663, 0.633, 1.97, "Cat 2 特化・低遅延領域のフロンティア (RDB対照群)"),
        (exp_id_p2, "C3_neo4j_pure_graph", "C3: neo4j_pure_graph", 0.879, 0.594, 3.92, "論理整合性上限・全体PVR最低 (Pure Graphベースライン)"),
        (exp_id_p2, "C4_neo4j_vector_only", "C4: neo4j_vector_only", 0.646, 0.554, 6.49, "校正対照群 (C1と精度ほぼ同一、DBエンジン差 ≈ 4.6ms)"),
        (exp_id_p2, "C5_neo4j_hybrid_graphrag", "C5: neo4j_hybrid_graphrag", 0.771, 0.689, 6.54, "意味適合度上限・高整合のパレートフロンティア (提案手法)"),
    ]

    cur.executemany(
        """
        INSERT INTO phase2_pareto_results (
            experiment_id, condition_id, method_name,
            prereq_satisfaction_rate, semantic_relevance_ndcg10,
            latency_med_ms, role_description
        ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        pareto_records,
    )

    conn.commit()
    conn.close()

    print(f"[SUCCESS] 実験データベースを初期化・拡張しました: {db_path}")
    print(f"  - exp_course_navi_01: {len(records_01)} 件")
    print(f"  - exp_phase2_db_eval (benchmark_results): {len(records_p2_benchmark)} 件")
    print(f"  - exp_phase2_db_eval (category_results): {len(cat_records)} 件")
    print(f"  - exp_phase2_db_eval (pareto_results): {len(pareto_records)} 件")
    return db_path


if __name__ == "__main__":
    init_experiments_db()
