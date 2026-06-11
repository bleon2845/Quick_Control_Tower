"""Agregación Primus → ``primus_analytics`` por Mode, Current Status y Columna resumen."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_analytics_persist import bulk_execute_records
from services.finance_db import ensure_finance_registers_schema
from services.finance_primus_parser import (
    COL_COLUMNA_RESUMEN,
    COL_CURRENT_STATUS,
    COL_MODE,
    build_primus_analytics_summary,
)

_INSERT_PRIMUS_ANALYTICS_SQL = text(
    """
    INSERT INTO primus_analytics (
        mode, current_status, columna_resumen, billto_amount, row_count, updated_at
    )
    VALUES (
        :mode, :current_status, :columna_resumen, :billto_amount, :row_count, now()
    )
    """
)


def ensure_primus_analytics_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "034_primus_analytics.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _analytics_records_from_summary(summary: pd.DataFrame) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for _, row in summary.iterrows():
        records.append(
            {
                "mode": str(row[COL_MODE]),
                "current_status": str(row[COL_CURRENT_STATUS]),
                "columna_resumen": str(row[COL_COLUMNA_RESUMEN]),
                "billto_amount": float(row["billto_amount"] or 0),
                "row_count": int(row["row_count"] or 0),
            }
        )
    return records


def refresh_primus_analytics(
    primus_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
    batch_size: int = 500,
) -> int:
    """Reemplaza ``primus_analytics`` con el resumen del snapshot Primus cargado."""
    db = eng or engine
    ensure_primus_analytics_schema(db)

    summary = build_primus_analytics_summary(primus_df)
    records = _analytics_records_from_summary(summary)

    with db.begin() as conn:
        conn.execute(text("TRUNCATE TABLE primus_analytics"))
        if records:
            bulk_execute_records(
                conn,
                _INSERT_PRIMUS_ANALYTICS_SQL,
                records,
                batch_size=batch_size,
            )
    return len(records)


def load_primus_analytics_dataframe(*, eng: Engine | None = None) -> pd.DataFrame:
    """Lee el resumen persistido en ``primus_analytics``."""
    db = eng or engine
    ensure_primus_analytics_schema(db)
    sql = text(
        """
        SELECT mode, current_status, columna_resumen, billto_amount, row_count, updated_at
        FROM primus_analytics
        ORDER BY mode, current_status, columna_resumen
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    if not rows:
        return pd.DataFrame(
            columns=[
                COL_MODE,
                COL_CURRENT_STATUS,
                COL_COLUMNA_RESUMEN,
                "billto_amount",
                "row_count",
                "updated_at",
            ]
        )
    return pd.DataFrame([dict(row) for row in rows])


_PRIMUS_ANALYTICS_DISPLAY_NAMES: dict[str, str] = {
    "mode": "Mode",
    "current_status": "Current Status",
    "columna_resumen": "Columna resumen",
    "billto_amount": "BillTo Amount",
    "row_count": "Row Count",
    "updated_at": "Updated At",
}


def primus_analytics_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas de ``primus_analytics`` para la UI."""
    if df is None or df.empty:
        return df
    display = df.copy()
    rename = {
        old: new
        for old, new in _PRIMUS_ANALYTICS_DISPLAY_NAMES.items()
        if old in display.columns
    }
    if rename:
        display = display.rename(columns=rename)
    return display
