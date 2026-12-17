"""backend.mcp_hub.tools.metrics_tool - Metrics MCP 実測値クエリ・数値突合ツール

仕様準拠:
  - ADR-0008: 実験数値捏造防止 (Zero-Hallucination) と「妥当性への脅威」必須配置
  - Strict Fail-Fast & Zero-Dummy Policy:
    config/target_conf.yaml (evaluation.active_experiment_id) と data/experiments.db の
    Phase 2 正規テーブル (phase2_pareto_results, phase2_category_results) のみを参照し、
    開発期ダミーデータ (exp_course_navi_01 / benchmark_results) や暗黙フォールバックを一切遮断する。
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from mcp.server.mcpserver import MCPServer
from backend.mcp_hub.tools.base import BaseTool
from backend.engine.context.evaluation_schema import EvaluationSchema, load_evaluation_schema

# 破壊的・変更系SQLキーワードを拒絶する正規表現
DISALLOWED_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|REPLACE|PRAGMA|VACUUM|TRUNCATE)\b",
    re.IGNORECASE,
)

# 執筆フェーズにおいて誤混入を防ぐため遮断するレガシーダミーデータ
BLOCKED_LEGACY_EXPERIMENT_IDS = {"exp_course_navi_01"}
BLOCKED_LEGACY_TABLES = {"benchmark_results"}
LEGACY_SQL_PATTERN = re.compile(r"\b(benchmark_results|exp_course_navi_01)\b", re.IGNORECASE)
LEGACY_METRIC_NAMES = {"avg_latency_sec", "feasibility_rate", "relevance_score", "api_calls"}

PARETO_ALLOWED_METRICS = {
    "prereq_satisfaction_rate",
    "semantic_relevance_ndcg10",
    "latency_med_ms",
}

CATEGORY_ALLOWED_METRICS = {
    "recall_at_5",
    "ndcg_at_5",
    "recall_at_10",
    "ndcg_at_10",
    "pvr_at_10",
    "ppc_at_10",
    "csr_at_10",
    "forbidden_at_10",
    "latency_med_ms",
}

REQUIRED_PHASE2_TABLES = ("phase2_pareto_results", "phase2_category_results")


class MetricsTool(BaseTool):
    """実験データベースに対する安全な読取専用アクセスおよびスキーマ駆動数値裏付け突合ツール"""

    def __init__(
        self,
        workspace_root: Path | None = None,
        project_id: Optional[str] = None,
        paper_id: Optional[str] = None,
    ) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.project_id = project_id
        self.paper_id = paper_id
        if project_id and paper_id:
            p_cfg = self.workspace_root / "projects" / project_id / "papers" / paper_id / "paper.yaml"
            self.config_path = p_cfg if p_cfg.exists() else (self.workspace_root / "config" / "target_conf.yaml")
        elif (self.workspace_root / "config" / "target_conf.yaml").exists():
            self.config_path = self.workspace_root / "config" / "target_conf.yaml"
        else:
            from backend.engine.context.project_context import get_default_paper_ids

            def_proj, def_pap = get_default_paper_ids(self.workspace_root)
            if def_proj and def_pap:
                default_cfg = self.workspace_root / "projects" / def_proj / "papers" / def_pap / "paper.yaml"
                self.config_path = default_cfg if default_cfg.exists() else (self.workspace_root / "config" / "target_conf.yaml")
            else:
                self.config_path = self.workspace_root / "config" / "target_conf.yaml"

        if (self.workspace_root / "data" / "experiments.db").exists():
            self.db_path = self.workspace_root / "data" / "experiments.db"
        else:
            from backend.engine.context.project_context import get_default_paper_ids

            def_proj, _ = get_default_paper_ids(self.workspace_root)
            if def_proj:
                default_db = self.workspace_root / "projects" / def_proj / "shared" / "experiments.db"
                self.db_path = default_db if default_db.exists() else (self.workspace_root / "data" / "experiments.db")
            else:
                self.db_path = self.workspace_root / "data" / "experiments.db"
        self.schema: EvaluationSchema = load_evaluation_schema(
            self.workspace_root, project_id=project_id, paper_id=paper_id
        )

    @property
    def name(self) -> str:
        return "metrics_tool"

    @property
    def description(self) -> str:
        return (
            "config/target_conf.yaml に指定されたアクティブ実験について、data/experiments.db の "
            "Phase 2 正規テーブル (phase2_pareto_results, phase2_category_results) に対する読取専用クエリ実行 "
            "および実測値突合を行う（レガシーダミーデータ参照および暗黙フォールバックは厳格に遮断）。"
        )

    def _load_evaluation_config(self) -> Tuple[str, Path, str]:
        """config/target_conf.yaml からアクティブ実験 ID と DB パスを Fail-Fast で読み込む。"""
        if not self.config_path.exists():
            raise FileNotFoundError(
                "必須の設定ファイルが見つかりません。期待ファイル: config/target_conf.yaml"
            )

        try:
            cfg = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        except Exception as e:
            raise ValueError(
                f"設定ファイル config/target_conf.yaml の YAML 解析に失敗しました: {e}"
            ) from e

        eval_cfg = cfg.get("evaluation")
        if not isinstance(eval_cfg, dict):
            raise ValueError(
                "config/target_conf.yaml に必須セクション 'evaluation'（active_experiment_id）が設定されていません。"
            )

        active_id = str(eval_cfg.get("active_experiment_id") or "").strip()
        if not active_id:
            raise ValueError(
                "config/target_conf.yaml に必須キー 'evaluation.active_experiment_id' が設定されていません。"
            )

        db_rel = str(eval_cfg.get("experiments_db") or "data/experiments.db").strip()
        resolved_db = (self.workspace_root / db_rel).resolve()
        return active_id, resolved_db, db_rel

    def _resolve_db_path(self) -> Tuple[Path, str]:
        """設定ファイル（または明示コンストラクタ上書き時）に基づき DB パスを検証する。"""
        _, cfg_db_path, db_rel = self._load_evaluation_config()
        if not cfg_db_path.exists():
            raise FileNotFoundError(
                f"実験データベースが見つかりません。期待ファイル: {db_rel}"
                "（scripts/init_experiments_db.py を実行して DB を初期化してください）"
            )
        return cfg_db_path, db_rel

    def _get_connection(self) -> Tuple[sqlite3.Connection, str]:
        db_path, db_rel = self._resolve_db_path()
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        return conn, db_rel

    def _resolve_experiment_id(self, requested_id: Optional[str]) -> str:
        """明示指定があればそれを検証し、未指定なら config/target_conf.yaml から厳格取得する。"""
        active_id, _, _ = self._load_evaluation_config()
        target_id = requested_id.strip() if isinstance(requested_id, str) and requested_id.strip() else active_id
        if target_id in self.schema.blocked_legacy_experiment_ids:
            raise ValueError(
                f"[LEGACY_DATA_BLOCKED] '{target_id}' は開発初期のダミーデータであるため、執筆フェーズでは参照禁止です。"
                f"evaluation.active_experiment_id（例: '{active_id}'）を使用してください。"
            )
        return target_id

    def _assert_phase2_tables_ready(self, cur: sqlite3.Cursor, exp_id: str, db_rel: str) -> None:
        """evaluation_schema.yaml の必須テーブルの存在を Fail-Fast で検証する。"""
        cur.execute("SELECT name FROM sqlite_master WHERE type = 'table';")
        existing_tables = {row["name"] for row in cur.fetchall()}
        missing_tables = [tbl for tbl in self.schema.required_tables if tbl not in existing_tables]
        if missing_tables:
            raise RuntimeError(
                f"{db_rel} に必須の実験テーブルが見つかりません: {', '.join(missing_tables)} "
                "（scripts/init_experiments_db.py 等で DB を初期化してください）"
            )

    def _lookup_method_row(
        self,
        cur: sqlite3.Cursor,
        table: str,
        metric_name: str,
        exp_id: str,
        method_name: str,
        category_id: Optional[str] = None,
    ) -> Tuple[Optional[sqlite3.Row], Optional[str]]:
        """method_name / condition_id / C1〜C5 短縮指定で対象行を一意特定する。"""
        where_extra = " AND LOWER(category_id) = LOWER(?)" if category_id is not None else ""
        base_params: List[Any] = [exp_id] + ([category_id] if category_id is not None else [])

        cur.execute(
            f"SELECT condition_id, method_name, {metric_name} FROM {table} "
            f"WHERE experiment_id = ?{where_extra};",
            tuple(base_params),
        )
        rows = cur.fetchall()
        if not rows:
            scope = f"実験ID '{exp_id}'" + (f"・カテゴリ '{category_id}'" if category_id else "")
            return None, f"{table} に {scope} のレコードが存在しません。"

        q = method_name.strip()
        q_lower = q.lower()

        exact = [
            r for r in rows
            if str(r["method_name"]).lower() == q_lower or str(r["condition_id"]).lower() == q_lower
        ]
        if len(exact) == 1:
            return exact[0], None

        prefix = [
            r for r in rows
            if str(r["condition_id"]).lower().startswith(f"{q_lower}_")
            or str(r["method_name"]).lower().startswith(f"{q_lower}:")
            or q_lower in str(r["method_name"]).lower()
        ]
        if len(prefix) == 1:
            return prefix[0], None
        if len(prefix) > 1:
            matched_names = [str(r["method_name"]) for r in prefix]
            return None, f"手法指定 '{method_name}' が曖昧です（複数一致: {matched_names}）。完全名を指定してください。"

        available = [f"{r['condition_id']} ({r['method_name']})" for r in rows]
        return None, f"{table} に手法 '{method_name}' が見つかりません。利用可能: {available}"

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="metrics_query_readonly",
            description=(
                "data/experiments.db の Phase 2 正規テーブルに対して安全な SELECT クエリを実行する。"
                "書き込み・破壊的構文、およびレガシーダミーテーブル (benchmark_results / exp_course_navi_01) の参照は遮断される。"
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

            blocked_tokens = sorted(self.schema.blocked_legacy_tables | self.schema.blocked_legacy_experiment_ids)
            if blocked_tokens and re.search(
                r"\b(" + "|".join(re.escape(t) for t in blocked_tokens) + r")\b",
                cleaned_sql,
                re.IGNORECASE,
            ):
                return {
                    "success": False,
                    "error": (
                        f"[LEGACY_DATA_BLOCKED] ブロック対象 ({', '.join(blocked_tokens)}) へのクエリは禁止されています。"
                        f"許可テーブル ({', '.join(self.schema.allowed_tables)}) を参照してください。"
                    ),
                    "rows": [],
                }

            try:
                conn, _ = self._get_connection()
                try:
                    cur = conn.cursor()
                    cur.execute(cleaned_sql)
                    rows = [dict(row) for row in cur.fetchall()]
                finally:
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
            description=(
                "config/target_conf.yaml の evaluation.active_experiment_id（または明示指定された実験ID）の "
                "Phase 2 評価結果（phase2_pareto_results, phase2_category_results）を取得する。"
            ),
        )
        def get_experiment_summary(experiment_id: Optional[str] = None) -> Dict[str, Any]:
            try:
                target_id = self._resolve_experiment_id(experiment_id)
                conn, db_rel = self._get_connection()
                try:
                    cur = conn.cursor()
                    cur.execute("SELECT * FROM experiments WHERE id = ?;", (target_id,))
                    exp_row = cur.fetchone()
                    if not exp_row:
                        return {
                            "found": False,
                            "error": f"実験ID '{target_id}' が {db_rel} の experiments テーブルに存在しません。",
                        }

                    self._assert_phase2_tables_ready(cur, target_id, db_rel)

                    results_by_table: Dict[str, List[Dict[str, Any]]] = {}
                    for tbl in self.schema.allowed_tables:
                        cur.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?;",
                            (tbl,),
                        )
                        if not cur.fetchone():
                            continue
                        cur.execute(f"SELECT * FROM {tbl} WHERE experiment_id = ?;", (target_id,))
                        results_by_table[tbl] = [dict(row) for row in cur.fetchall()]
                finally:
                    conn.close()

                missing_parts = [tbl for tbl in self.schema.required_tables if not results_by_table.get(tbl)]
                if missing_parts:
                    return {
                        "found": False,
                        "error": (
                            f"{db_rel} 内に実験ID '{target_id}' の実測データが存在しません "
                            f"(空テーブル: {', '.join(missing_parts)})。フォールバックは禁止されています。"
                        ),
                    }

                resp: Dict[str, Any] = {
                    "found": True,
                    "active_experiment_id": target_id,
                    "config_source": str(self.config_path.name),
                    "db_path": db_rel,
                    "experiment": dict(exp_row),
                    "results_by_table": results_by_table,
                }
                for tbl, rows in results_by_table.items():
                    resp[tbl] = rows
                return resp
            except Exception as e:
                return {"found": False, "error": f"データ取得エラー: {e}"}

        @server.tool(
            name="metrics_verify_claim_value",
            description=(
                "論文本文で主張された Phase 2 数値 (例: C5 Cat3 の ndcg_at_10=0.793, 全体 latency_med_ms=6.54) が "
                "data/experiments.db の正規テーブル値と許容誤差内で合致しているかを検証する。"
                "カテゴリ別指標 (ndcg_at_10 等) の検証時は category_id ('Cat1'〜'Cat4') を必ず指定すること。"
            ),
        )
        def verify_claim_value(
            method_name: str,
            metric_name: str,
            claimed_value: float,
            tolerance: float = 0.05,
            experiment_id: Optional[str] = None,
            category_id: Optional[str] = None,
            table: Optional[str] = None,
        ) -> Dict[str, Any]:
            metric_key = metric_name.strip()
            if metric_key in self.schema.blocked_legacy_metrics:
                return {
                    "verified": False,
                    "error": (
                        f"[LEGACY_DATA_BLOCKED] '{metric_key}' はブロック対象指標であるため検証禁止です。"
                        f"スキーマ許可指標（{ {k: sorted(v) for k, v in self.schema.allowed_metrics_by_table.items()} }）を指定してください。"
                    ),
                }

            cat_norm = category_id.strip() if isinstance(category_id, str) and category_id.strip() else None
            if table and table.strip():
                target_table = table.strip()
            elif cat_norm is not None and "phase2_category_results" in self.schema.allowed_metrics_by_table:
                target_table = "phase2_category_results"
            elif "phase2_pareto_results" in self.schema.allowed_metrics_by_table and cat_norm is None:
                target_table = "phase2_pareto_results"
            else:
                # 汎用スキーマ: metric_key を持つ許可テーブルを自動探索
                matched_tbl = next(
                    (t for t, cols in self.schema.allowed_metrics_by_table.items() if metric_key in cols),
                    None,
                )
                target_table = matched_tbl or (self.schema.allowed_tables[0] if self.schema.allowed_tables else "phase2_pareto_results")

            allowed_cols = self.schema.allowed_metrics_by_table.get(target_table, set())
            if allowed_cols and metric_key not in allowed_cols:
                hint = ""
                if target_table == "phase2_pareto_results" and metric_key in self.schema.allowed_metrics_by_table.get("phase2_category_results", set()):
                    hint = "なおこの指標はカテゴリ別指標のため category_id ('Cat1'〜'Cat4') の指定が必須です。"
                return {
                    "verified": False,
                    "error": (
                        f"検証 (table={target_table}) で無効な指標名 '{metric_key}' が指定されました。"
                        f"利用可能: {sorted(allowed_cols)}。{hint}"
                    ),
                }

            try:
                target_id = self._resolve_experiment_id(experiment_id)
                conn, db_rel = self._get_connection()
                try:
                    cur = conn.cursor()
                    self._assert_phase2_tables_ready(cur, target_id, db_rel)
                    row, err = self._lookup_method_row(
                        cur=cur,
                        table=target_table,
                        metric_name=metric_key,
                        exp_id=target_id,
                        method_name=method_name,
                        category_id=cat_norm,
                    )
                finally:
                    conn.close()

                if err or row is None:
                    return {"verified": False, "error": err or "対象レコードが見つかりません。"}

                raw_val = row[metric_key]
                if raw_val is None:
                    return {
                        "verified": False,
                        "error": (
                            f"{target_table} の '{row['method_name']}'"
                            f"{f' ({cat_norm})' if cat_norm else ''} において指標 '{metric_key}' は未定義 (NULL) です。"
                        ),
                    }

                actual_val = float(raw_val)
                diff = abs(actual_val - claimed_value)
                max_diff = abs(actual_val) * tolerance if actual_val != 0 else tolerance
                is_within_tolerance = diff <= max_diff

                return {
                    "verified": is_within_tolerance,
                    "experiment_id": target_id,
                    "table": target_table,
                    "category_id": cat_norm,
                    "condition_id": row["condition_id"],
                    "method_name": row["method_name"],
                    "metric_name": metric_key,
                    "claimed_value": claimed_value,
                    "actual_value": actual_val,
                    "diff": diff,
                    "tolerance": tolerance,
                    "message": (
                        f"実測値一致: 主張値 {claimed_value} は {target_table} の実測値 {actual_val} と整合しています。"
                        if is_within_tolerance
                        else f"数値乖離検知: 主張値 {claimed_value} は {target_table} の実測値 {actual_val} と乖離しています (許容誤差 {tolerance*100}%)。"
                    ),
                }
            except Exception as e:
                return {"verified": False, "error": f"突合エラー: {e}"}
