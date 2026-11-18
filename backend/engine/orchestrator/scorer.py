# orchestrator/scorer.py
"""DefectScorer: 重大度欠陥スコア U(t) 算出機 & 編集距離・進行度・異常検知

仕様準拠:
  - ADR-0009: 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定プロトコル
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class FindingItem:
    """監査指摘項目データクラス"""
    severity: str  # "BLOCKER", "MAJOR", "MINOR", "INFO"
    category: str
    file: str
    line: Optional[int]
    message: str
    snippet: str = ""

    @property
    def weight(self) -> float:
        sev = (self.severity or "").strip().upper()
        if sev == "BLOCKER":
            return DefectScorer.WEIGHT_BLOCKER
        elif sev == "MAJOR":
            return DefectScorer.WEIGHT_MAJOR
        elif sev == "MINOR":
            return DefectScorer.WEIGHT_MINOR
        return 0.0


@dataclass
class AuditScoreResult:
    """重大度欠陥スコア算出結果"""
    score: float
    n_blocker: int
    n_major: int
    n_minor: int
    is_accepted: bool


@dataclass
class IterationProgression:
    """イテレーション進行度および異常検知結果"""
    iteration: int
    score: float
    delta_prev: float
    delta_two_prev: Optional[float]
    is_stagnated: bool
    is_oscillating: bool
    is_degraded: bool


class DefectScorer:
    """重大度重み付き残存欠陥スコア U(t) および編集距離・異常検知エンジン (ADR-0009)"""

    WEIGHT_BLOCKER = 10.0
    WEIGHT_MAJOR = 3.0
    WEIGHT_MINOR = 0.5
    ACCEPT_THRESHOLD = 1.5
    STAGNATION_THRESHOLD = 0.015
    REVERT_RATIO_THRESHOLD = 0.3

    @classmethod
    def calculate_score(cls, findings: List[Any]) -> AuditScoreResult:
        """指摘事項リストから U(t) スコアおよび採択判定を計算する"""
        n_blocker = 0
        n_major = 0
        n_minor = 0

        for f in findings:
            sev = None
            if hasattr(f, "severity"):
                sev = getattr(f, "severity")
            elif isinstance(f, dict) and "severity" in f:
                sev = f["severity"]

            if sev is not None:
                sev_str = str(sev).strip().upper()
                if sev_str == "BLOCKER":
                    n_blocker += 1
                elif sev_str == "MAJOR":
                    n_major += 1
                elif sev_str == "MINOR":
                    n_minor += 1

        score = round(
            cls.WEIGHT_BLOCKER * n_blocker
            + cls.WEIGHT_MAJOR * n_major
            + cls.WEIGHT_MINOR * n_minor,
            4,
        )
        is_accepted = (n_blocker == 0 and n_major == 0 and score <= cls.ACCEPT_THRESHOLD)
        return AuditScoreResult(score, n_blocker, n_major, n_minor, is_accepted)

    @staticmethod
    def compute_edit_distance(text_a: Optional[str], text_b: Optional[str]) -> float:
        """difflib.SequenceMatcher による正規化編集非類似度 (0.0: 完全一致, 1.0: 完全不一致)"""
        text_a_str = text_a or ""
        text_b_str = text_b or ""
        if not text_a_str and not text_b_str:
            return 0.0
        if text_a_str == text_b_str:
            return 0.0
        matcher = difflib.SequenceMatcher(None, text_a_str, text_b_str, autojunk=False)
        return round(1.0 - matcher.ratio(), 4)

    @classmethod
    def evaluate_progression(
        cls,
        history_scores: List[float],
        history_drafts: List[str],
    ) -> IterationProgression:
        """履歴情報から停滞・振動・スコア悪化を検知する"""
        if not history_scores:
            return IterationProgression(
                iteration=0,
                score=0.0,
                delta_prev=0.0,
                delta_two_prev=None,
                is_stagnated=False,
                is_oscillating=False,
                is_degraded=False,
            )

        curr_idx = len(history_scores) - 1
        curr_score = history_scores[curr_idx]

        if curr_idx == 0:
            return IterationProgression(
                iteration=1,
                score=curr_score,
                delta_prev=1.0,
                delta_two_prev=None,
                is_stagnated=False,
                is_oscillating=False,
                is_degraded=False,
            )

        draft_curr = history_drafts[curr_idx] if curr_idx < len(history_drafts) else ""
        draft_prev = history_drafts[curr_idx - 1] if (curr_idx - 1) < len(history_drafts) else ""
        delta_prev = cls.compute_edit_distance(draft_curr, draft_prev)

        prev_score = history_scores[curr_idx - 1]
        is_degraded = curr_score >= prev_score
        is_stagnated = (delta_prev < cls.STAGNATION_THRESHOLD) and (curr_score > cls.ACCEPT_THRESHOLD)

        delta_two_prev = None
        is_oscillating = False
        if curr_idx >= 2:
            draft_two_prev = history_drafts[curr_idx - 2] if (curr_idx - 2) < len(history_drafts) else ""
            delta_two_prev = cls.compute_edit_distance(draft_curr, draft_two_prev)
            if delta_two_prev < (delta_prev * cls.REVERT_RATIO_THRESHOLD):
                is_oscillating = True

        return IterationProgression(
            iteration=curr_idx + 1,
            score=curr_score,
            delta_prev=delta_prev,
            delta_two_prev=delta_two_prev,
            is_stagnated=is_stagnated,
            is_oscillating=is_oscillating,
            is_degraded=is_degraded,
        )
