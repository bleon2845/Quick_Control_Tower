"""Participación por BDM (New customers by commercial)."""

from __future__ import annotations

import pandas as pd

from sqlalchemy.engine import Engine

from services.finance_quickbooks_commercial_ytd import COL_COMMERCIAL

_COLOR_POS = "#4ade80"
_COLOR_NEUTRAL = "#FDD402"
_COLOR_NEG = "#ff5c5c"


def newcustomer_monthly_amount_columns(table: pd.DataFrame) -> list[str]:
    """Montos mensuales YTD (incluye mes de Analysis; excluye Avg/Accum)."""
    return [
        col
        for col in table.columns
        if str(col).endswith(" Amount")
        and not str(col).startswith("Avg")
        and not str(col).startswith("Accum")
    ]


def newcustomer_bdm_card_metrics(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Métricas por BDM: venta nueva acumulada, clientes nuevos y promedio mensual."""
    from services.finance_quickbooks_newcustomer_by_bdm import (
        load_newcustomer_by_bdm_long,
    )
    from services.finance_quickbooks_newcustomer_summary import (
        load_newcustomer_summary_long,
    )
    from services.finance_quickbooks_commercial_ytd import is_valid_commercial_bdm

    long_df = load_newcustomer_summary_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ].copy()
    filtered = filtered[filtered["bdm"].map(is_valid_commercial_bdm)]
    if filtered.empty:
        return pd.DataFrame()

    detail_df = load_newcustomer_by_bdm_long(eng=eng)
    detail_filtered = detail_df[
        (detail_df["year"] == int(year)) & (detail_df["month"] <= int(through_month))
    ].copy()
    detail_filtered = detail_filtered[
        detail_filtered["bdm"].map(is_valid_commercial_bdm)
    ]
    distinct_counts = (
        detail_filtered.groupby("bdm", dropna=False)["name_customer"]
        .nunique()
        if not detail_filtered.empty
        else pd.Series(dtype=int)
    )

    grouped = (
        filtered.groupby("bdm", dropna=False)
        .agg(accum_amount=("amount", "sum"))
        .reset_index()
    )
    grouped["accum_count"] = grouped["bdm"].map(
        lambda bdm: int(distinct_counts.get(bdm, 0))
    )
    months = max(int(through_month), 1)
    grouped["avg_monthly_amount"] = grouped["accum_amount"] / months
    grouped = grouped.rename(columns={"bdm": COL_COMMERCIAL})
    grouped["participation_pct"] = (
        grouped["accum_amount"] / float(grouped["accum_amount"].sum()) * 100.0
        if float(grouped["accum_amount"].sum()) > 0
        else 0.0
    )
    return grouped.set_index(COL_COMMERCIAL).sort_values(
        "participation_pct",
        ascending=False,
    )


def newcustomer_bdm_participation_metrics(
    table: pd.DataFrame,
    *,
    through_month: int,
) -> pd.DataFrame:
    """Métricas por BDM: % participación, total YTD y promedio mensual."""
    if table.empty or COL_COMMERCIAL not in table.columns:
        return pd.DataFrame()

    amount_cols = newcustomer_monthly_amount_columns(table)
    if not amount_cols:
        return pd.DataFrame()

    numeric = table.copy()
    for col in amount_cols:
        numeric[col] = pd.to_numeric(numeric[col], errors="coerce").fillna(0)

    totals = numeric.set_index(COL_COMMERCIAL)[amount_cols].sum(axis=1)
    grand_total = float(totals.sum())
    months = max(int(through_month), 1)

    if grand_total <= 0:
        participation = pd.Series(0.0, index=totals.index)
    else:
        participation = totals / grand_total * 100.0

    metrics = pd.DataFrame(
        {
            "participation_pct": participation,
            "total_amount": totals,
            "avg_monthly": totals / months,
        }
    )
    return metrics.sort_values("participation_pct", ascending=False)


def newcustomer_bdm_participation_pct(table: pd.DataFrame) -> pd.Series:
    """% de participación en el monto total YTD por BDM."""
    metrics = newcustomer_bdm_participation_metrics(table, through_month=1)
    if metrics.empty:
        return pd.Series(dtype=float)
    return metrics["participation_pct"]


def card_ranking_colors(values: pd.Series) -> dict[str, str]:
    """Verde solo al mayor, rojo solo al menor, el resto amarillo."""
    if values.empty:
        return {}

    labels = [str(label) for label in values.index]
    if len(labels) == 1:
        return {labels[0]: _COLOR_NEUTRAL}

    numeric = pd.to_numeric(values, errors="coerce").fillna(0.0)
    if numeric.nunique() <= 1:
        return {label: _COLOR_NEUTRAL for label in labels}

    max_label = str(numeric.idxmax())
    min_label = str(numeric.idxmin())
    colors = {label: _COLOR_NEUTRAL for label in labels}
    colors[max_label] = _COLOR_POS
    if max_label != min_label:
        colors[min_label] = _COLOR_NEG
    return colors
