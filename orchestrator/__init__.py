# orchestrator/__init__.py
"""orchestrator: 収束制御・オーケストレーション基盤パッケージ (Phase 4 / Phase 5)

エクスポートシンボル:
  - DefectScorer, FindingItem, AuditScoreResult, IterationProgression
  - TriangularAligner, AlignmentRecord
  - ScopeCalibrator, CalibrationPatch
  - ConvergenceOrchestrator, OrchestratorState, IterationRecord
  - AgentReviser
"""

from __future__ import annotations

from orchestrator.scorer import (
    AuditScoreResult,
    DefectScorer,
    FindingItem,
    IterationProgression,
)
from orchestrator.triangular_aligner import (
    AlignmentRecord,
    TriangularAligner,
)
from orchestrator.scope_calibrator import (
    CalibrationPatch,
    ScopeCalibrator,
)
from orchestrator.state_machine import (
    ConvergenceOrchestrator,
    IterationRecord,
    OrchestratorState,
)
from orchestrator.agent_runner import AgentReviser

__all__ = [
    "DefectScorer",
    "FindingItem",
    "AuditScoreResult",
    "IterationProgression",
    "TriangularAligner",
    "AlignmentRecord",
    "ScopeCalibrator",
    "CalibrationPatch",
    "ConvergenceOrchestrator",
    "IterationRecord",
    "OrchestratorState",
    "AgentReviser",
]
