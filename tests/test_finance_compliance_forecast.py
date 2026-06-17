"""Tests de cierre proyectado y festivos en BD."""

from __future__ import annotations

import pandas as pd

from services.finance_business_days import compute_month_business_metrics
from services.finance_services_summary import (
    COL_CLOSING_FORECAST,
    COL_COMPLIANCE_FORECAST,
    bl_closing_forecast_by_bl,
    bl_compliance_forecast_totals,
    build_bl_compliance_summary,
)


def _sample_matrix() -> pd.DataFrame:
    rows = {
        "LTL": {
            "BUDGET": 1000.0,
            "FACTURADO": 200.0,
            "APROBADO NO FACTURADO": 100.0,
            "FINALIZADO NO APROBADO": 0.0,
            "EN EJECUCIÓN": 50.0,
            "TOTAL ACUMULADO": 350.0,
            "% CUMPLIMIENTO": 0.35,
            "PROMEDIO DIA": 0.0,
        },
        "FTL": {
            "BUDGET": 500.0,
            "FACTURADO": 100.0,
            "APROBADO NO FACTURADO": 0.0,
            "FINALIZADO NO APROBADO": 0.0,
            "EN EJECUCIÓN": 0.0,
            "TOTAL ACUMULADO": 100.0,
            "% CUMPLIMIENTO": 0.20,
            "PROMEDIO DIA": 0.0,
        },
    }
    return pd.DataFrame.from_dict(rows, orient="index")


def test_remaining_work_days_property() -> None:
    metrics = compute_month_business_metrics(2026, 3, as_of=pd.Timestamp("2026-03-10"))
    assert metrics.remaining_work_days == metrics.work_days - metrics.cutoff_days


def test_build_bl_compliance_summary_includes_forecast_and_total() -> None:
    summary = build_bl_compliance_summary(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
    )
    assert "TOTAL" in summary["BL"].values
    ltl = summary.loc[summary["BL"] == "LTL"].iloc[0]
    assert ltl[COL_CLOSING_FORECAST] == 350.0 / 8.0 * 12.0 + 350.0
    assert ltl[COL_COMPLIANCE_FORECAST] == ltl[COL_CLOSING_FORECAST] / 1000.0


def test_bl_closing_forecast_by_bl_excludes_total_row() -> None:
    closing, compliance_pct = bl_closing_forecast_by_bl(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
    )
    assert "TOTAL" not in closing
    assert closing["LTL"] > 0
    assert compliance_pct["LTL"] == closing["LTL"] / 1000.0 * 100.0


def test_bl_compliance_forecast_totals() -> None:
    totals = bl_compliance_forecast_totals(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
    )
    assert totals["total_executed"] == 450.0
    assert totals["closing_forecast"] > 0
    assert totals["compliance_forecast_pct"] > 0
