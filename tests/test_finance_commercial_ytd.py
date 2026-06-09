"""Tests for commercial YTD display and growth helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    build_commercial_ytd_table_with_growth,
    commercial_ytd_totals_by_bdm,
    filter_valid_commercial_ytd,
    is_valid_commercial_bdm,
)


def test_is_valid_commercial_bdm_excludes_renta_and_descartar() -> None:
    assert not is_valid_commercial_bdm("Renta")
    assert not is_valid_commercial_bdm("Descartar")
    assert is_valid_commercial_bdm("Mauricio Castro")
    assert not is_valid_commercial_bdm("")
    assert not is_valid_commercial_bdm("N/A")


def test_filter_valid_commercial_ytd_drops_excluded_names() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice", "N/A", "Renta", "Descartar"],
            "Jan 2026": [100.0, 50.0, 20.0, 10.0],
        }
    )
    filtered = filter_valid_commercial_ytd(ytd)
    assert list(filtered[COL_COMMERCIAL]) == ["Alice"]


def test_commercial_ytd_totals_by_bdm_sums_months() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice", "Bob"],
            "Jan 2026": [100.0, 50.0],
            "Feb 2026": [200.0, 25.0],
        }
    )
    totals = commercial_ytd_totals_by_bdm(ytd)
    assert totals["Alice"] == 300.0
    assert totals["Bob"] == 75.0


def test_build_commercial_ytd_table_with_growth() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice"],
            "Jan 2026": [100.0],
            "Feb 2026": [150.0],
            "Mar 2026": [120.0],
        }
    )
    table = build_commercial_ytd_table_with_growth(ytd)
    assert table.loc[0, "Feb 2026 Δ%"] == 50.0
    assert table.loc[0, "Avg Growth %"] == 50.0
    assert table.loc[0, "Mar 2026"] == 120.0
    assert "Mar 2026 Δ%" not in table.columns
    assert "Acum. Δ%" not in table.columns
