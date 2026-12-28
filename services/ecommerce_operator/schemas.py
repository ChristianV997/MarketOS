"""services.ecommerce_operator.schemas — LaunchReadiness, ContributionProfitResult,
ScaleDecision."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from backend.economics.kernel import EvidenceRef, Money
from typing import Any

DECISIONS = (
    "kill", "iterate_offer", "iterate_creative", "continue_test",
    "scale_cautiously", "scale_approved", "blocked",
)


@dataclass
class LaunchReadiness:
    ready: bool
    blocked_reasons: list[str] = field(default_factory=list)
    checklist: dict[str, bool] = field(default_factory=dict)
    live_mode_checklist: dict[str, Any] | None = None
    status: str = "blocked"  # launch_guard raises it only when the launch is ready
    generated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ready": self.ready,
            "blocked_reasons": list(self.blocked_reasons),
            "checklist": dict(self.checklist),
            "live_mode_checklist": self.live_mode_checklist,
            "status": self.status,
            "generated_at": self.generated_at,
        }


@dataclass(frozen=True)
class ContributionScope:
    """One tenant, product, currency and tax-exclusive period, end exclusive."""
    workspace_id: str
    product_name: str
    currency: str
    period_start: str
    period_end: str
    timezone: str
    tax_basis: str = "exclusive"

    def __post_init__(self) -> None:
        if any(not isinstance(v, str) or not v.strip() for v in (self.workspace_id, self.product_name)):
            raise ValueError("workspace and product are required")
        if date.fromisoformat(self.period_start) >= date.fromisoformat(self.period_end):
            raise ValueError("invalid contribution period")
        for value in (self.period_start, self.period_end):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("invalid contribution period")
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, TypeError, ValueError):
            raise ValueError("invalid contribution timezone") from None
        object.__setattr__(self, "currency", Money(0, self.currency).currency)
        if self.tax_basis != "exclusive":
            raise ValueError("contribution requires tax-exclusive amounts")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScopedContributionEvidence:
    """Reference to an externally reviewed, complete and deduplicated aggregate."""
    scope: ContributionScope
    reference: EvidenceRef


def _rounded(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


@dataclass
class ContributionProfitResult:
    product_name: str
    actual_spend: float | None = None
    actual_revenue_raw: float | None = None
    actual_revenue_reconciled: float | None = None
    actual_orders: int | None = None
    refunds: float | None = None
    supplier_costs: float | None = None
    payment_fees: float | None = None
    contribution_profit: float | None = None
    contribution_margin: float | None = None
    reconciliation: dict[str, Any] = field(default_factory=dict)
    has_data: bool = False
    status: str = "needs_live_data"
    generated_at: float = field(default_factory=time.time)
    chargebacks: float | None = None
    other_variable_costs: float | None = None
    gross_captured_revenue: float | None = None
    net_receipts: float | None = None
    unattributed_gross_revenue: float | None = None
    decision_roas: float | None = None
    measurement_verified: bool = False
    measurement_scope: dict[str, Any] | None = None
    evidence_ids: dict[str, str] = field(default_factory=dict)
    evidence_blockers: list[str] = field(default_factory=list)
    raw_workspace_observations: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key in ("actual_spend", "actual_revenue_raw", "actual_revenue_reconciled", "refunds",
                    "supplier_costs", "payment_fees", "contribution_profit", "chargebacks",
                    "other_variable_costs", "gross_captured_revenue", "net_receipts",
                    "unattributed_gross_revenue"):
            data[key] = _rounded(data[key])
        for key in ("contribution_margin", "decision_roas"):
            data[key] = _rounded(data[key], 4)
        return data


@dataclass
class ScaleDecision:
    decision: str
    decision_reason: str
    next_action: str
    contribution_profit: float | None = None
    contribution_margin: float | None = None
    roas: float | None = None
    status: str = "needs_live_data"
    generated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "advisory_only": True,
            "live_execution_authorized": False,
            "decision_reason": self.decision_reason,
            "next_action": self.next_action,
            "contribution_profit": _rounded(self.contribution_profit),
            "contribution_margin": _rounded(self.contribution_margin, 4),
            "roas": _rounded(self.roas, 4),
            "status": self.status,
            "generated_at": self.generated_at,
        }
