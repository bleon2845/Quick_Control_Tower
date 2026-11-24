"""Tests de merge y conversión para quickbooks_customer_bl_analytics."""

from __future__ import annotations

import pandas as pd

from services.finance_customer_analysis import COL_BDM, COL_NAME_CUSTOMER
from services.finance_quickbooks_customer_bl_analytics import (
    customer_bl_summary_to_long,
    merge_analysis_month_into_customer_bl_analytics,
)
from services.finance_register_income import COL_BUSINESS_LINE


def test_customer_bl_summary_to_long_skips_total_row() -> None:
    summary = pd.DataFrame(
        {
            COL_NAME_CUSTOMER: ["ACME", "TOTAL"],
            COL_BDM: ["Alice", ""],
            COL_BUSINESS_LINE: ["FTL", ""],
            "Jun 2026": [1000.0, 1000.0],
        }
    )
    long_df = customer_bl_summary_to_long(summary, year=2026, month=6)
    assert len(long_df) == 1
    assert long_df.iloc[0]["business_line"] == "FTL"


def test_merge_bl_analysis_upserts_selected_month_only(monkeypatch) -> None:
    deleted: list[tuple[int, int]] = []
    upserted: list[list[dict]] = []

    class FakeConn:
        def execute(self, stmt, params=None):
            sql = str(stmt)
            if "DELETE" in sql and params and not isinstance(params, list):
                deleted.append((params["year"], params["month"]))
            elif "INSERT" in sql and isinstance(params, list):
                upserted.append(params)

    class FakeBegin:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *args):
            return False

    class FakeEngine:
        def begin(self):
            return FakeBegin()

    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.ensure_customer_bl_analytics_populated",
        lambda *, eng=None: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.ensure_quickbooks_customer_bl_analytics_schema",
        lambda eng=None: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.engine",
        FakeEngine(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.attach_assigned_bdm_to_records",
        lambda records, eng=None: records,
    )

    file_summary = pd.DataFrame(
        {
            COL_NAME_CUSTOMER: ["New Client"],
            COL_BDM: ["B3"],
            COL_BUSINESS_LINE: ["Drayage"],
            "Jun 2026": [900.0],
        }
    )
    merge_analysis_month_into_customer_bl_analytics(
        year=2026,
        month=6,
        file_summary=file_summary,
    )

    assert deleted == [(2026, 6)]
    assert upserted[0][0]["business_line"] == "Drayage"
