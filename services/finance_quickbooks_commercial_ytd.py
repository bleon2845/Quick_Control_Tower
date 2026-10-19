"""Resumen mensual por comercial (BDM) desde ``quickbooks`` → ``quickbooks_commercial_ytd``."""

from __future__ import annotations

import calendar
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_months,
    finance_db_operational_hint,
    quickbooks_income_transaction_filter_sql,
)
from services.finance_customer_analysis import COL_AMOUNT, COL_BDM
from services.finance_customer_quickbooks import (
    load_customer_assigned_bdm_lookup,
    load_customer_bdm_lookup,
    lookup_catalog_value,
)
from services.finance_db import ensure_finance_registers_schema
from services.finance_quickbooks_customer_analytics import _quickbooks_register_dataframe
from utils.formatters import format_number

_TABLE = "quickbooks_commercial_ytd"
COL_COMMERCIAL = "BDM"


def ensure_quickbooks_commercial_ytd_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "031_quickbooks_commercial_ytd.sql"
    )
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


_EXCLUDED_COMMERCIAL_NAMES = frozenset(
    {
        "renta",
        "descartar",
    }
)

_INVALID_COMMERCIAL_NAMES = frozenset(
    {
        "",
        "n/a",
        "na",
        "unknown",
        "sin asignar",
        "unassigned",
        "none",
        "null",
        "-",
        ".",
    }
)


def is_valid_commercial_bdm(name: object) -> bool:
    """Nombre de comercial válido para tarjetas, gráficas y tablas."""
    cleaned = str(name or "").strip()
    if not cleaned:
        return False
    key = cleaned.casefold()
    if key in _EXCLUDED_COMMERCIAL_NAMES:
        return False
    return key not in _INVALID_COMMERCIAL_NAMES


def filter_valid_commercial_ytd(ytd: pd.DataFrame) -> pd.DataFrame:
    if ytd.empty:
        return ytd
    mask = ytd[COL_COMMERCIAL].map(is_valid_commercial_bdm)
    return ytd.loc[mask].reset_index(drop=True)


def _month_value_columns(ytd: pd.DataFrame) -> list[str]:
    return [c for c in ytd.columns if c != COL_COMMERCIAL]


def _pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        if current == 0:
            return 0.0
        return None
    return (current - previous) / previous * 100.0


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:+.1f}%"


def commercial_ytd_mom_pct_by_bdm(
    ytd: pd.DataFrame,
    *,
    month_index: int,
) -> dict[str, float | None]:
    """Variación % mes a mes para la columna de mes en ``month_index`` (0-based)."""
    value_cols = _month_value_columns(ytd)
    if not value_cols or month_index <= 0 or month_index >= len(value_cols):
        return {}

    current_col = value_cols[month_index]
    previous_col = value_cols[month_index - 1]
    out: dict[str, float | None] = {}
    for _, row in ytd.iterrows():
        bdm = str(row[COL_COMMERCIAL])
        current = _numeric_cell(row.get(current_col))
        previous = _numeric_cell(row.get(previous_col))
        out[bdm] = _pct_change(current, previous)
    return out


def _average_growth_before_analysis(values: list[float]) -> float | None:
    """Promedio de Δ% MoM desde el 2.º mes hasta el mes anterior al de Analysis."""
    if len(values) < 2:
        return None
    pcts: list[float] = []
    for idx in range(1, len(values) - 1):
        pct = _pct_change(values[idx], values[idx - 1])
        if pct is not None:
            pcts.append(pct)
    if not pcts:
        return None
    return sum(pcts) / len(pcts)


def build_commercial_ytd_table_with_growth(ytd: pd.DataFrame) -> pd.DataFrame:
    """
    Tabla ancha con montos por mes, Δ% solo hasta el mes anterior al de Analysis,
    promedio de crecimiento histórico y monto del mes actual sin Δ%.
    """
    if ytd.empty:
        return pd.DataFrame()

    value_cols = _month_value_columns(ytd)
    if not value_cols:
        return pd.DataFrame()

    analysis_col = value_cols[-1]
    avg_col = "Avg Growth %"
    rows: list[dict[str, object]] = []

    for _, row in ytd.iterrows():
        out_row: dict[str, object] = {COL_COMMERCIAL: row[COL_COMMERCIAL]}
        values = [_numeric_cell(row.get(col)) for col in value_cols]

        for idx, col in enumerate(value_cols[:-1]):
            out_row[col] = values[idx]
            if idx > 0:
                out_row[f"{col} Δ%"] = _pct_change(values[idx], values[idx - 1])

        if len(values) > 1:
            out_row[avg_col] = _average_growth_before_analysis(values)
            out_row[analysis_col] = values[-1]
        else:
            out_row[value_cols[0]] = values[0]

        rows.append(out_row)

    result = pd.DataFrame(rows)
    ordered: list[str] = [COL_COMMERCIAL]
    for idx, col in enumerate(value_cols[:-1]):
        ordered.append(col)
        if idx > 0:
            ordered.append(f"{col} Δ%")
    if len(value_cols) > 1:
        ordered.extend([avg_col, analysis_col])
    return result[[c for c in ordered if c in result.columns]]


def _format_display_amount(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    if str(value).strip() == "—":
        return "—"
    return format_number(_numeric_cell(value), decimals=0)


def _format_display_pct(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    if str(value).strip() == "—":
        return "—"
    return _format_pct(_numeric_cell(value))


def commercial_ytd_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table

    display = table.copy()
    for col in display.columns:
        if col == COL_COMMERCIAL:
            continue
        if col.endswith("Δ%") or col == "Avg Growth %":
            display[col] = display[col].map(_format_display_pct)
        else:
            display[col] = display[col].map(_format_display_amount)
    return display


def commercial_ytd_long_for_grouped_chart(
    ytd: pd.DataFrame,
    *,
    year: int,
) -> pd.DataFrame:
    """Formato largo: Month (Jan…), BDM, Amount (numérico)."""
    if ytd.empty:
        return pd.DataFrame(columns=["Month", COL_COMMERCIAL, "Amount"])

    value_cols = _month_value_columns(ytd)
    rows: list[dict[str, object]] = []
    for month_idx, col in enumerate(value_cols, start=1):
        month_label = calendar.month_abbr[month_idx]
        for _, row in ytd.iterrows():
            rows.append(
                {
                    "Month": month_label,
                    "MonthOrder": month_idx,
                    COL_COMMERCIAL: str(row[COL_COMMERCIAL]),
                    "Amount": _numeric_cell(row.get(col)),
                }
            )
    return pd.DataFrame(rows)


def _numeric_cell(value: object) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _aggregate_bdm_records(
    register: pd.DataFrame,
    *,
    lookup: dict[str, str] | None = None,
    positive_only: bool = False,
) -> list[dict[str, object]]:
    if register.empty:
        return []

    from services.finance_business_line import COL_NAME_CUSTOMER

    bdm_lookup = lookup if lookup is not None else load_customer_bdm_lookup()
    working = register.copy()
    working[COL_BDM] = working[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(bdm_lookup, value)
    )
    working["_amount"] = pd.to_numeric(working.get(COL_AMOUNT), errors="coerce")
    working = working[working["_amount"].notna()].copy()
    if positive_only:
        working = working[working["_amount"] > 0].copy()
    working = working[working[COL_BDM].astype(str).str.strip() != ""]
    working["_date"] = pd.to_datetime(working["Date"], errors="coerce")
    working = working[working["_date"].notna()].copy()
    if working.empty:
        return []

    working["_year"] = working["_date"].dt.year.astype(int)
    working["_month"] = working["_date"].dt.month.astype(int)
    grouped = (
        working.groupby([COL_BDM, "_year", "_month"], dropna=False)["_amount"]
        .sum(min_count=1)
        .reset_index()
    )
    return [
        {
            "bdm": str(row[COL_BDM]).strip(),
            "year": int(row["_year"]),
            "month": int(row["_month"]),
            "amount": float(row["_amount"]),
        }
        for _, row in grouped.iterrows()
        if str(row[COL_BDM]).strip()
        and is_valid_commercial_bdm(str(row[COL_BDM]).strip())
    ]


def build_commercial_ytd_long_from_quickbooks(
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Agrega Amount por BDM, mes y año desde ``quickbooks``."""
    register = _quickbooks_register_dataframe(eng=eng)
    records = _aggregate_bdm_records(register)
    if not records:
        return pd.DataFrame(columns=["bdm", "year", "month", "amount"])
    return pd.DataFrame(records)


def save_commercial_ytd_long(
    long_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Reemplaza el contenido de ``quickbooks_commercial_ytd``."""
    db = eng or engine
    ensure_quickbooks_commercial_ytd_schema(db)

    upsert_sql = text(
        """
        INSERT INTO quickbooks_commercial_ytd (
            bdm, year, month, amount, updated_at
        )
        VALUES (
            :bdm, :year, :month, :amount, now()
        )
        ON CONFLICT (bdm, year, month)
        DO UPDATE SET
            amount = EXCLUDED.amount,
            updated_at = now()
        """
    )

    records: list[dict[str, object]] = []
    if long_df is not None and not long_df.empty:
        for _, row in long_df.iterrows():
            bdm = str(row.get("bdm") or "").strip()
            if not bdm:
                continue
            records.append(
                {
                    "bdm": bdm,
                    "year": int(row["year"]),
                    "month": int(row["month"]),
                    "amount": float(row.get("amount") or 0),
                }
            )

    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(conn, upsert_sql, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error

    return len(records)


def refresh_commercial_ytd_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    """Recalcula meses concretos en ``quickbooks_commercial_ytd`` desde ``quickbooks``."""
    periods = sorted({(int(y), int(m)) for y, m in affected_periods})
    if not periods:
        return 0

    db = eng or engine
    ensure_quickbooks_commercial_ytd_schema(db)
    upsert_sql = text(
        """
        INSERT INTO quickbooks_commercial_ytd (
            bdm, year, month, amount, updated_at
        )
        VALUES (
            :bdm, :year, :month, :amount, now()
        )
        ON CONFLICT (bdm, year, month)
        DO UPDATE SET
            amount = EXCLUDED.amount,
            updated_at = now()
        """
    )

    register = _quickbooks_register_dataframe(periods=periods, eng=eng)
    records = _aggregate_bdm_records(register)

    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, periods)
            bulk_upsert_records(conn, upsert_sql, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def load_commercial_ytd_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_quickbooks_commercial_ytd_schema(db)
    sql = text(
        """
        SELECT bdm, year, month, amount
        FROM quickbooks_commercial_ytd
        ORDER BY year, month, bdm
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(columns=["bdm", "year", "month", "amount"])

    if not rows:
        return pd.DataFrame(columns=["bdm", "year", "month", "amount"])

    return pd.DataFrame(
        [
            {
                "bdm": str(r["bdm"] or "").strip(),
                "year": int(r["year"]),
                "month": int(r["month"]),
                "amount": float(r["amount"] or 0),
            }
            for r in rows
        ]
    )


def build_commercial_ytd_by_bdm(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
    positive_only: bool = False,
) -> pd.DataFrame:
    """
    Matriz ancha: filas BDM, columnas mes (YTD hasta ``through_month``).
    Valores desde ``quickbooks_commercial_ytd``, o solo montos positivos del
    registro cuando ``positive_only`` (gráficas Commercial Performance YTD).
    """
    if positive_only:
        periods = [(int(year), month) for month in range(1, int(through_month) + 1)]
        register = _quickbooks_register_dataframe(periods=periods, eng=eng)
        records = _aggregate_bdm_records(register, positive_only=True)
        long_df = pd.DataFrame(records) if records else pd.DataFrame(
            columns=["bdm", "year", "month", "amount"]
        )
    else:
        long_df = load_commercial_ytd_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ]
    if filtered.empty:
        return pd.DataFrame()

    bdms = sorted(filtered["bdm"].astype(str).unique())
    columns: list[str] = []
    data: dict[str, list[float]] = {bdm: [] for bdm in bdms}

    for month in range(1, through_month + 1):
        label = _month_label(year, month)
        columns.append(label)
        month_slice = filtered[filtered["month"] == month]
        for bdm in bdms:
            bdm_rows = month_slice[month_slice["bdm"] == bdm]
            if bdm_rows.empty:
                data[bdm].append(0.0)
            else:
                data[bdm].append(float(bdm_rows["amount"].sum()))

    out = pd.DataFrame(data, index=columns).T
    out.index.name = COL_COMMERCIAL
    return filter_valid_commercial_ytd(out.reset_index())


def commercial_ytd_totals_by_bdm(ytd: pd.DataFrame) -> pd.Series:
    """Total acumulado YTD por comercial (numérico)."""
    if ytd.empty:
        return pd.Series(dtype=float)
    value_cols = [c for c in ytd.columns if c != COL_COMMERCIAL]
    if not value_cols:
        return pd.Series(dtype=float)
    totals = ytd.set_index(COL_COMMERCIAL)[value_cols].apply(
        lambda row: sum(_numeric_cell(v) for v in row),
        axis=1,
    )
    return totals.sort_values(ascending=False)


def commercial_bdm_card_metrics(
    ytd: pd.DataFrame,
    *,
    through_month: int,
) -> pd.DataFrame:
    """Métricas para tarjetas BDM: total YTD, prom. mensual y Avg Growth % histórico."""
    if ytd.empty:
        return pd.DataFrame()

    value_cols = _month_value_columns(ytd)
    if not value_cols:
        return pd.DataFrame()

    growth_table = build_commercial_ytd_table_with_growth(ytd)
    hist_months = max(0, int(through_month) - 1)
    rows: list[dict[str, object]] = []

    for _, row in ytd.iterrows():
        bdm = str(row[COL_COMMERCIAL])
        values = [_numeric_cell(row.get(col)) for col in value_cols]
        ytd_total = float(sum(values))
        accum_prev = (
            float(sum(values[:-1]))
            if len(values) > 1
            else float(values[0] if values else 0.0)
        )
        if hist_months > 0:
            avg_monthly = accum_prev / hist_months
        else:
            avg_monthly = ytd_total

        avg_growth: float | None = None
        if not growth_table.empty and "Avg Growth %" in growth_table.columns:
            match = growth_table.loc[growth_table[COL_COMMERCIAL] == bdm, "Avg Growth %"]
            if not match.empty:
                raw = match.iloc[0]
                if raw is not None and not (isinstance(raw, float) and pd.isna(raw)):
                    avg_growth = float(raw)

        rows.append(
            {
                COL_COMMERCIAL: bdm,
                "ytd_total": ytd_total,
                "avg_monthly": avg_monthly,
                "avg_growth_pct": avg_growth,
            }
        )

    metrics = pd.DataFrame(rows).set_index(COL_COMMERCIAL)
    grand_total = float(metrics["ytd_total"].sum())
    if grand_total > 0:
        metrics["participation_pct"] = metrics["ytd_total"] / grand_total * 100.0
    else:
        metrics["participation_pct"] = 0.0
    return metrics.sort_values("ytd_total", ascending=False)


def commercial_ytd_growth_alerts(
    ytd_numeric: pd.DataFrame,
    *,
    through_month: int,
    top_n: int = 3,
) -> tuple[list[str], list[str]]:
    """
    Devuelve (mayor crecimiento promedio mensual, mayor crecimiento vs mes anterior).
    """
    if ytd_numeric.empty or through_month < 1:
        return [], []

    value_cols = [c for c in ytd_numeric.columns if c != COL_COMMERCIAL]
    if not value_cols:
        return [], []

    avg_rows: list[tuple[str, float]] = []
    mom_rows: list[tuple[str, float]] = []

    for _, row in ytd_numeric.iterrows():
        bdm = str(row[COL_COMMERCIAL])
        values = [_numeric_cell(row.get(col)) for col in value_cols]
        deltas = [
            values[idx] - values[idx - 1]
            for idx in range(1, len(values))
            if values[idx - 1] > 0 or values[idx] > 0
        ]
        if deltas:
            avg_rows.append((bdm, sum(deltas) / len(deltas)))

        if len(values) >= 2:
            mom_delta = values[-1] - values[-2]
        else:
            mom_delta = values[-1] - values[0] if values else 0.0
        mom_rows.append((bdm, mom_delta))

    avg_rows.sort(key=lambda x: x[1], reverse=True)
    mom_rows.sort(key=lambda x: x[1], reverse=True)

    def _format_alerts(
        rows: list[tuple[str, float]],
        *,
        prefix: str,
    ) -> list[str]:
        lines: list[str] = []
        for bdm, delta in rows[:top_n]:
            if delta <= 0:
                continue
            lines.append(f"{prefix} **{bdm}**: +{format_number(delta, decimals=0)}")
        return lines

    avg_alerts = _format_alerts(
        avg_rows,
        prefix="Average monthly growth",
    )
    mom_alerts = _format_alerts(
        mom_rows,
        prefix="Vs previous month",
    )
    return avg_alerts, mom_alerts


NEGATIVE_INCOME_DISPLAY_COLUMNS: tuple[str, ...] = (
    "Date",
    "Transaction Type",
    "Num",
    "Name",
    "BDM",
    "ASSIGNED BDM",
    "Amount",
    "Business Line",
    "Entity",
    "Memo/Description",
)


def format_negative_income_transactions(raw: pd.DataFrame) -> pd.DataFrame:
    """Arma la tabla de revisión: ingresos con Amount < 0 y comercial del catálogo."""
    empty = pd.DataFrame(columns=list(NEGATIVE_INCOME_DISPLAY_COLUMNS) + ["highlightNegativeAmount"])
    if raw is None or raw.empty:
        return empty

    from services.finance_business_line import COL_NAME_CUSTOMER, assign_name_customer

    working = assign_name_customer(raw.copy())
    working["_amount"] = pd.to_numeric(working.get("Amount"), errors="coerce")
    working = working[working["_amount"].notna() & (working["_amount"] < 0)].copy()
    if working.empty:
        return empty

    working["_date"] = pd.to_datetime(working.get("Date"), errors="coerce")
    working = working[working["_date"].notna()].copy()
    if working.empty:
        return empty

    bdm_lookup = load_customer_bdm_lookup()
    assigned_lookup = load_customer_assigned_bdm_lookup()
    working["BDM"] = working[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(bdm_lookup, value)
    )
    working["ASSIGNED BDM"] = working[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(assigned_lookup, value)
    )
    working = working.sort_values(["_date", "_amount"], ascending=[False, True])

    rows: list[dict[str, object]] = []
    for _, row in working.iterrows():
        rows.append(
            {
                "Date": row["_date"].date().isoformat(),
                "Transaction Type": str(row.get("Transaction Type") or "").strip(),
                "Num": str(row.get("Num") or "").strip(),
                "Name": str(row.get("Name") or "").strip(),
                "BDM": str(row.get("BDM") or "").strip(),
                "ASSIGNED BDM": str(row.get("ASSIGNED BDM") or "").strip(),
                "Amount": format_number(float(row["_amount"]), decimals=2),
                "Business Line": str(row.get("Business Line") or "").strip(),
                "Entity": str(row.get("Entity") or "").strip(),
                "Memo/Description": str(row.get("Memo/Description") or "").strip(),
                "highlightNegativeAmount": True,
            }
        )
    return pd.DataFrame(rows, columns=list(NEGATIVE_INCOME_DISPLAY_COLUMNS) + ["highlightNegativeAmount"])


def load_negative_income_transactions_for_display(
    *,
    year: int,
    through_month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Invoice / Credit Memo / Sales Receipt con Amount < 0, ene → mes de análisis."""
    db = eng or engine
    month_cap = max(1, min(int(through_month), 12))
    sql = text(
        f"""
        SELECT
            date,
            transaction_type,
            num,
            name,
            amount,
            business_line,
            entity,
            memo_description
        FROM quickbooks
        WHERE date IS NOT NULL
          AND amount < 0
          AND EXTRACT(YEAR FROM date)::int = :year
          AND EXTRACT(MONTH FROM date)::int <= :through_month
        {quickbooks_income_transaction_filter_sql()}
        ORDER BY date DESC, amount ASC
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(
                sql,
                {"year": int(year), "through_month": month_cap},
            ).mappings().all()
    except Exception:
        return format_negative_income_transactions(pd.DataFrame())

    if not rows:
        return format_negative_income_transactions(pd.DataFrame())

    raw = pd.DataFrame(
        [
            {
                "Date": row.get("date"),
                "Transaction Type": row.get("transaction_type"),
                "Num": row.get("num"),
                "Name": row.get("name"),
                "Amount": row.get("amount"),
                "Business Line": row.get("business_line"),
                "Entity": row.get("entity"),
                "Memo/Description": row.get("memo_description"),
            }
            for row in rows
        ]
    )
    return format_negative_income_transactions(raw)
