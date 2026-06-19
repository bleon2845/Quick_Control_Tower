"""Tests for new customer YTD growth table."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_commercial_ytd import COL_COMMERCIAL
from services.finance_quickbooks_newcustomer_summary import (
    build_newcustomer_ytd_table_with_growth,
    newcustomer_ytd_table_for_display,
)


def test_build_newcustomer_ytd_table_with_growth() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice"],
            "Jan 2026": [100.0],
            "Feb 2026": [150.0],
            "Mar 2026": [120.0],
        }
    )
    table = build_newcustomer_ytd_table_with_growth(ytd)
    assert table.loc[0, "Feb 2026 Δ%"] == 50.0
    assert table.loc[0, "Mar 2026"] == 120.0
    assert "Mar 2026 Δ%" not in table.columns

    display = newcustomer_ytd_table_for_display(table)
    assert display.loc[0, "Feb 2026 Δ%"] == "+50.0%"
    assert str(display.loc[0, "Jan 2026"]).startswith("$ ")
