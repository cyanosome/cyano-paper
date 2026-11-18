#!/usr/bin/env python3
"""
scripts/evaluation_schema.py - 実験メトリクス・三角突合・図表生成の汎用スキーマローダ

役割:
  - evaluation_schema.yaml を読み込み、MetricsTool・TriangularAligner・generate_eval_figures.py へ
    プロジェクト固有のテーブル定義・許可指標・エイリアス・プロット定義を供給する。
  - evaluation_schema.yaml が存在しない場合も現行互換のデフォルトスキーマを返す。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

try:
    import yaml
except ImportError:
    yaml = None


DEFAULT_METRIC_ALIASES: Dict[str, List[str]] = {
    "latency_reduction_ratio": ["latency", "実行時間", "処理時間", "短縮", "削減", "レイテンシ"],
    "pruned_nodes_count": ["pruned", "枝刈り", "プルーニング", "早期枝刈り"],
    "constraint_satisfaction_rate": ["constraint", "制約充足率", "充足率", "feasibility"],
    "qualitative_interview_evaluation": ["interview", "インタビュー", "質的", "試用", "プロトタイプ", "アンケート"],
    "tradeoff_frontier (precision_vs_path_coverage, latency)": [
        "tradeoff", "トレードオフ", "precision", "適合率", "recall", "再現率",
        "path_coverage", "パス", "前提", "latency", "レイテンシ", "実行時間",
    ],
    "tradeoff_frontier": [
        "tradeoff", "トレードオフ", "precision", "適合率", "path_coverage", "latency", "レイテンシ",
    ],
}


DEFAULT_ALLOWED_METRICS_BY_TABLE: Dict[str, Set[str]] = {
    "phase2_pareto_results": {
        "prereq_satisfaction_rate",
        "semantic_relevance_ndcg10",
        "latency_med_ms",
    },
    "phase2_category_results": {
        "recall_at_5",
        "ndcg_at_5",
        "recall_at_10",
        "ndcg_at_10",
        "pvr_at_10",
        "ppc_at_10",
        "csr_at_10",
        "forbidden_at_10",
        "latency_med_ms",
    },
}


@dataclass
class EvaluationSchema:
    required_tables: List[str] = field(
        default_factory=lambda: ["phase2_pareto_results", "phase2_category_results"]
    )
    allowed_tables: List[str] = field(
        default_factory=lambda: ["phase2_pareto_results", "phase2_category_results"]
    )
    blocked_legacy_experiment_ids: Set[str] = field(default_factory=lambda: {"exp_course_navi_01"})
    blocked_legacy_tables: Set[str] = field(default_factory=lambda: {"benchmark_results"})
    blocked_legacy_metrics: Set[str] = field(
        default_factory=lambda: {"avg_latency_sec", "feasibility_rate", "relevance_score", "api_calls"}
    )
    allowed_metrics_by_table: Dict[str, Set[str]] = field(
        default_factory=lambda: {k: set(v) for k, v in DEFAULT_ALLOWED_METRICS_BY_TABLE.items()}
    )
    metric_aliases: Dict[str, List[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in DEFAULT_METRIC_ALIASES.items()}
    )
    figures: List[Dict[str, Any]] = field(default_factory=list)
    schema_source: Optional[str] = None


def resolve_evaluation_schema_path(
    repo_root: Path,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    explicit_path: Optional[Path] = None,
) -> Optional[Path]:
    if explicit_path and explicit_path.exists():
        return explicit_path
    candidates: List[Path] = []
    if project_id and paper_id:
        candidates.append(repo_root / "projects" / project_id / "papers" / paper_id / "evaluation_schema.yaml")
    if project_id:
        candidates.append(repo_root / "projects" / project_id / "evaluation_schema.yaml")
    candidates.append(repo_root / "templates" / "defaults" / "evaluation_schema.yaml")
    for c in candidates:
        if c.exists():
            return c
    return None


def load_evaluation_schema(
    repo_root: Path,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    explicit_path: Optional[Path] = None,
) -> EvaluationSchema:
    schema = EvaluationSchema()
    path = resolve_evaluation_schema_path(repo_root, project_id, paper_id, explicit_path)
    if path is None or yaml is None:
        return schema

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return schema
    if not isinstance(data, dict):
        return schema

    schema.schema_source = str(path)
    if isinstance(data.get("required_tables"), list):
        schema.required_tables = [str(t) for t in data["required_tables"] if t]
    if isinstance(data.get("allowed_tables"), list):
        schema.allowed_tables = [str(t) for t in data["allowed_tables"] if t]
    elif isinstance(data.get("required_tables"), list):
        schema.allowed_tables = list(schema.required_tables)

    if isinstance(data.get("blocked_legacy_experiment_ids"), list):
        schema.blocked_legacy_experiment_ids = {str(x) for x in data["blocked_legacy_experiment_ids"] if x}
    if isinstance(data.get("blocked_legacy_tables"), list):
        schema.blocked_legacy_tables = {str(x) for x in data["blocked_legacy_tables"] if x}
    if isinstance(data.get("blocked_legacy_metrics"), list):
        schema.blocked_legacy_metrics = {str(x) for x in data["blocked_legacy_metrics"] if x}

    if isinstance(data.get("allowed_metrics_by_table"), dict):
        parsed: Dict[str, Set[str]] = {}
        for tbl, cols in data["allowed_metrics_by_table"].items():
            if isinstance(cols, list):
                parsed[str(tbl)] = {str(c) for c in cols if c}
        if parsed:
            schema.allowed_metrics_by_table = parsed

    if isinstance(data.get("metric_aliases"), dict):
        aliases = {k: list(v) for k, v in DEFAULT_METRIC_ALIASES.items()}
        for k, v in data["metric_aliases"].items():
            if isinstance(v, list):
                aliases[str(k)] = [str(x) for x in v if x]
        schema.metric_aliases = aliases

    if isinstance(data.get("figures"), list):
        schema.figures = [f for f in data["figures"] if isinstance(f, dict)]

    return schema
