# orchestrator/triangular_aligner.py
"""TriangularAligner: 三角論理突合機 (1章 ↔ 5章 ↔ 6章)

仕様準拠:
  - ADR-0007: 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用
  - ADR-0008: 実験数値捏造防止 (Zero-Hallucination) と「妥当性への脅威」必須配置
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.engine.orchestrator.scorer import FindingItem
from backend.engine.context.evaluation_schema import load_evaluation_schema


@dataclass
class AlignmentRecord:
    """三角論理突合の各貢献項目ごとの照合結果レコード"""
    contribution_id: str
    sec1_claim: str
    sec5_evidence: str
    sec6_summary: str
    status: str  # "ALIGNED", "UNBACKED_CLAIM", "SCOPE_INFLATION", "CONCLUSION_DRIFT"
    detail: str


class TriangularAligner:
    """ADR-0007 / ADR-0008 に準拠した三角論理突合機"""

    # 誇張・過大表現（Scope Inflation）の検知語句
    FORBIDDEN_ABSOLUTES = [
        "あらゆる環境下で",
        "完全に解決",
        "100%の精度",
        "比類なき",
        "いかなる状況でも",
        "完全に防止",
        "あらゆる条件下",
    ]

    # メトリック名から日本語・英語本文中の言及候補へのマッピング
    METRIC_ALIASES: Dict[str, List[str]] = {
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

    def __init__(
        self,
        workspace_root: Path | str,
        db_path: Optional[Path | str] = None,
        project_id: Optional[str] = None,
        paper_id: Optional[str] = None,
    ):
        self.workspace_root = Path(workspace_root)
        self.db_path = Path(db_path) if db_path else (self.workspace_root / "data" / "experiments.db")
        self.schema = load_evaluation_schema(
            self.workspace_root, project_id=project_id, paper_id=paper_id
        )
        self.METRIC_ALIASES = dict(self.schema.metric_aliases)

    def _extract_keywords(self, contrib: Dict[str, Any]) -> List[str]:
        """貢献項目から検索用キーワードを抽出する"""
        cid = contrib.get("id", "")
        title = contrib.get("title", "")
        claim_ja = contrib.get("claim_ja", "")
        expected_metric = contrib.get("expected_metric", "")

        keywords: List[str] = []
        if cid:
            keywords.append(cid)
        if title:
            keywords.append(title)
            # 助詞・句読点で分割した主要フレーズ (文字クラスではなく正規表現グループで分割)
            parts = re.split(r"(?:に基づく|を伴う|を用いた|の|[，、\s（）()])+", title)
            keywords.extend([p for p in parts if len(p) >= 3])
        if claim_ja:
            clauses = re.split(r"[，、。\s]+", claim_ja)
            keywords.extend([c[:10] for c in clauses if len(c) >= 4])
        if expected_metric and expected_metric in self.METRIC_ALIASES:
            keywords.extend(self.METRIC_ALIASES[expected_metric])

        return list(dict.fromkeys(keywords))

    def _check_mention(self, text: str, keywords: List[str]) -> bool:
        """テキスト内にキーワードのいずれかが含まれているか判定"""
        for kw in keywords:
            if not kw:
                continue
            # 短い識別子 (例: C1, C2) は単語境界で誤爆防止
            if re.match(r"^C\d+$", kw):
                if re.search(r"(?<![A-Za-z0-9])" + re.escape(kw) + r"(?![A-Za-z0-9])", text):
                    return True
            elif kw in text:
                return True
        return False

    def _check_sec5_evidence(self, contrib: Dict[str, Any], sec5_text: str) -> bool:
        """第5章に定量的実証・言及が存在するか検査"""
        expected_metric = contrib.get("expected_metric", "")

        # 1. 期待メトリック名がそのまま出現
        if expected_metric and expected_metric in sec5_text:
            return True

        # 2. メトリックのエイリアス語句が出現
        if expected_metric in self.METRIC_ALIASES:
            aliases = self.METRIC_ALIASES[expected_metric]
            if any(alias in sec5_text for alias in aliases):
                return True

        # 3. 期待メトリックが未指定の場合、titleなどの主要キーワードが第5章に出現
        if not expected_metric:
            keywords = self._extract_keywords(contrib)
            if any(kw in sec5_text for kw in keywords if len(kw) >= 4):
                return True

        return False

    def _verify_in_db(self, expected_metric: str) -> bool:
        """実験DB（data/experiments.db）に実測値が存在するか検査"""
        if not self.db_path.exists() or not expected_metric:
            return True  # DB未配置またはメトリック未指定時はスキップ

        try:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
            cursor = conn.cursor()

            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = {row[0] for row in cursor.fetchall()}

            metric_norm = expected_metric.strip().lower()
            db_cols: set[str] = set()
            has_rows = False

            # スキーマ定義テーブルの優先検査
            for p2_table in self.schema.allowed_tables:
                if p2_table in tables:
                    cursor.execute(f"SELECT count(*) FROM {p2_table}")
                    if cursor.fetchone()[0] > 0:
                        has_rows = True
                    cursor.execute(f"PRAGMA table_info({p2_table})")
                    db_cols |= {col[1].lower() for col in cursor.fetchall()}

            # レガシー単体テスト DB 向け benchmark_results 検査
            if not has_rows and "benchmark_results" in tables:
                cursor.execute("SELECT count(*) FROM benchmark_results")
                if cursor.fetchone()[0] > 0:
                    has_rows = True
                cursor.execute("PRAGMA table_info(benchmark_results)")
                db_cols |= {col[1].lower() for col in cursor.fetchall()}

            conn.close()

            if not has_rows:
                return False

            if metric_norm in db_cols or metric_norm in self.METRIC_ALIASES:
                return True

            # 既知のメトリック対応マッピング (ADR-0008 / Phase 2)
            metric_col_map = {
                "latency_reduction_ratio": ("avg_latency_sec", "latency_med_ms"),
                "pruned_nodes_count": ("api_calls",),
                "constraint_satisfaction_rate": ("feasibility_rate", "prereq_satisfaction_rate"),
                "relevance_score": ("relevance_score", "semantic_relevance_ndcg10", "ndcg_at_10"),
            }
            if metric_norm in metric_col_map and any(col in db_cols for col in metric_col_map[metric_norm]):
                return True

            return False
        except Exception:
            return False

    def _detect_overclaiming(self, sec1: str, sec6: str, metric: str) -> bool:
        """過大主張（Scope Inflation）を検知"""
        return any(term in sec1 or term in sec6 for term in self.FORBIDDEN_ABSOLUTES)

    def run_alignment(
        self,
        anchor_data: Dict[str, Any],
        sec1_text: str,
        sec5_text: str,
        sec6_text: str,
    ) -> Tuple[List[AlignmentRecord], List[FindingItem]]:
        """1章・5章・6章および不変コアアンカーの三角論理突合を実行"""
        records: List[AlignmentRecord] = []
        findings: List[FindingItem] = []

        contributions = anchor_data.get("contributions", [])
        for contrib in contributions:
            cid = contrib.get("id", "UNKNOWN")
            claim_ja = contrib.get("claim_ja", "")
            expected_metric = contrib.get("expected_metric", "")
            keywords = self._extract_keywords(contrib)

            # 1. 第1章での言及検査
            has_sec1 = self._check_mention(sec1_text, keywords)

            # 2. 第5章での定量的実証検査
            has_sec5 = self._check_sec5_evidence(contrib, sec5_text)

            # 3. 第6章での結言一致検査
            has_sec6 = self._check_mention(sec6_text, keywords)

            # 4. 実験DBとの整合性検査 (ADR-0008)
            db_verified = self._verify_in_db(expected_metric)

            # 5. 過大主張検査 (章別に過大語句を特定)
            sec1_inflation_terms = [t for t in self.FORBIDDEN_ABSOLUTES if t in sec1_text]
            sec6_inflation_terms = [t for t in self.FORBIDDEN_ABSOLUTES if t in sec6_text]
            has_inflation = bool(sec1_inflation_terms or sec6_inflation_terms)

            # 各章ごとの論理欠陥指摘の生成 (隠蔽せず全件報告)
            if not has_sec5 or not db_verified:
                findings.append(FindingItem(
                    severity="BLOCKER",
                    category="三角論理不整合",
                    file="05_evaluation.md",
                    line=None,
                    message=f"主貢献 {cid} ('{claim_ja[:30]}...') に対応する定量的実証が第5章または実験DBに存在しません。",
                    snippet=f"expected_metric: {expected_metric}",
                ))

            if not has_sec1:
                findings.append(FindingItem(
                    severity="BLOCKER",
                    category="三角論理不整合",
                    file="01_introduction.md",
                    line=None,
                    message=f"主貢献 {cid} が第1章（はじめに）で明示的に宣言されていません。",
                    snippet=claim_ja[:60],
                ))

            if sec1_inflation_terms:
                findings.append(FindingItem(
                    severity="BLOCKER",
                    category="三角論理不整合",
                    file="01_introduction.md",
                    line=None,
                    message=f"主貢献 {cid} の記述に過大主張・適用範囲の肥大化が検知されました (検知語句: {', '.join(sec1_inflation_terms)})。",
                    snippet=claim_ja[:60],
                ))

            if sec6_inflation_terms:
                findings.append(FindingItem(
                    severity="BLOCKER",
                    category="三角論理不整合",
                    file="06_conclusion.md",
                    line=None,
                    message=f"結言において主貢献 {cid} に関連する過大主張が検知されました (検知語句: {', '.join(sec6_inflation_terms)})。",
                    snippet=claim_ja[:60],
                ))

            if not has_sec6:
                findings.append(FindingItem(
                    severity="MAJOR",
                    category="三角論理不整合",
                    file="06_conclusion.md",
                    line=None,
                    message=f"主貢献 {cid} が第6章（結言）で総括されていません。",
                    snippet=claim_ja[:60],
                ))

            # 代表ステータスおよび詳細の決定
            if not has_sec5 or not db_verified or not has_sec1:
                status = "UNBACKED_CLAIM"
                detail = f"主貢献 {cid} の宣言または実証が不十分です。"
            elif has_inflation:
                status = "SCOPE_INFLATION"
                detail = f"主貢献 {cid} に過大表現が存在します。"
            elif not has_sec6:
                status = "CONCLUSION_DRIFT"
                detail = f"主貢献 {cid} が第6章で総括されていません。"
            else:
                status = "ALIGNED"
                detail = "整合"

            records.append(AlignmentRecord(
                contribution_id=cid,
                sec1_claim=claim_ja,
                sec5_evidence=expected_metric if has_sec5 else "MISSING",
                sec6_summary="FOUND" if has_sec6 else "MISSING",
                status=status,
                detail=detail,
            ))

        return records, findings

    def align_files(
        self,
        target_dir: Path,
        anchor_file: Optional[Path] = None,
    ) -> Tuple[List[AlignmentRecord], List[FindingItem]]:
        """ファイルパスから自動でテキストを読み込み三角論理突合を実行"""
        if anchor_file is None:
            real_anchor = self.workspace_root / "context" / "anchor.json"
            sample_anchor = self.workspace_root / "context" / "anchor.sample.json"
            if target_dir.name != "sample_src" and real_anchor.exists():
                anchor_file = real_anchor
            else:
                anchor_file = sample_anchor

        if not anchor_file.exists():
            return [], [
                FindingItem(
                    severity="BLOCKER",
                    category="アンカー欠損",
                    file=str(anchor_file),
                    line=None,
                    message=f"不変コアアンカーファイル '{anchor_file}' が存在しません。",
                )
            ]

        with open(anchor_file, encoding="utf-8") as f:
            anchor_data = json.load(f)

        sec1_path = target_dir / "01_introduction.md"
        # 新5章構成 (04_evaluation.md, 05_conclusion.md) と旧6章構成 (05_evaluation.md, 06_conclusion.md) の双方に対応
        sec5_path = target_dir / "04_evaluation.md" if (target_dir / "04_evaluation.md").exists() else target_dir / "05_evaluation.md"
        sec6_path = target_dir / "05_conclusion.md" if (target_dir / "05_conclusion.md").exists() else target_dir / "06_conclusion.md"

        sec1_text = sec1_path.read_text(encoding="utf-8") if sec1_path.exists() else ""
        sec5_text = sec5_path.read_text(encoding="utf-8") if sec5_path.exists() else ""
        sec6_text = sec6_path.read_text(encoding="utf-8") if sec6_path.exists() else ""

        return self.run_alignment(anchor_data, sec1_text, sec5_text, sec6_text)
