"""Tests del parser Primus: filtros Mode=LTL y clasificación de columna resumen."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_bl_lines import BL_FTL, BL_LTL
from services.finance_primus_parser import (
    COL_APROBADO,
    COL_COLUMNA_RESUMEN,
    COL_EN_EJECUCION,
    build_primus_analytics_summary,
    build_primus_validation_detail,
    summarize_primus_for_income_matrix,
    summarize_primus_ftl_for_income_matrix,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "BOL#": ["B-1", "B-2", "B-3", "B-4", "B-5", "B-6", "B-7", "B-8"],
            "Mode": [
                "LTL",
                "LTL",
                "FULL TRUCKLOAD",
                "LTL",
                "LTL",
                "LTL",
                "FULL TRUCKLOAD",
                "full truckload",
            ],
            "BillTo Amount": ["100", "200", "999", "50", "75", "25", "300", "150"],
            "Current Status": [
                "READY TO INVOICE",
                "DISPATCHED",
                "READY TO INVOICE",
                "INVOICED",
                "CANCELED BY CARRIER",
                "ready to invoice",
                "DISPATCHED",
                "READY TO INVOICE",
            ],
        }
    )


def test_summarize_primus_only_counts_ltl_and_excludes_status() -> None:
    aprobado, en_ejecucion = summarize_primus_for_income_matrix(_sample_df())
    assert aprobado == 125.0
    assert en_ejecucion == 200.0


def test_summarize_primus_ftl_only_counts_full_truckload() -> None:
    aprobado, en_ejecucion = summarize_primus_ftl_for_income_matrix(_sample_df())
    assert aprobado == 1149.0
    assert en_ejecucion == 300.0


def test_build_primus_validation_detail_adds_columna_resumen() -> None:
    detail = build_primus_validation_detail(_sample_df())
    assert COL_COLUMNA_RESUMEN in detail.columns
    assert set(detail["Mode"].unique()) == {"LTL", "FULL TRUCKLOAD"}
    assert detail.loc[detail["BOL#"] == "B-1", COL_COLUMNA_RESUMEN].iloc[0] == COL_APROBADO
    assert detail.loc[detail["BOL#"] == "B-2", COL_COLUMNA_RESUMEN].iloc[0] == COL_EN_EJECUCION
    assert detail.loc[detail["BOL#"] == "B-1", "Fila resumen (BL)"].iloc[0] == BL_LTL
    assert detail.loc[detail["BOL#"] == "B-3", "Fila resumen (BL)"].iloc[0] == BL_FTL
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
        (summary["Mode"] == "FULL TRUCKLOAD")
        & (summary["Current Status"] == "READY TO INVOICE")
    ]
    assert float(ftl_ready["billto_amount"].sum()) == 1149.0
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


def test_summarize_primus_ftl_empty_amounts_returns_zero() -> None:
    """FTL sin montos válidos no debe lanzar float('') al sumar series vacías."""
    df = pd.DataFrame(
        {
            "BOL#": ["B-1"],
            "Mode": ["FULL TRUCKLOAD"],
            "BillTo Amount": [""],
            "Current Status": ["READY TO INVOICE"],
        }
    )
    aprobado, en_ejecucion = summarize_primus_ftl_for_income_matrix(df)
    assert aprobado == 0.0
    assert en_ejecucion == 0.0
