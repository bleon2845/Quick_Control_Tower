"""Tests for Month-over-Month open-month Invoiced / In Progress / Total columns."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_FTL, BL_LTL, BL_TRANSFER
from services.finance_business_line import BUSINESS_LINE_TRANSFER
from services.finance_customer_summary import build_customer_summary_pivot_df
from services.finance_mom_customers import (
    overlay_open_month_on_mom_pivot,
    primus_in_progress_by_customer,
    quickapp_in_progress_by_customer,
)
from services.finance_primus_parser import COL_BILLTO_AMOUNT, COL_CURRENT_STATUS, COL_MODE
from services.finance_services_summary import LINE_INTERSTATE


def _invoiced_source() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Alice",
                "business_line": BUSINESS_LINE_TRANSFER,
                "year": 2026,
                "month": 8,
                "amount": 1000.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Alice",
                "business_line": BUSINESS_LINE_TRANSFER,
                "year": 2026,
                "month": 9,
                "amount": 400.0,
            },
        ]
    )


def test_open_month_splits_into_invoiced_in_progress_total() -> None:
    pivot = build_customer_summary_pivot_df(_invoiced_source())
    in_progress = pd.DataFrame(
        [{"name_customer": "Acme", "business_line": BL_TRANSFER, "amount": 150.0}]
    )
    overlay = overlay_open_month_on_mom_pivot(
        pivot,
        in_progress,
        year=2026,
        month=9,
    )
    assert "Sep 2026" not in overlay.columns
    assert "Sep 2026 Invoiced" in overlay.columns
    assert "Sep 2026 In Progress" in overlay.columns
    assert "Sep 2026 Total" in overlay.columns
    assert "Aug 2026" in overlay.columns
    row = overlay.iloc[0]
    assert float(row["Sep 2026 Invoiced"]) == 400.0
    assert float(row["Sep 2026 In Progress"]) == 150.0
    assert float(row["Sep 2026 Total"]) == 550.0
    assert float(row["Total"]) == 1550.0


def test_close_month_moves_open_columns_to_next_month() -> None:
    pivot = build_customer_summary_pivot_df(_invoiced_source())
    closed = overlay_open_month_on_mom_pivot(pivot, pd.DataFrame(), year=2026, month=10)
    assert "Sep 2026" in closed.columns
    assert "Sep 2026 Invoiced" not in closed.columns
    assert "Oct 2026 Invoiced" in closed.columns
    assert "Oct 2026 In Progress" in closed.columns
    assert "Oct 2026 Total" in closed.columns
    assert float(closed.iloc[0]["Sep 2026"]) == 400.0
    assert float(closed.iloc[0]["Oct 2026 Invoiced"]) == 0.0
    assert float(closed.iloc[0]["Oct 2026 In Progress"]) == 0.0


def test_in_progress_only_customer_adds_row() -> None:
    pivot = build_customer_summary_pivot_df(_invoiced_source())
    in_progress = pd.DataFrame(
        [{"name_customer": "Beta", "business_line": BL_LTL, "amount": 80.0}]
    )
    overlay = overlay_open_month_on_mom_pivot(
        pivot,
        in_progress,
        year=2026,
        month=9,
        bdm_lookup={"BETA": "Bob"},
        assigned_lookup={"BETA": "Bob"},
    )
    beta = overlay[overlay["Name Customer"] == "Beta"]
    assert len(beta) == 1
    assert str(beta.iloc[0]["BDM"]) == "Bob"
    assert float(beta.iloc[0]["Sep 2026 Invoiced"]) == 0.0
    assert float(beta.iloc[0]["Sep 2026 In Progress"]) == 80.0
    assert float(beta.iloc[0]["Sep 2026 Total"]) == 80.0


def test_wh_quick_in_progress_is_not_applied_per_customer() -> None:
    pivot = build_customer_summary_pivot_df(_invoiced_source())
    in_progress = pd.DataFrame(
        [{"name_customer": "Acme", "business_line": "WH QUICK", "amount": 999.0}]
    )
    overlay = overlay_open_month_on_mom_pivot(pivot, in_progress, year=2026, month=9)
    assert float(overlay.iloc[0]["Sep 2026 In Progress"]) == 0.0


def test_primus_in_progress_groups_third_party_and_mode() -> None:
    primus = pd.DataFrame(
        [
            {
                COL_MODE: "LTL",
                COL_CURRENT_STATUS: "DISPATCHED",
                COL_BILLTO_AMOUNT: "100.00",
                "Third Party": "Acme",
            },
            {
                COL_MODE: "FULL TRUCKLOAD",
                COL_CURRENT_STATUS: "READY TO INVOICE",
                COL_BILLTO_AMOUNT: "250.00",
                "Third Party": "Acme",
            },
            {
                COL_MODE: "LTL",
                COL_CURRENT_STATUS: "INVOICED",
                COL_BILLTO_AMOUNT: "999.00",
                "Third Party": "Acme",
            },
        ]
    )
    grouped = primus_in_progress_by_customer(primus)
    by_bl = {
        str(row["business_line"]): float(row["amount"])
        for row in grouped.to_dict(orient="records")
    }
    assert by_bl[BL_LTL] == 100.0
    assert by_bl[BL_FTL] == 250.0


def test_quickapp_in_progress_groups_empresa_and_bl() -> None:
    quickapp = pd.DataFrame(
        [
            {
                "Empresa": "Acme",
                "services_lines_name": LINE_INTERSTATE,
                "Tipo de Servicio": "LTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 60.0,
            },
            {
                "Empresa": "Acme",
                "services_lines_name": LINE_INTERSTATE,
                "Tipo de Servicio": "FTL",
                "Estado": "ASIGNADO",
                "Invoicing status": "Pending approval",
                "Precio Total": 40.0,
            },
        ]
    )
    grouped = quickapp_in_progress_by_customer(quickapp)
    by_bl = {
        str(row["business_line"]): float(row["amount"])
        for row in grouped.to_dict(orient="records")
    }
    assert by_bl[BL_LTL] == 60.0
    assert by_bl[BL_FTL] == 40.0
