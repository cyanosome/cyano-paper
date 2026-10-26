# agents/__init__.py
"""agents: 4-Agent 役割分離アーキテクチャおよびアクセス制御基盤 (Phase 5)

エクスポートシンボル:
  - RBACEnforcer, RBACPermissionError, ProtectedPathViolationError
  - SubagentSpec, get_subagent_specs, load_prompt, create_subagent_definitions
"""

from __future__ import annotations

from agents.rbac import (
    ProtectedPathViolationError,
    RBACEnforcer,
    RBACPermissionError,
)
from agents.subagents import (
    SubagentSpec,
    create_subagent_definitions,
    get_subagent_specs,
    load_prompt,
)

__all__ = [
    "RBACEnforcer",
    "RBACPermissionError",
    "ProtectedPathViolationError",
    "SubagentSpec",
    "get_subagent_specs",
    "load_prompt",
    "create_subagent_definitions",
]
