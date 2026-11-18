# orchestrator/state_machine.py
"""ConvergenceOrchestrator: 最大3反復（T_max=3）の自律収束ループ・ステートマシン制御

仕様準拠:
  - ADR-0009: 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定プロトコル
  - ADR-0007: 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用
  - ADR-0010: Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の採用
"""

from __future__ import annotations

import datetime
import json
import logging
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from backend.engine.orchestrator.scorer import (
    AuditScoreResult,
    DefectScorer,
    FindingItem,
    IterationProgression,
)
from backend.engine.orchestrator.triangular_aligner import TriangularAligner
from backend.engine.orchestrator.scope_calibrator import ScopeCalibrator
from backend.engine.audit.audit_paper import PaperAuditor

logger = logging.getLogger("orchestrator.state_machine")


class OrchestratorState(str, Enum):
    """オーケストレータの状態定義"""
    INITIALIZED = "INITIALIZED"
    DRAFTING = "DRAFTING"
    AUDITING = "AUDITING"
    CHECK_CONVERGENCE = "CHECK_CONVERGENCE"
    AC_INTERVENTION = "AC_INTERVENTION"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


@dataclass
class IterationRecord:
    """各イテレーションの実行記録データクラス"""
    iteration: int
    score: float
    n_blocker: int
    n_major: int
    n_minor: int
    delta_prev: float
    state: str
    action_taken: str
    progression: Optional[Dict[str, Any]] = None
    findings_count: int = 0


class ConvergenceOrchestrator:
    """最大 T_max 回の自律収束ループを統括するステートマシンエンジン"""

    def __init__(
        self,
        workspace_root: Path,
        target_dir: Path,
        anchor_file: Optional[Path] = None,
        max_iterations: int = 3,
        reviser_fn: Optional[Callable[[int, List[Any]], None]] = None,
        telemetry_path: Optional[Path] = None,
        auto_commit: Optional[bool] = None,
        db_path: Optional[Path] = None,
        phase: Optional[str] = None,
    ):
        self.workspace_root = workspace_root
        self.target_dir = target_dir
        if not self.target_dir.exists():
            raise FileNotFoundError(f"対象ディレクトリが存在しません: {self.target_dir}")

        self.anchor_file = anchor_file or (workspace_root / "context" / "anchor.sample.json")
        self.max_iterations = max_iterations
        self.reviser_fn = reviser_fn
        self.telemetry_path = telemetry_path or (workspace_root / "dist" / "iteration_history.json")
        self.auto_commit = auto_commit
        self.db_path = db_path
        self.phase = phase or "ideation"

        self.current_iteration = 0
        self.state = OrchestratorState.INITIALIZED
        self.history_scores: List[float] = []
        self.history_drafts: List[str] = []
        self.draft_snapshots: Dict[int, Dict[str, str]] = {}
        self.iteration_records: List[IterationRecord] = []
        self.best_iteration: int = 0
        self.best_score: float = float("inf")
        self.ac_intervention_details: Optional[Dict[str, Any]] = None

        self.scorer = DefectScorer()
        self.aligner = TriangularAligner(workspace_root, db_path=db_path)
        self.calibrator = ScopeCalibrator(workspace_root, auto_commit=auto_commit)

    def _capture_draft_snapshot(self) -> Dict[str, str]:
        """target_dir 内の全 Markdown ファイルおよび anchor_file の内容を保存"""
        snapshot: Dict[str, str] = {}
        if self.target_dir.exists():
            for f in sorted(self.target_dir.glob("*.md")):
                snapshot[f.name] = f.read_text(encoding="utf-8", errors="replace")
        if self.anchor_file and self.anchor_file.exists():
            snapshot["__anchor__"] = self.anchor_file.read_text(encoding="utf-8", errors="replace")
        return snapshot

    def _get_current_draft_text(self) -> str:
        """全 Markdown ファイルを結合した文字列を返す（編集距離計算用）"""
        if not self.target_dir.exists():
            return ""
        parts = []
        for f in sorted(self.target_dir.glob("*.md")):
            parts.append(f.read_text(encoding="utf-8", errors="replace"))
        return "\n\n".join(parts)

    def _restore_draft_snapshot(self, iteration: int) -> None:
        """指定イテレーションのスナップショットで target_dir および anchor_file を完全復元"""
        if iteration not in self.draft_snapshots:
            return
        snapshot = self.draft_snapshots[iteration]

        # イテレーション進行中に追加された余剰ファイルを削除
        if self.target_dir.exists():
            for current_file in self.target_dir.glob("*.md"):
                if current_file.name not in snapshot:
                    try:
                        current_file.unlink()
                    except Exception as e:
                        logger.warning(f"余剰ファイル削除に失敗: {current_file} ({e})")

        for fname, content in snapshot.items():
            if fname == "__anchor__":
                if self.anchor_file:
                    self.anchor_file.write_text(content, encoding="utf-8")
            else:
                fpath = self.target_dir / fname
                fpath.write_text(content, encoding="utf-8")

    def _run_audit(self) -> Tuple[AuditScoreResult, List[Any]]:
        """総合静的監査（audit_paper）および三角論理突合（TriangularAligner）を実行"""
        # 1. 総合静的監査
        rel_target = (
            str(self.target_dir.relative_to(self.workspace_root))
            if self.target_dir.is_relative_to(self.workspace_root)
            else str(self.target_dir)
        )
        rel_anchor = (
            str(self.anchor_file.relative_to(self.workspace_root))
            if self.anchor_file.is_relative_to(self.workspace_root)
            else str(self.anchor_file)
        )

        auditor = PaperAuditor(
            repo_root=self.workspace_root,
            target_dir=rel_target,
            anchor_file=rel_anchor,
            phase=self.phase,
        )
        auditor.run_audit()

        # 2. 三角論理突合
        _, align_findings = self.aligner.align_files(self.target_dir, self.anchor_file)

        # 3. 指摘事項の統合とスコア算出
        all_findings = list(auditor.findings) + list(align_findings)
        score_result = self.scorer.calculate_score(all_findings)
        return score_result, all_findings

    def run_convergence_loop(self) -> Dict[str, Any]:
        """最大 T_max 反復の自律収束ループを実行"""
        for t in range(1, self.max_iterations + 1):
            self.current_iteration = t

            # 1. 現ドラフトのテキストとスナップショットの取得
            draft_text = self._get_current_draft_text()
            self.history_drafts.append(draft_text)
            self.draft_snapshots[t] = self._capture_draft_snapshot()

            # 2. 状態: AUDITING
            self.state = OrchestratorState.AUDITING
            score_result, all_findings = self._run_audit()
            self.history_scores.append(score_result.score)

            # 最良ドラフトの更新 (argmin U(j))
            if score_result.score < self.best_score:
                self.best_score = score_result.score
                self.best_iteration = t

            # 3. 進行度・異常検知評価
            progression = self.scorer.evaluate_progression(
                self.history_scores, self.history_drafts
            )

            # 4. 状態: CHECK_CONVERGENCE
            self.state = OrchestratorState.CHECK_CONVERGENCE

            if score_result.is_accepted:
                self.state = OrchestratorState.ACCEPTED
                self.iteration_records.append(
                    IterationRecord(
                        iteration=t,
                        score=score_result.score,
                        n_blocker=score_result.n_blocker,
                        n_major=score_result.n_major,
                        n_minor=score_result.n_minor,
                        delta_prev=progression.delta_prev,
                        state=self.state.value,
                        action_taken="ACCEPT",
                        progression=asdict(progression),
                        findings_count=len(all_findings),
                    )
                )
                break

            # 強制打ち切り・Area Chair裁定の発火判定
            is_limit_reached = (t == self.max_iterations)
            is_stagnated = progression.is_stagnated and (t >= 2)
            is_oscillating = progression.is_oscillating and (t >= 3)
            is_degraded = progression.is_degraded and (t >= 2)

            if is_limit_reached or is_stagnated or is_oscillating or is_degraded:
                # 状態: AC_INTERVENTION
                self.state = OrchestratorState.AC_INTERVENTION
                reason = "max_iterations"
                if is_stagnated:
                    reason = "stagnation"
                elif is_oscillating:
                    reason = "revert_oscillation"
                elif is_degraded:
                    reason = "score_degradation"

                # 1. 最良候補ドラフトの復元
                if self.best_iteration != t:
                    self._restore_draft_snapshot(self.best_iteration)

                # 2. Scope Calibration パッチの生成と適用
                calib_patches = self.calibrator.generate_calibrations(
                    self.target_dir, self.anchor_file
                )
                applied_results = self.calibrator.apply_calibrations(calib_patches)

                # 3. 再監査
                post_score, post_findings = self._run_audit()

                if post_score.score < self.best_score:
                    self.best_score = post_score.score

                self.ac_intervention_details = {
                    "triggered": True,
                    "iteration": t,
                    "reason": reason,
                    "best_iteration_selected": self.best_iteration,
                    "patches_generated": len(calib_patches),
                    "patches_applied": len(applied_results),
                    "score_before_ac": score_result.score,
                    "score_after_ac": post_score.score,
                    "is_accepted_after_ac": post_score.is_accepted,
                    "post_findings_count": len(post_findings),
                }

                self.iteration_records.append(
                    IterationRecord(
                        iteration=t,
                        score=score_result.score,
                        n_blocker=score_result.n_blocker,
                        n_major=score_result.n_major,
                        n_minor=score_result.n_minor,
                        delta_prev=progression.delta_prev,
                        state=self.state.value,
                        action_taken=f"AC_INTERVENTION ({reason})",
                        progression=asdict(progression),
                        findings_count=len(all_findings),
                    )
                )
                break

            # 正常改善継続中 -> リライト実行
            self.iteration_records.append(
                IterationRecord(
                    iteration=t,
                    score=score_result.score,
                    n_blocker=score_result.n_blocker,
                    n_major=score_result.n_major,
                    n_minor=score_result.n_minor,
                    delta_prev=progression.delta_prev,
                    state="REVISING",
                    action_taken="REVISE",
                    progression=asdict(progression),
                    findings_count=len(all_findings),
                )
            )

            if self.reviser_fn:
                self.reviser_fn(t, all_findings)

        # テレメトリログの保存
        self._write_telemetry()

        return {
            "final_state": self.state.value,
            "total_iterations": self.current_iteration,
            "best_iteration": self.best_iteration,
            "best_score": self.best_score,
            "history": [asdict(r) for r in self.iteration_records],
            "ac_intervention": self.ac_intervention_details,
            "telemetry_file": str(self.telemetry_path),
        }

    def _write_telemetry(self) -> None:
        """実行ログ（dist/iteration_history.json）を書き出す"""
        try:
            self.telemetry_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "timestamp": datetime.datetime.now().isoformat(),
                "target_dir": str(self.target_dir),
                "anchor_file": str(self.anchor_file),
                "max_iterations": self.max_iterations,
                "final_state": self.state.value,
                "total_iterations": self.current_iteration,
                "best_iteration": self.best_iteration,
                "best_score": self.best_score,
                "history": [asdict(r) for r in self.iteration_records],
                "ac_intervention": self.ac_intervention_details,
            }
            with open(self.telemetry_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"テレメトリログ出力に失敗しました: {e}")
