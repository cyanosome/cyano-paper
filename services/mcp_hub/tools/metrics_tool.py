"""services.mcp_hub.tools.metrics_tool - Metrics MCP 実測値クエリ・数値突合ツール

仕様準拠:
  - ADR-0008: 実験数値捏造防止 (Zero-Hallucination) と「妥当性への脅威」必須配置
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.base import BaseTool

# 破壊的・変更系SQLキーワードを拒絶する正規表現
DISALLOWED_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|REPLACE|PRAGMA|VACUUM|TRUNCATE)\b",
    re.IGNORECASE,
)


class MetricsTool(BaseTool):
    """実験データベースに対する安全な読取専用アクセスおよび数値裏付け突合ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.db_path = self.workspace_root / "data" / "experiments.db"

    @property
    def name(self) -> str:
        return "metrics_tool"

    @property
    def description(self) -> str:
        return (
            "data/experiments.db に対する安全な読取専用クエリ実行 (SELECT のみ許可) "
            "および論文本文で主張された実験値 (レイテンシ、制約充足率等) の実測値突合を行う。"
        )

    def _get_connection(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(f"実験データベースが見つかりません: {self.db_path}")

        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        return conn

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="metrics_query_readonly",
            description=(
                "実験データベースに対して安全な SELECT クエリを実行する。"
                "書き込み・スキーマ変更・破壊的構文は物理的に遮断される。"
            ),
        )
        def query_metrics(sql: str) -> Dict[str, Any]:
            cleaned_sql = sql.strip()
            if not cleaned_sql.upper().startswith("SELECT"):
                return {
                    "success": False,
                    "error": "許可されていないクエリです。SELECT 文のみ実行可能です。",
                    "rows": [],
                }

            if DISALLOWED_SQL_PATTERN.search(cleaned_sql):
                return {
                    "success": False,
                    "error": "危険なキーワードが検出されたためクエリ実行を拒絶しました。",
                    "rows": [],
                }

            try:
                conn = self._get_connection()
                cur = conn.cursor()
                cur.execute(cleaned_sql)
                rows = [dict(row) for row in cur.fetchall()]
                conn.close()
                return {
                    "success": True,
                    "row_count": len(rows),
                    "rows": rows,
                }
            except Exception as e:
                return {
                    "success": False,
                    "error": f"SQL実行エラー: {e}",
                    "rows": [],
                }

        @server.tool(
            name="metrics_get_experiment_summary",
            description="指定された実験ID (未指定時は 'exp_course_navi_01') の全評価結果比較サマリを取得する。",
        )
        def get_experiment_summary(experiment_id: str = "exp_course_navi_01") -> Dict[str, Any]:
            try:
                conn = self._get_connection()
                cur = conn.cursor()

                cur.execute("SELECT * FROM experiments WHERE id = ?;", (experiment_id,))
                exp_row = cur.fetchone()
                if not exp_row:
                    conn.close()
                    return {"found": False, "error": f"実験ID '{experiment_id}' が存在しません。"}

                cur.execute(
                    """
                    SELECT method_name, avg_latency_sec, latency_std,
                           feasibility_rate, relevance_score, relevance_std, api_calls
                    FROM benchmark_results
                    WHERE experiment_id = ?
                    ORDER BY id ASC;
                    """,
                    (experiment_id,),
                )
                results = [dict(row) for row in cur.fetchall()]
                conn.close()

                return {
                    "found": True,
                    "experiment": dict(exp_row),
                    "benchmark_results": results,
                }
            except Exception as e:
                return {"found": False, "error": f"データ取得エラー: {e}"}

        @server.tool(
            name="metrics_verify_claim_value",
            description=(
                "論文本文で主張された数値 (例: 提案手法の処理時間 5.4秒, 制約充足率 98.2%) が "
                "実測データベースの値と許容誤差内で合致しているかを客観検証する。"
            ),
        )
        def verify_claim_value(
            method_name: str,
            metric_name: str,
            claimed_value: float,
            tolerance: float = 0.05,
            experiment_id: str = "exp_course_navi_01",
        ) -> Dict[str, Any]:
            allowed_metrics = {
                "avg_latency_sec",
                "feasibility_rate",
                "relevance_score",
                "api_calls",
            }
            if metric_name not in allowed_metrics:
                return {
                    "verified": False,
                    "error": f"無効な指標名です。利用可能: {list(allowed_metrics)}",
                }

            try:
                conn = self._get_connection()
                cur = conn.cursor()
                cur.execute(
                    f"SELECT {metric_name} FROM benchmark_results WHERE experiment_id = ? AND method_name = ?;",
                    (experiment_id, method_name),
                )
                row = cur.fetchone()
                conn.close()

                if not row:
                    return {
                        "verified": False,
                        "error": f"手法 '{method_name}' の実験結果が見つかりません。",
                    }

                actual_val = float(row[0])
                diff = abs(actual_val - claimed_value)
                max_diff = actual_val * tolerance if actual_val != 0 else tolerance
                is_within_tolerance = diff <= max_diff

                return {
                    "verified": is_within_tolerance,
                    "method_name": method_name,
                    "metric_name": metric_name,
                    "claimed_value": claimed_value,
                    "actual_value": actual_val,
                    "diff": diff,
                    "tolerance": tolerance,
                    "message": (
                        f"実測値一致: 主張値 {claimed_value} は実測値 {actual_val} と整合しています。"
                        if is_within_tolerance
                        else f"数値乖離検知: 主張値 {claimed_value} は実測値 {actual_val} と乖離しています (許容誤差 {tolerance*100}%)。"
                    ),
                }
            except Exception as e:
                return {"verified": False, "error": f"突合エラー: {e}"}
