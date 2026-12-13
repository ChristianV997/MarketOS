"""Margin thresholds and the margin-adjusted ROAS ratio.

Owned by backend.economics (FIN-003). The ratio is arithmetic on percentages
only, and the thresholds decide the profitable / breakeven / loss verdicts
reported by the kernel-backed margin rows. backend.validation.margin_calculator
re-exports both names, so existing imports keep working.
"""
from __future__ import annotations

import os

# Verdict thresholds on net margin percentage (env-tunable per deployment).
PROFITABLE_PCT = float(os.getenv("MARGIN_PROFITABLE_PCT", "15.0"))
BREAKEVEN_PCT = float(os.getenv("MARGIN_BREAKEVEN_PCT", "5.0"))


def geo_margin_adjusted_roas(platform_roas: float, geo_margin_pct: float, base_margin_pct: float = PROFITABLE_PCT) -> float:
    """Scale raw ad-platform ROAS by how the geo's net margin compares to
    the baseline profitable-margin threshold.

    A pure ratio: ``platform_roas * (geo_margin_pct / base_margin_pct)``,
    clipped to non-negative. When ``geo_margin_pct`` matches the baseline
    threshold exactly, this is a no-op; a geo with materially thinner
    margin (COD-heavy, high-duty) pulls the effective ROAS down even if
    the raw platform-reported ROAS looks identical to a cleaner geo's.
    """
    if base_margin_pct <= 0:
        return max(0.0, platform_roas)
    frac = geo_margin_pct / base_margin_pct
    return max(0.0, platform_roas * frac)
