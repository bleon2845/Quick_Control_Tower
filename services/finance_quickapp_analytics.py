"""Agregación QuickApp → ``quickapp_analytics`` (mes de Analysis, filas Budget Compliance)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from datetime import date, datetime

from services.database import engine
from services.finance_analytics_persist import bulk_execute_records
from services.finance_services_summary import filter_quickapp_for_analysis_period

COL_SERVICES_LINES_NAME = "services_lines_name"
COL_TIPO_SERVICIO = "tipo_servicio"
COL_ESTADO = "estado"
COL_INVOICING_STATUS = "invoicing_status"

_INSERT_QUICKAPP_ANALYTICS_SQL = text(
    """
    INSERT INTO quickapp_analytics (
        analysis_year,
        analysis_month,
        services_lines_name,
        tipo_servicio,
        estado,
        invoicing_status,
        precio_total,
        row_count,
        updated_at
    )
    VALUES (
        :analysis_year,
        :analysis_month,
        :services_lines_name,
        :tipo_servicio,
        :estado,
        :invoicing_status,
        :precio_total,
        :row_count,
        now()
    )
    """
)


def ensure_quickapp_analytics_schema(eng: Engine | None = None) -> None:
    """Crea o migra ``quickapp_analytics`` al esquema con periodo de Analysis."""
    db = eng or engine
    with db.connect() as conn:
        has_period = conn.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'quickapp_analytics'
                  AND column_name = 'analysis_year'
                LIMIT 1
                """
            )
        ).first()
    if has_period is not None:
        return

    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "040_quickapp_analytics_analysis_period.sql"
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


def build_quickapp_analytics_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Resumen agregado por services_lines_name, Tipo de Servicio, Estado e
    Invoicing status con suma de Precio Total (solo filas incluidas en BC).
    """
    columns = [
        COL_SERVICES_LINES_NAME,
        COL_TIPO_SERVICIO,
        COL_ESTADO,
        COL_INVOICING_STATUS,
        "precio_total",
        "row_count",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    working = df.copy()
    working[COL_SERVICES_LINES_NAME] = working["services_lines_name"].astype(str).str.strip()
    working[COL_TIPO_SERVICIO] = working["Tipo de Servicio"].astype(str).str.strip()
    working[COL_ESTADO] = working["Estado"].astype(str).str.strip()
    working[COL_INVOICING_STATUS] = working["Invoicing status"].astype(str).str.strip()
    working["precio_total"] = pd.to_numeric(working["Precio Total"], errors="coerce")
    working = working[working["precio_total"].notna()].copy()
    if working.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        working.groupby(
            [COL_SERVICES_LINES_NAME, COL_TIPO_SERVICIO, COL_ESTADO, COL_INVOICING_STATUS],
            dropna=False,
        )
        .agg(precio_total=("precio_total", "sum"), row_count=("precio_total", "count"))
        .reset_index()
    )
    return grouped[columns]


def _analytics_records_from_summary(
    summary: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for _, row in summary.iterrows():
        records.append(
            {
                "analysis_year": int(year),
                "analysis_month": int(month),
                "services_lines_name": str(row[COL_SERVICES_LINES_NAME]),
                "tipo_servicio": str(row[COL_TIPO_SERVICIO]),
                "estado": str(row[COL_ESTADO]),
                "invoicing_status": str(row[COL_INVOICING_STATUS]),
                "precio_total": float(row["precio_total"] or 0),
                "row_count": int(row["row_count"] or 0),
            }
        )
    return records


def refresh_quickapp_analytics_for_period(
    used_in_matrix: pd.DataFrame,
    *,
    year: int,
    month: int,
    as_of: date | datetime | None = None,
    eng: Engine | None = None,
    batch_size: int = 500,
) -> int:
    """Reemplaza ``quickapp_analytics`` del mes/año (hasta ayer respecto a Analysis)."""
    db = eng or engine
    ensure_quickapp_analytics_schema(db)

    filtered = filter_quickapp_for_analysis_period(
        used_in_matrix,
        year=year,
        month=month,
        as_of=as_of,
    )
    summary = build_quickapp_analytics_summary(filtered)
    records = _analytics_records_from_summary(summary, year=year, month=month)

    with db.begin() as conn:
        conn.execute(
            text(
                """
                DELETE FROM quickapp_analytics
                WHERE analysis_year = :year AND analysis_month = :month
                """
            ),
            {"year": year, "month": month},
        )
        if records:
            bulk_execute_records(
                conn,
                _INSERT_QUICKAPP_ANALYTICS_SQL,
                records,
                batch_size=batch_size,
            )
    return len(records)


def load_quickapp_analytics_dataframe(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Lee el resumen persistido en ``quickapp_analytics`` para el periodo de Analysis."""
    db = eng or engine
    ensure_quickapp_analytics_schema(db)
    sql = text(
        """
        SELECT
            services_lines_name,
            tipo_servicio,
            estado,
            invoicing_status,
            precio_total,
            row_count,
            updated_at
        FROM quickapp_analytics
        WHERE analysis_year = :year AND analysis_month = :month
        ORDER BY services_lines_name, tipo_servicio, estado, invoicing_status
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql, {"year": year, "month": month}).mappings().all()
    if not rows:
        return pd.DataFrame(
            columns=[
                COL_SERVICES_LINES_NAME,
                COL_TIPO_SERVICIO,
                COL_ESTADO,
                COL_INVOICING_STATUS,
                "precio_total",
                "row_count",
                "updated_at",
            ]
        )
    return pd.DataFrame([dict(row) for row in rows])


_QUICKAPP_ANALYTICS_DISPLAY_NAMES: dict[str, str] = {
    "services_lines_name": "Services Line Name",
    "tipo_servicio": "Tipo de Servicio",
    "estado": "Estado",
    "invoicing_status": "Invoicing Status",
    "precio_total": "Precio Total",
    "row_count": "Row Count",
    "updated_at": "Updated At",
}


def quickapp_analytics_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas de ``quickapp_analytics`` para la UI."""
    if df is None or df.empty:
        return df
    display = df.copy()
    rename = {
        old: new
        for old, new in _QUICKAPP_ANALYTICS_DISPLAY_NAMES.items()
        if old in display.columns
    }
    if rename:
        display = display.rename(columns=rename)
    return display
