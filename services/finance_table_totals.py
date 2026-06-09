"""Filas y columnas TOTAL para tablas financieras."""

from __future__ import annotations

import pandas as pd


def _numeric_cell(value: object) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def append_row_and_column_totals(
    df: pd.DataFrame,
    *,
    label_column: str,
    sum_columns: list[str],
    row_total_column: str = "Total",
    row_total_columns: dict[str, list[str]] | None = None,
    total_row_label: str = "TOTAL",
    non_summable_fill: object = None,
) -> pd.DataFrame:
    """Añade columna(s) de total por fila y fila TOTAL al pie."""
    if df.empty or not sum_columns:
        return df

    working = df.copy()
    sum_cols = [c for c in sum_columns if c in working.columns]
    if not sum_cols:
        return working

    row_total_specs: dict[str, list[str]]
    if row_total_columns is not None:
        row_total_specs = {
            name: [c for c in cols if c in working.columns]
            for name, cols in row_total_columns.items()
        }
        row_total_specs = {k: v for k, v in row_total_specs.items() if v}
    else:
        row_total_specs = {row_total_column: sum_cols}

    row_total_values: dict[str, list[float]] = {}
    for name, cols in row_total_specs.items():
        totals: list[float] = []
        for _, row in working.iterrows():
            totals.append(sum(_numeric_cell(row[col]) for col in cols))
        working[name] = totals
        row_total_values[name] = totals

    total_row: dict[str, object] = {label_column: total_row_label}
    row_total_names = set(row_total_specs)
    for col in working.columns:
        if col == label_column:
            continue
        if col in row_total_names:
            total_row[col] = sum(row_total_values[col])
        elif col in sum_cols:
            total_row[col] = sum(_numeric_cell(v) for v in working[col])
        else:
            total_row[col] = non_summable_fill

    base_cols = [c for c in working.columns if c not in row_total_names]
    ordered = base_cols + list(row_total_specs.keys())
    working = working[ordered]
    return pd.concat(
        [working, pd.DataFrame([total_row], columns=ordered)],
        ignore_index=True,
    )


def commercial_ytd_summable_columns(columns: list[str], *, label_column: str) -> list[str]:
    """Columnas de monto mensual (excluye Δ% y Avg Growth %)."""
    return [
        col
        for col in columns
        if col != label_column
        and not str(col).endswith("Δ%")
        and col != "Avg Growth %"
    ]


def newcustomer_summable_columns(columns: list[str], *, label_column: str) -> list[str]:
    """Columnas numéricas de la tabla de clientes nuevos (sin promedios)."""
    return [
        col
        for col in columns
        if col != label_column
        and not str(col).startswith("Avg Monthly")
    ]


def newcustomer_monthly_columns(columns: list[str], *, kind: str) -> list[str]:
    """Columnas mensuales Count o Amount (excluye Accum y promedios)."""
    suffix = f" {kind}"
    return [
        col
        for col in columns
        if str(col).endswith(suffix)
        and not str(col).startswith("Avg Monthly")
        and not str(col).startswith("Accum")
    ]
