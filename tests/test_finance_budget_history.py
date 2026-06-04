"""Tests de historial BUDGET + Invoiced + % EXECUTION."""

from __future__ import annotations

import pandas as pd

from services.finance_budget import (
    BUDGET_COLUMN_SUFFIX,
    EXECUTION_COLUMN_SUFFIX,
    INVOICED_COLUMN_SUFFIX,
    append_budget_pivot_totals,
    merge_budget_and_facturado_history,
)


def test_merge_budget_and_invoiced_interleaves_columns() -> None:
    budget = pd.DataFrame(
        {
            "BL": ["INGRESO TRANSFER"],
            f"Jan 2026{BUDGET_COLUMN_SUFFIX}": [1000.0],
        }
    )
    invoiced = pd.DataFrame(
        {
            "BL": ["INGRESO TRANSFER"],
            f"Jan 2026{INVOICED_COLUMN_SUFFIX}": [500.0],
        }
    )
    merged = merge_budget_and_facturado_history(budget, invoiced)
    assert list(merged.columns) == [
        "BL",
        f"Jan 2026{BUDGET_COLUMN_SUFFIX}",
        f"Jan 2026{INVOICED_COLUMN_SUFFIX}",
        f"Jan 2026{EXECUTION_COLUMN_SUFFIX}",
    ]
    assert float(merged.iloc[0][f"Jan 2026{EXECUTION_COLUMN_SUFFIX}"]) == 50.0


def test_append_totals_execution() -> None:
    frame = pd.DataFrame(
        {
            "BL": ["INGRESO TRANSFER"],
            f"Jan 2026{BUDGET_COLUMN_SUFFIX}": [200.0],
            f"Jan 2026{INVOICED_COLUMN_SUFFIX}": [100.0],
            f"Jan 2026{EXECUTION_COLUMN_SUFFIX}": [50.0],
        }
    )
    out = append_budget_pivot_totals(frame)
    total_row = out[out["BL"] == "TOTAL"].iloc[0]
    assert float(total_row["TOTAL Budget"]) == 200.0
    assert float(total_row["TOTAL Invoiced"]) == 100.0
    assert float(total_row["TOTAL % Execution"]) == 50.0
