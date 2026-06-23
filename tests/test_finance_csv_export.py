"""Tests for finance CSV export formatting."""

from __future__ import annotations

import pandas as pd

from utils.formatters import finance_table_for_csv_export


def test_finance_table_for_csv_export_parses_locale_amounts() -> None:
    df = pd.DataFrame(
        {
            "BDM": ["Alice"],
            "Jan 2026": ["$ 14.251"],
            "Feb 2026 Δ%": ["+50,0%"],
            "Total": [14251.0],
        }
    )
    exported = finance_table_for_csv_export(df)
    assert exported.loc[0, "Jan 2026"] == 14251.0
    assert exported.loc[0, "Feb 2026 Δ%"] == 50.0
    assert exported.loc[0, "Total"] == 14251.0

    csv_text = exported.to_csv(index=False)
    assert "14.251" not in csv_text.splitlines()[1]
    assert "14251" in csv_text
