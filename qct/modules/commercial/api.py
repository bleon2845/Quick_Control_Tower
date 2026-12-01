"""Puerta pública de las reglas de commercial."""

from __future__ import annotations

from typing import Sequence

from qct.modules.commercial.application.dto import ProbabilityStatus
from qct.modules.commercial.domain.compliance import (
    REP_TARGET,
    TEAM_TARGET,
    avg_rep_compliance_pct,
    avg_rep_compliance_series,
    team_compliance_pct,
    team_compliance_series,
)
from qct.modules.commercial.domain.pipeline_total import pipeline_chart_total
from qct.modules.commercial.domain.probability import (
    normalize_probability_column,
    probability_status,
    probability_status_column,
)
from qct.modules.commercial.domain.won import annual_won_pct, deals_won_pct, won_pct, won_pct_series

__all__ = [
    "ProbabilityStatus",
    "REP_TARGET",
    "TEAM_TARGET",
    "annual_won_pct",
    "avg_rep_compliance_pct",
    "avg_rep_compliance_series",
    "deals_created_rates",
    "deals_won_pct",
    "monthly_owner_rates",
    "normalize_probability_column",
    "pipeline_chart_total",
    "probability_status",
    "probability_status_column",
    "team_compliance_pct",
    "team_compliance_series",
    "won_pct",
    "won_pct_series",
]


def deals_created_rates(
    total_deals: Sequence[float],
    won_deals: Sequence[float],
    owner_counts: Sequence[Sequence[float]],
    *,
    team_target: float | None = TEAM_TARGET,
    rep_target: float | None = REP_TARGET,
) -> dict[str, list[float | None]]:
    """Los dos cumplimientos y el % Won. `compliancePct` sigue siendo el del equipo."""
    team = team_compliance_series(total_deals, target=team_target)
    return {
        "compliancePct": team,
        "teamCompliancePct": team,
        "avgRepCompliancePct": avg_rep_compliance_series(
            owner_counts,
            periods=len(total_deals),
            target=rep_target,
        ),
        "wonPct": won_pct_series(won_deals, total_deals),
    }


def monthly_owner_rates(
    created: Sequence[float],
    closed: Sequence[float],
) -> dict[str, object]:
    """`wonPct` es el mes. `conversionPct` y `annualWonPct` son el año."""
    annual = annual_won_pct(closed, created)
    return {
        "wonPct": won_pct_series(closed, created),
        "annualWonPct": annual,
        "conversionPct": annual,
    }
