#!/usr/bin/env python3
"""scripts/init_experiments_db.py - 実験データベース初期化・シードスクリプト

仕様準拠:
  - ADR-0008: 実験数値捏造防止 (Zero-Hallucination) と「妥当性への脅威」必須配置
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

    # 1. テーブル定義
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

    # 2. 初期シードデータの投入 (sample_src/05_evaluation.md Table 2 準拠)
    exp_id = "exp_course_navi_01"
    cur.execute(
        """
        INSERT OR REPLACE INTO experiments (id, name, target_dataset, description, created_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            exp_id,
            "学術コースナビゲーション協調探索ベンチマーク評価",
            "情報学系大学シラバスデータ（全320科目，関連エッジ数 1,240）",
            "単一LLMプロンプト直接生成、貪欲探索法（Greedy）、および提案手法（MAS協調探索）の客観的比較評価",
            datetime.now(timezone.utc).isoformat(),
        ),
    )

    # 既存の測定値レコードをクリア
    cur.execute("DELETE FROM benchmark_results WHERE experiment_id = ?;", (exp_id,))

    records = [
        (exp_id, "単一LLMプロンプト", 14.2, 2.1, 65.4, 3.2, 0.4, 1.0),
        (exp_id, "貪欲探索法（Greedy）", 1.8, 0.3, 88.0, 2.9, 0.6, 0.0),
        (exp_id, "提案手法（MAS協調探索）", 5.4, 0.8, 98.2, 4.7, 0.3, 4.2),
    ]

    cur.executemany(
        """
        INSERT INTO benchmark_results (
            experiment_id, method_name, avg_latency_sec, latency_std,
            feasibility_rate, relevance_score, relevance_std, api_calls
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        records,
    )

    conn.commit()
    conn.close()

    print(f"[SUCCESS] 実験データベースを初期化しました: {db_path} (シードレコード: {len(records)} 件)")
    return db_path


if __name__ == "__main__":
    init_experiments_db()
