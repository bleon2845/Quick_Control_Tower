"""Tests for YTD compliance history helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_compliance_history import (
    build_ytd_executed_table_with_growth,
    ytd_executed_growth_table_for_display,
)


def test_build_ytd_executed_table_with_growth() -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL"],
            "Jan 2026": [100.0],
            "Feb 2026": [150.0],
            "Mar 2026": [120.0],
        }
    )
    table = build_ytd_executed_table_with_growth(ytd)
    assert table.loc[0, "Feb 2026 Δ%"] == 50.0
    assert table.loc[0, "Mar 2026 Δ%"] == -20.0
    assert table.loc[0, "Acum. Δ%"] == 20.0

    display = ytd_executed_growth_table_for_display(table)
    assert display.loc[0, "Feb 2026 Δ%"] == "+50.0%"
