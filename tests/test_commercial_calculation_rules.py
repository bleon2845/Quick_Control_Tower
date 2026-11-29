"""Reglas de commercial movidas al módulo. Datos inventados, sin base de datos."""

from __future__ import annotations

import pandas as pd
import pytest

from api.app.services.commercial.cache_keys import COMMERCIAL_PAYLOAD_VERSION, response_cache_key
from api.app.services.commercial.charts_service import _serialize_deals_created
from qct.modules.commercial.api import (
    REP_TARGET,
    TEAM_TARGET,
    avg_rep_compliance_pct,
    deals_created_rates,
    deals_won_pct,
    monthly_owner_rates,
    normalize_probability_column,
    pipeline_chart_total,
    probability_status,
    probability_status_column,
    team_compliance_pct,
    won_pct,
)
from services.commercial_kpi_matrix import build_monthly_gestion_by_owner, probability_as_percent_series


def test_com_01_team_and_average_rep_are_different_indicators() -> None:
    assert avg_rep_compliance_pct([10, 20], target=REP_TARGET) == 75.0
    assert avg_rep_compliance_pct([0, 20], target=20) == 50.0
    assert team_compliance_pct(30, target=TEAM_TARGET) == 37.5
    rates = deals_created_rates([30], [0], [[10], [20]])
    assert rates["teamCompliancePct"] == [37.5]
    assert rates["compliancePct"] == rates["teamCompliancePct"]
    assert rates["avgRepCompliancePct"] == [75.0]


def test_com_02_won_pct_uses_counts() -> None:
    assert won_pct(4, 10) == 40.0
    assert won_pct(4, 0) == 0.0
    assert deals_created_rates([10], [4], [[10]])["wonPct"] == [40.0]


def test_com_03_monthly_won_pct_is_not_the_annual_average() -> None:
    rates = monthly_owner_rates([10, 10], [0, 10])
    assert rates["wonPct"] == [0.0, 100.0]
    assert rates["annualWonPct"] == 50.0
    assert rates["conversionPct"] == 50.0


def test_com_04_deals_won_pct() -> None:
    assert deals_won_pct(3, 10) == 30.0
    assert deals_won_pct(3, 0) == 0.0


def test_com_05_chart_total_includes_lost_and_is_empty_without_the_field() -> None:
    official_total = 0 + 0 + 100
    assert pipeline_chart_total(official_total) == 100
    assert pipeline_chart_total(None) is None
    assert pipeline_chart_total(float("nan")) is None


def test_com_06_probability_scale_is_decided_per_column() -> None:
    assert normalize_probability_column([1, 50, 90]) == [1.0, 50.0, 90.0]
    assert probability_status_column([1, 50, 90]) == [None, "low", "high"]
    assert probability_status(1) is None
    assert normalize_probability_column([0.74, 0.75, 0.9]) == pytest.approx([74.0, 75.0, 90.0])
    assert probability_status_column([0.74, 0.75, 0.9]) == ["low", "mid", "high"]
    assert normalize_probability_column([0, 1]) == [0.0, 100.0]
    assert normalize_probability_column([]) == []
    assert normalize_probability_column([float("nan"), None]) == [None, None]
    assert probability_as_percent_series(None).empty
    assert probability_as_percent_series(pd.Series(dtype=float)).empty
    blank = probability_as_percent_series(pd.Series([float("nan"), None]))
    assert blank.isna().all()
    kept = probability_as_percent_series(pd.Series([1, 50, 90]))
    assert list(kept) == [1.0, 50.0, 90.0]


def test_com_07_missing_target_stays_empty() -> None:
    assert TEAM_TARGET == 80
    assert REP_TARGET == 20
    assert team_compliance_pct(30, target=None) is None
    assert avg_rep_compliance_pct([10, 20], target=None) is None


def test_contract_keeps_the_fields_the_screen_already_reads() -> None:
    empty = _serialize_deals_created(pd.DataFrame(), "M")
    for key in (
        "periods",
        "totalDeals",
        "wonDeals",
        "target",
        "targetPerOwner",
        "compliancePct",
        "wonPct",
        "series",
        "teamCompliancePct",
        "avgRepCompliancePct",
    ):
        assert key in empty
    assert empty["target"] == TEAM_TARGET
    assert empty["targetPerOwner"] == REP_TARGET
    monthly = build_monthly_gestion_by_owner(
        pd.DataFrame(),
        year="2026",
        month="Todos",
        day="Todos",
    )
    for key in ("periods", "periodLabels", "targetPerOwner", "owners"):
        assert key in monthly
    assert monthly["targetPerOwner"] == REP_TARGET
    key = response_cache_key("charts", "abc", "token")
    assert COMMERCIAL_PAYLOAD_VERSION in key
    assert key.startswith("commercial:")
