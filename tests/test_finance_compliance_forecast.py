"""Tests de cierre proyectado y festivos en BD."""

from __future__ import annotations

import pandas as pd

from services.finance_business_days import compute_month_business_metrics
from services.finance_services_summary import (
    COL_CLOSING_FORECAST,
    COL_COMPLIANCE_FORECAST,
    COL_TOTAL_ACUM,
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


def test_remaining_work_days_property(monkeypatch) -> None:
    monkeypatch.setattr("services.finance_business_days._holiday_set", lambda: set())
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
    ftl = summary.loc[summary["BL"] == "FTL"].iloc[0]
    assert ftl[COL_CLOSING_FORECAST] == 100.0 / 8.0 * 10.0 + 100.0


def test_bl_closing_forecast_by_bl_excludes_total_row() -> None:
    closing, compliance_pct = bl_closing_forecast_by_bl(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
    )
    assert "TOTAL" not in closing
    assert closing["LTL"] > 0
    assert compliance_pct["LTL"] == closing["LTL"] / 1000.0 * 100.0


def test_drayage_closing_forecast_equals_accumulated() -> None:
    from services.finance_services_summary import (
        COL_CLOSING_PLUS_DEALS,
        COL_COMPL_PLUS_DEALS,
        COL_PROSP_90,
    )

    matrix = pd.DataFrame.from_dict(
        {
            "DRAYAGE": {
                "BUDGET": 1000.0,
                "FACTURADO": 200.0,
                "APROBADO NO FACTURADO": 100.0,
                "FINALIZADO NO APROBADO": 50.0,
                "EN EJECUCIÓN": 50.0,
                "TOTAL ACUMULADO": 400.0,
                "PROMEDIO DIA": 0.0,
            },
            "LTL": {
                "BUDGET": 1000.0,
                "FACTURADO": 200.0,
                "APROBADO NO FACTURADO": 100.0,
                "FINALIZADO NO APROBADO": 0.0,
                "EN EJECUCIÓN": 50.0,
                "TOTAL ACUMULADO": 350.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=20,
        cutoff_days=8,
        year=2026,
        month=12,
        prosp_90_by_bl={"DRAYAGE": 80.0, "LTL": 100.0},
    )
    drayage = summary.loc[summary["BL"] == "DRAYAGE"].iloc[0]
    assert drayage[COL_TOTAL_ACUM] == 400.0
    assert drayage[COL_CLOSING_FORECAST] == 400.0
    assert drayage[COL_COMPLIANCE_FORECAST] == 400.0 / 1000.0
    assert drayage[COL_PROSP_90] == 80.0
    assert drayage[COL_CLOSING_PLUS_DEALS] == 480.0
    assert drayage[COL_COMPL_PLUS_DEALS] == 480.0 / 1000.0
    ltl = summary.loc[summary["BL"] == "LTL"].iloc[0]
    assert ltl[COL_CLOSING_FORECAST] == 350.0 / 8.0 * 12.0 + 350.0


def test_drayage_november_still_uses_pace() -> None:
    matrix = pd.DataFrame.from_dict(
        {
            "DRAYAGE": {
                "BUDGET": 1000.0,
                "FACTURADO": 200.0,
                "APROBADO NO FACTURADO": 100.0,
                "FINALIZADO NO APROBADO": 50.0,
                "EN EJECUCIÓN": 50.0,
                "TOTAL ACUMULADO": 400.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=20,
        cutoff_days=8,
        year=2026,
        month=11,
    )
    drayage = summary.loc[summary["BL"] == "DRAYAGE"].iloc[0]
    assert drayage[COL_CLOSING_FORECAST] == 400.0 / 8.0 * 12.0 + 400.0


def test_closed_month_drayage_matches_invoiced() -> None:
    from services.finance_services_summary import COL_CLOSING_PLUS_DEALS, COL_PROSP_90

    matrix = pd.DataFrame.from_dict(
        {
            "DRAYAGE": {
                "BUDGET": 1000.0,
                "FACTURADO": 200.0,
                "APROBADO NO FACTURADO": 100.0,
                "FINALIZADO NO APROBADO": 50.0,
                "EN EJECUCIÓN": 50.0,
                "TOTAL ACUMULADO": 400.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=20,
        cutoff_days=8,
        month_closed=True,
        prosp_90_by_bl={"DRAYAGE": 80.0},
    )
    drayage = summary.loc[summary["BL"] == "DRAYAGE"].iloc[0]
    assert drayage["IN_PROGRESS"] == 0.0
    assert drayage[COL_TOTAL_ACUM] == 200.0
    assert drayage[COL_CLOSING_FORECAST] == 200.0
    assert drayage[COL_PROSP_90] == 0.0
    assert drayage[COL_CLOSING_PLUS_DEALS] == 200.0


def test_wh_quick_in_progress_is_budget_minus_invoiced() -> None:
    matrix = pd.DataFrame.from_dict(
        {
            "WH QUICK": {
                "BUDGET": 1000.0,
                "FACTURADO": 400.0,
                "APROBADO NO FACTURADO": 50.0,
                "FINALIZADO NO APROBADO": 25.0,
                "EN EJECUCIÓN": 75.0,
                "TOTAL ACUMULADO": 550.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=20,
        cutoff_days=10,
    )
    wh = summary.loc[summary["BL"] == "WH QUICK"].iloc[0]
    assert wh["IN_PROGRESS"] == 600.0
    assert wh[COL_TOTAL_ACUM] == 1000.0
    assert wh[COL_CLOSING_FORECAST] == 400.0 + 600.0


def test_wh_quick_in_progress_not_negative_when_invoiced_exceeds_budget() -> None:
    matrix = pd.DataFrame.from_dict(
        {
            "WH QUICK": {
                "BUDGET": 220_000.0,
                "FACTURADO": 232_874.0,
                "APROBADO NO FACTURADO": 0.0,
                "FINALIZADO NO APROBADO": 0.0,
                "EN EJECUCIÓN": 0.0,
                "TOTAL ACUMULADO": 232_874.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=22,
        cutoff_days=22,
    )
    wh = summary.loc[summary["BL"] == "WH QUICK"].iloc[0]
    assert wh["IN_PROGRESS"] == 0.0
    assert wh[COL_TOTAL_ACUM] == 232_874.0
    assert wh[COL_CLOSING_FORECAST] == 232_874.0
    total = summary.loc[summary["BL"] == "TOTAL"].iloc[0]
    assert total["IN_PROGRESS"] == 0.0


def test_bl_compliance_forecast_totals() -> None:
    totals = bl_compliance_forecast_totals(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
    )
    assert totals["total_executed"] == 450.0
    assert totals["closing_forecast"] > 0
    assert totals["compliance_forecast_pct"] > 0


def test_closed_month_zeros_in_progress_and_matches_invoiced() -> None:
    summary = build_bl_compliance_summary(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
        month_closed=True,
    )
    ltl = summary.loc[summary["BL"] == "LTL"].iloc[0]
    assert ltl["IN_PROGRESS"] == 0.0
    assert ltl[COL_TOTAL_ACUM] == 200.0
    assert ltl[COL_CLOSING_FORECAST] == 200.0
    total = summary.loc[summary["BL"] == "TOTAL"].iloc[0]
    assert total["IN_PROGRESS"] == 0.0
    assert total[COL_TOTAL_ACUM] == 300.0
    assert total[COL_CLOSING_FORECAST] == 300.0


def test_closed_month_wh_quick_does_not_keep_remaining_budget() -> None:
    matrix = pd.DataFrame.from_dict(
        {
            "WH QUICK": {
                "BUDGET": 1000.0,
                "FACTURADO": 400.0,
                "APROBADO NO FACTURADO": 50.0,
                "FINALIZADO NO APROBADO": 25.0,
                "EN EJECUCIÓN": 75.0,
                "TOTAL ACUMULADO": 550.0,
                "PROMEDIO DIA": 0.0,
            },
        },
        orient="index",
    )
    summary = build_bl_compliance_summary(
        matrix,
        work_days=20,
        cutoff_days=10,
        month_closed=True,
    )
    wh = summary.loc[summary["BL"] == "WH QUICK"].iloc[0]
    assert wh["IN_PROGRESS"] == 0.0
    assert wh[COL_TOTAL_ACUM] == 400.0
    assert wh[COL_CLOSING_FORECAST] == 400.0


def test_prosp_90_adds_closing_plus_deals_and_compliance() -> None:
    from services.finance_services_summary import (
        COL_CLOSING_PLUS_DEALS,
        COL_COMPL_PLUS_DEALS,
        COL_PROSP_90,
    )

    summary = build_bl_compliance_summary(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
        prosp_90_by_bl={"LTL": 100.0, "FTL": 50.0},
    )
    ltl = summary.loc[summary["BL"] == "LTL"].iloc[0]
    assert ltl[COL_PROSP_90] == 100.0
    assert ltl[COL_CLOSING_PLUS_DEALS] == ltl[COL_CLOSING_FORECAST] + 100.0
    assert ltl[COL_COMPL_PLUS_DEALS] == ltl[COL_CLOSING_PLUS_DEALS] / 1000.0
    total = summary.loc[summary["BL"] == "TOTAL"].iloc[0]
    assert total[COL_PROSP_90] == 150.0
    assert total[COL_CLOSING_PLUS_DEALS] == total[COL_CLOSING_FORECAST] + 150.0


def test_closed_month_zeros_prosp_90() -> None:
    from services.finance_services_summary import COL_CLOSING_PLUS_DEALS, COL_PROSP_90

    summary = build_bl_compliance_summary(
        _sample_matrix(),
        work_days=20,
        cutoff_days=8,
        month_closed=True,
        prosp_90_by_bl={"LTL": 100.0},
    )
    ltl = summary.loc[summary["BL"] == "LTL"].iloc[0]
    assert ltl[COL_PROSP_90] == 0.0
    assert ltl[COL_CLOSING_PLUS_DEALS] == ltl[COL_CLOSING_FORECAST]


def test_us_holidays_excludes_columbus_day_2026() -> None:
    from services.constants.outbound_constants import US_HOLIDAYS

    assert "10/12/2026" not in US_HOLIDAYS


def test_october_2026_has_22_weekdays_as_business_days() -> None:
    from services.finance_business_days import business_days_in_month

    days = business_days_in_month(2026, 10, holidays=set())
    assert len(days) == 22
    assert pd.Timestamp("2026-10-12") in days
