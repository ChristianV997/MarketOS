"""Fail-closed operator route gates; sole internal membership and explicit permission.

A refused request runs no handler code, state change, or outbound operation.
"""
from __future__ import annotations

from .http import require_workspace_permission
from .repository import OWNER_TYPE
from .roles import (
    COMMERCE_EXECUTION_WRITE,
    COMMERCIAL_INTELLIGENCE_RUN,
    CREATIVE_INTELLIGENCE_RUN,
    INTELLIGENCE_RUN,
    RUNTIME_CONTROL_WRITE,
)

runtime_control_gate = require_workspace_permission(OWNER_TYPE, RUNTIME_CONTROL_WRITE)
commerce_execution_gate = require_workspace_permission(OWNER_TYPE, COMMERCE_EXECUTION_WRITE)
intelligence_run_gate = require_workspace_permission(OWNER_TYPE, INTELLIGENCE_RUN)
creative_intelligence_run_gate = require_workspace_permission(OWNER_TYPE, CREATIVE_INTELLIGENCE_RUN)
commercial_intelligence_run_gate = require_workspace_permission(OWNER_TYPE, COMMERCIAL_INTELLIGENCE_RUN)

__all__ = [
    "commerce_execution_gate",
    "runtime_control_gate",
    "commercial_intelligence_run_gate",
    "creative_intelligence_run_gate",
    "intelligence_run_gate",
]
