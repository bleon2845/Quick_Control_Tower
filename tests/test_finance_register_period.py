"""Filtro de registro consolidado por mes de análisis."""

from __future__ import annotations

import pandas as pd

from services.finance_register_income import filter_register_for_period


def test_filter_register_for_period() -> None:
    df = pd.DataFrame(
        {
            "Date": ["2026-01-15", "2026-02-10"],
            "Amount": [100, 200],
        }
    )
    filtered = filter_register_for_period(df, year=2026, month=1)
    assert len(filtered) == 1
    assert float(filtered.iloc[0]["Amount"]) == 100
