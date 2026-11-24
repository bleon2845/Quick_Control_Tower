"""Tests de merge y conversión para quickbooks_customer_analytics."""

from __future__ import annotations

import pandas as pd

from services.finance_customer_analysis import COL_BDM, COL_NAME_CUSTOMER
from services.finance_quickbooks_customer_analytics import (
    append_customer_pivot_totals,
    customer_summary_to_long,
    merge_analysis_month_into_customer_analytics,
)


def test_customer_summary_to_long_skips_total_row() -> None:
    summary = pd.DataFrame(
        {
            COL_NAME_CUSTOMER: ["ACME", "TOTAL"],
            COL_BDM: ["Alice", ""],
            "Jun 2026": [1000.0, 1000.0],
        }
    )
    long_df = customer_summary_to_long(summary, year=2026, month=6)
    assert len(long_df) == 1
    assert long_df.iloc[0]["name_customer"] == "ACME"
    assert float(long_df.iloc[0]["amount"]) == 1000.0


def test_merge_analysis_upserts_selected_month_only(monkeypatch) -> None:
    deleted: list[tuple[int, int]] = []
    upserted: list[list[dict]] = []

    class FakeConn:
        def execute(self, stmt, params=None):
            sql = str(stmt)
            if "DELETE" in sql and params:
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
        "services.finance_quickbooks_customer_analytics.ensure_customer_analytics_populated",
        lambda *, eng=None: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.ensure_quickbooks_customer_analytics_schema",
        lambda eng=None: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.engine",
        FakeEngine(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.attach_assigned_bdm_to_records",
        lambda records, eng=None: records,
    )

    file_summary = pd.DataFrame(
        {
            COL_NAME_CUSTOMER: ["New Client"],
            COL_BDM: ["B3"],
            "Jun 2026": [900.0],
        }
    )
    count = merge_analysis_month_into_customer_analytics(
        year=2026,
        month=6,
        file_summary=file_summary,
    )

    assert count == 1
    assert deleted == [(2026, 6)]
    assert upserted[0][0]["name_customer"] == "New Client"
    assert float(upserted[0][0]["amount"]) == 900.0


def test_append_customer_pivot_totals() -> None:
    pivot = pd.DataFrame(
        {
            COL_NAME_CUSTOMER: ["ACME"],
            COL_BDM: ["Alice"],
            "Jan 2026": [100.0],
            "Feb 2026": [50.0],
        }
    )
    out = append_customer_pivot_totals(pivot)
    total = out[out[COL_NAME_CUSTOMER] == "TOTAL"].iloc[0]
    assert float(total["Jan 2026"]) == 100.0
    assert float(total["Feb 2026"]) == 50.0
