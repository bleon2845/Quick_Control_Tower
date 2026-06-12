"""Clasificación QuickApp por servicio (ID) para el mes de Analysis."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from datetime import date, datetime

from services.database import engine
from services.finance_analytics_persist import bulk_execute_records
from services.finance_services_summary import filter_quickapp_for_analysis_period
from services.finance_services_summary import BUDGET_COMPLIANCE_DISPLAY_NAMES

COL_SERVICE_ID = "service_id"
COL_SERVICES_LINES_NAME = "services_lines_name"
COL_TIPO_SERVICIO = "tipo_servicio"
COL_ESTADO = "estado"
COL_INVOICING_STATUS = "invoicing_status"

_INSERT_SQL = text(
    """
    INSERT INTO quickapp_service_classification (
        analysis_year,
        analysis_month,
        service_id,
        fecha_solicitud,
        services_lines_name,
        tipo_servicio,
        estado,
        invoicing_status,
        precio_total,
        budget_compliance_bl,
        budget_compliance_column,
        included_in_budget_compliance,
        updated_at
    )
    VALUES (
        :analysis_year,
        :analysis_month,
        :service_id,
        :fecha_solicitud,
        :services_lines_name,
        :tipo_servicio,
        :estado,
        :invoicing_status,
        :precio_total,
        :budget_compliance_bl,
        :budget_compliance_column,
        :included_in_budget_compliance,
        now()
    )
    """
)


def ensure_quickapp_service_classification_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "041_quickapp_service_classification.sql"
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


def build_service_classification_records(
    annotated: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    if annotated is None or annotated.empty:
        return []

    records: list[dict[str, object]] = []
    for row in annotated.to_dict(orient="records"):
        service_id = str(row.get("service_id") or "").strip()
        if not service_id:
            continue
        precio = row.get("Precio Total")
        if precio is None or (isinstance(precio, float) and pd.isna(precio)):
            continue

        bl = row.get("Fila resumen (BL)")
        col = row.get("Columna resumen")
        included = bl is not None and col is not None and not pd.isna(bl) and not pd.isna(col)

        fecha = row.get("fecha_solicitud")
        if fecha is not None and not pd.isna(fecha):
            fecha_val = pd.to_datetime(fecha, errors="coerce")
            fecha_sql = fecha_val.to_pydatetime() if pd.notna(fecha_val) else None
        else:
            fecha_sql = None

        records.append(
            {
                "analysis_year": int(year),
                "analysis_month": int(month),
                "service_id": service_id,
                "fecha_solicitud": fecha_sql,
                "services_lines_name": str(row.get("services_lines_name") or "").strip(),
                "tipo_servicio": str(row.get("Tipo de Servicio") or "").strip(),
                "estado": str(row.get("Estado") or "").strip(),
                "invoicing_status": str(row.get("Invoicing status") or "").strip(),
                "precio_total": float(precio),
                "budget_compliance_bl": str(bl) if included else None,
                "budget_compliance_column": str(col) if included else None,
                "included_in_budget_compliance": bool(included),
            }
        )
    return records


def refresh_quickapp_service_classification_for_period(
    annotated: pd.DataFrame,
    *,
    year: int,
    month: int,
    as_of: date | datetime | None = None,
    eng: Engine | None = None,
    batch_size: int = 500,
) -> int:
    """Reemplaza clasificación del mes/año de Analysis (hasta ayer respecto a Analysis)."""
    db = eng or engine
    ensure_quickapp_service_classification_schema(db)
    filtered = filter_quickapp_for_analysis_period(
        annotated,
        year=year,
        month=month,
        as_of=as_of,
    )
    records = build_service_classification_records(filtered, year=year, month=month)

    with db.begin() as conn:
        conn.execute(
            text(
                """
                DELETE FROM quickapp_service_classification
                WHERE analysis_year = :year AND analysis_month = :month
                """
            ),
            {"year": year, "month": month},
        )
        if records:
            bulk_execute_records(conn, _INSERT_SQL, records, batch_size=batch_size)
    return len(records)


def load_quickapp_service_classification_dataframe(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    ensure_quickapp_service_classification_schema(db)
    sql = text(
        """
        SELECT
            service_id,
            fecha_solicitud,
            services_lines_name,
            tipo_servicio,
            estado,
            invoicing_status,
            precio_total,
            budget_compliance_bl,
            budget_compliance_column,
            included_in_budget_compliance,
            updated_at
        FROM quickapp_service_classification
        WHERE analysis_year = :year AND analysis_month = :month
        ORDER BY fecha_solicitud DESC NULLS LAST, service_id
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql, {"year": year, "month": month}).mappings().all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(row) for row in rows])


_DISPLAY_NAMES: dict[str, str] = {
    "service_id": "Service ID",
    "fecha_solicitud": "Fecha de Solicitud",
    "services_lines_name": "Services Line Name",
    "tipo_servicio": "Tipo de Servicio",
    "estado": "Estado",
    "invoicing_status": "Invoicing Status",
    "precio_total": "Precio Total",
    "budget_compliance_bl": "Budget Compliance BL",
    "budget_compliance_column": "Budget Compliance Column",
    "included_in_budget_compliance": "Included in Budget Compliance",
    "updated_at": "Updated At",
}


def quickapp_service_classification_for_display(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    display = df.copy()
    if "fecha_solicitud" in display.columns:
        display["fecha_solicitud"] = pd.to_datetime(
            display["fecha_solicitud"], errors="coerce"
        ).dt.strftime("%Y-%m-%d %H:%M").fillna("")
    if "budget_compliance_column" in display.columns:
        display["budget_compliance_column_ui"] = display["budget_compliance_column"].map(
            BUDGET_COMPLIANCE_DISPLAY_NAMES
        ).fillna("")
    if "included_in_budget_compliance" in display.columns:
        display["included_in_budget_compliance"] = display[
            "included_in_budget_compliance"
        ].map({True: "Yes", False: "No"})
    rename = {
        old: new for old, new in _DISPLAY_NAMES.items() if old in display.columns
    }
    if rename:
        display = display.rename(columns=rename)
    if "Budget Compliance Column (UI)" not in display.columns:
        ui_col = display.get("budget_compliance_column_ui")
        if ui_col is not None:
            display["Budget Compliance Column (UI)"] = ui_col
    return display
