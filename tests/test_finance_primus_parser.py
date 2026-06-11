"""Tests del parser Primus: filtros Mode=LTL y clasificación de columna resumen."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_primus_parser import (
    COL_APROBADO,
    COL_COLUMNA_RESUMEN,
    COL_EN_EJECUCION,
    build_primus_analytics_summary,
    build_primus_validation_detail,
    summarize_primus_for_income_matrix,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "BOL#": ["B-1", "B-2", "B-3", "B-4", "B-5", "B-6"],
            "Mode": ["LTL", "LTL", "FTL", "LTL", "LTL", "LTL"],
            "BillTo Amount": ["100", "200", "999", "50", "75", "25"],
            "Current Status": [
                "READY TO INVOICE",
                "DISPATCHED",
                "READY TO INVOICE",
                "INVOICED",
                "CANCELED BY CARRIER",
                "ready to invoice",
            ],
        }
    )


def test_summarize_primus_only_counts_ltl_and_excludes_status() -> None:
    aprobado, en_ejecucion = summarize_primus_for_income_matrix(_sample_df())
    assert aprobado == 125.0
    assert en_ejecucion == 200.0


def test_build_primus_validation_detail_adds_columna_resumen() -> None:
    detail = build_primus_validation_detail(_sample_df())
    assert COL_COLUMNA_RESUMEN in detail.columns
    assert set(detail["Mode"].unique()) == {"LTL"}
    assert detail.loc[detail["BOL#"] == "B-1", COL_COLUMNA_RESUMEN].iloc[0] == COL_APROBADO
    assert detail.loc[detail["BOL#"] == "B-2", COL_COLUMNA_RESUMEN].iloc[0] == COL_EN_EJECUCION
    assert "B-3" not in detail["BOL#"].values
    assert "B-4" not in detail["BOL#"].values
    assert "B-5" not in detail["BOL#"].values


def test_build_primus_analytics_summary_groups_all_modes() -> None:
    summary = build_primus_analytics_summary(_sample_df())
    assert not summary.empty
    ltl_ready = summary[
        (summary["Mode"] == "LTL") & (summary["Current Status"] == "READY TO INVOICE")
    ]
    assert float(ltl_ready["billto_amount"].sum()) == 125.0
    ftl_ready = summary[
        (summary["Mode"] == "FTL") & (summary["Current Status"] == "READY TO INVOICE")
    ]
    assert float(ftl_ready["billto_amount"].iloc[0]) == 999.0
    assert COL_COLUMNA_RESUMEN in summary.columns


def test_summarize_primus_requires_mode_column() -> None:
    df = pd.DataFrame(
        {
            "BOL#": ["B-1"],
            "BillTo Amount": ["100"],
            "Current Status": ["READY TO INVOICE"],
        }
    )
    with pytest.raises(ValueError, match="Mode"):
        summarize_primus_for_income_matrix(df)
