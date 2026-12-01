"""Reglas de transporte y del resumen de cotizaciones. Sin base de datos."""

from __future__ import annotations

from datetime import date

from qct.modules.finance.api import closed_month_trend, is_growth_column
from qct.modules.quotes.api import annotate_month_summary, share_pct
from qct.shared.growth import is_growth_column as shared_growth_column
from qct.modules.transport.api import (
    gp_status,
    growth_status_rows,
    mode_revenue,
    month_over_month_extras,
    month_total,
    monthly_trend,
    ratio,
    share_status,
    variation_status,
)
from qct.modules.transport.domain.thresholds import gp_status as domain_gp_status
from qct.modules.transport.domain.thresholds import share_status as domain_share_status


def test_tra_01_month_total_and_variation() -> None:
    assert month_total([40, 60]) == 100
    assert ratio(100, 80) == 0.25
    assert ratio(100, 0) is None
    assert ratio(100, None) is None


def test_tra_04_current_month_does_not_change_the_slope() -> None:
    today = date(2026, 3, 15)
    closed = monthly_trend([10.0, 20.0], [(2026, 1), (2026, 2)], today=today)
    with_open = monthly_trend([10.0, 20.0, 999.0], [(2026, 1), (2026, 2), (2026, 3)], today=today)
    assert with_open[:2] == closed
    assert monthly_trend([8.0], [(2026, 10)], today=today) == [None]
    assert closed_month_trend([10.0, 20.0, 999.0], [(2026, 1), (2026, 2), (2026, 3)], today=today) == with_open


def test_tra_05_mode_sum() -> None:
    lines = {"LTL": [100], "FTL": [40]}
    assert mode_revenue(lines) == [140]
    assert mode_revenue(lines, mode="LTL") == [100]
    assert lines == {"LTL": [100], "FTL": [40]}


def test_tra_06_share_one_decimal() -> None:
    assert share_pct(2, 8) == 25.0


def test_tra_07_funnel_keeps_cancelled_apart() -> None:
    summary = annotate_month_summary(
        {
            "total": 10,
            "total_sale": 0,
            "open": 4,
            "by_service": [],
            "by_preparer": [],
            "by_status": [
                {"key": "Won", "count": 3},
                {"key": "Lost", "count": 2},
                {"key": "Cancelled", "count": 1},
                {"key": "Quoted", "count": 4},
            ],
        }
    )
    funnel = summary["funnel"]
    assert funnel["responded"] == 5
    assert funnel["open"] == 4
    assert funnel["cancelled"] == 1


def test_tra_08_zero_variation_is_neutral() -> None:
    assert variation_status(0) == "neutral"
    assert variation_status(0.25) == "positive"
    assert variation_status(-0.25) == "negative"


def test_transport_grid_growth_status_uses_the_number() -> None:
    rows = [
        {"Line": "LTL", "Δ%": "+3%"},
        {"Line": "FTL", "Δ%": "−2%"},
        {"Line": "ALL", "Δ%": "0%"},
    ]
    before = [dict(row) for row in rows]
    status = growth_status_rows(
        ["Line", "Δ%"],
        rows,
        numeric_rows=[{"Line": "LTL", "Δ%": 3}, {"Line": "FTL", "Δ%": -2}, {"Line": "ALL", "Δ%": 0}],
    )
    assert status == [
        {"Δ%": "positive"},
        {"Δ%": "negative"},
        {"Δ%": "neutral"},
    ]
    assert rows == before
    assert is_growth_column is shared_growth_column


def test_contract_keeps_existing_fields() -> None:
    lines = {
        "LTL": {"revenue": [80, 40], "services": [1, 1], "gp": [None, None]},
        "FTL": {"revenue": [0, 60], "services": [0, 1], "gp": [None, None]},
    }
    extras = month_over_month_extras(lines)
    assert lines["LTL"]["revenue"] == [80, 40]
    assert extras["totals"]["revenue"] == [80.0, 100.0]
    assert extras["variations"]["revenue"][1] == 0.25
    assert mode_revenue({"LTL": [100], "FTL": [40]}, mode=None) == [140]

    original = {
        "total": 8,
        "total_sale": 80,
        "open": 5,
        "by_service": [{"key": "LTL", "count": 2, "sale": 20}],
        "by_preparer": [{"key": "a@example.com", "count": 2}],
        "by_status": [{"key": "Quoted", "count": 8}],
    }
    annotated = annotate_month_summary(original)
    assert annotated["total"] == 8
    assert annotated["open"] == 5
    assert annotated["by_service"][0]["count"] == 2
    assert annotated["by_service"][0]["sale"] == 20
    assert "pct" not in original["by_service"][0]


def test_tra_02_share_bands_on_the_panel_scale() -> None:
    assert domain_share_status(0.09) == "negative"
    assert domain_share_status(0.10) == "neutral"
    assert domain_share_status(0.25) == "positive"
    assert domain_share_status(None) is None


def test_tra_03_gp_needs_cost_and_the_env_moves_the_threshold(monkeypatch) -> None:
    assert domain_gp_status(0.149, has_cost=True) == "negative"
    assert domain_gp_status(0.15, has_cost=True) == "positive"
    assert domain_gp_status(0.15, has_cost=False) is None
    assert domain_gp_status(None, has_cost=True) is None
    monkeypatch.setenv("QCT_TRANSPORT_GP_HEALTHY_PCT", "0.20")
    assert gp_status(0.15, has_cost=True) == "negative"
    assert gp_status(0.20, has_cost=True) == "positive"
    assert share_status(0.25) == "positive"
