"""Matriz de ingresos por servicios sincronizados desde BI Smart."""

from __future__ import annotations

import calendar
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

LINE_FLORIDA = "FLORIDA LOCAL INLAND FREIGHT"
LINE_INTERSTATE = "INTERSTATE INLAND FREIGHT"

SERVICE_LINES: tuple[str, ...] = (LINE_FLORIDA, LINE_INTERSTATE)

PAYLOAD_TIPO_SERVICIO = "Tipo de Servicio"
PAYLOAD_PRECIO_TOTAL = "Precio Total"

INCOME_ROWS: tuple[str, ...] = (
    "INGRESO TRANSFER",
    "INGRESO DEDICATED",
    "INGRESO DRAYAGE",
    "INGRESO INTERSTATE LTL",
    "INGRESO INTERSTATE FTL",
    "INGRESO BODEGA QUICK",
)

SUMMARY_COLUMNS: tuple[str, ...] = (
    "FACTURADO",
    "APROBADO NO FACTURADO",
    "FINALIZADO NO APROBADO",
    "EN EJECUCIÓN",
    "TOTAL ACUMULADO",
    "% CUMPLIMIENTO",
)

COL_FACTURADO = "FACTURADO"
COL_APROBADO = "APROBADO NO FACTURADO"
COL_FINALIZADO = "FINALIZADO NO APROBADO"
COL_EN_EJECUCION = "EN EJECUCIÓN"
COL_TOTAL_ACUM = "TOTAL ACUMULADO"
COL_CUMPLIMIENTO = "% CUMPLIMIENTO"

_TRANSFER_TIPOS = frozenset({"AIRPORT TRANSFER", "FTL", "LTL"})
_DEDICATED_TIPOS = frozenset({"DEDICATED", "DISTRIBUTION"})
_ESTADOS_EN_EJECUCION = frozenset({"ASIGNADO", "EN TRANSITO", "EN ESPERA"})

INVOICE_TO_BE = "To be invoiced"
INVOICE_PENDING = "Pending approval"


@dataclass
class ServicesSummaryResult:
    matrix: pd.DataFrame
    bi_smart_month_raw: pd.DataFrame
    bi_smart_used_in_matrix: pd.DataFrame
    primus_detail: pd.DataFrame | None
    consolidated_register: pd.DataFrame | None
    register_facturado_detail: pd.DataFrame | None = None


def _payload_value(payload: Any, key: str) -> Any:
    if payload is None:
        return None
    if isinstance(payload, dict):
        return payload.get(key)
    return None


def _coerce_precio_total(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text_val = str(value).strip().replace(",", "")
    if not text_val:
        return None
    try:
        return float(text_val)
    except ValueError:
        return None


def _normalize_key(value: Any) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = " ".join(text.split())
    return text.rstrip(".")


def _normalize_invoicing(value: Any) -> str:
    return str(value or "").strip()


def month_bounds(year: int, month: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = pd.Timestamp(year=year, month=month, day=1)
    if month == 12:
        end = pd.Timestamp(year=year + 1, month=1, day=1)
    else:
        end = pd.Timestamp(year=year, month=month + 1, day=1)
    return start, end


def load_services_snapshot(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Carga filas del snapshot local filtradas por mes de ``source_created_at``."""
    db = eng or engine
    start, end = month_bounds(year, month)
    sql = text(
        """
        SELECT
            source_created_at,
            services_lines_name,
            estado,
            invoicing_status,
            row_payload
        FROM bi_smart_services_report_all
        WHERE services_lines_name IN (
            'FLORIDA LOCAL INLAND FREIGHT',
            'INTERSTATE INLAND FREIGHT'
        )
          AND source_created_at >= :start_at
          AND source_created_at < :end_at
        """
    )
    with db.connect() as conn:
        rows = conn.execute(
            sql,
            {"start_at": start.to_pydatetime(), "end_at": end.to_pydatetime()},
        ).mappings().all()
    if not rows:
        return pd.DataFrame()

    records: list[dict[str, Any]] = []
    for row in rows:
        payload = row.get("row_payload") or {}
        records.append(
            {
                "source_created_at": row.get("source_created_at"),
                "services_lines_name": str(row.get("services_lines_name") or "").strip(),
                "Estado": (row.get("estado") or _payload_value(payload, "Estado") or "").strip(),
                "Invoicing status": _normalize_invoicing(
                    row.get("invoicing_status")
                    or _payload_value(payload, "Invoicing status")
                ),
                "Tipo de Servicio": str(
                    _payload_value(payload, PAYLOAD_TIPO_SERVICIO) or ""
                ).strip(),
                "Precio Total": _coerce_precio_total(
                    _payload_value(payload, PAYLOAD_PRECIO_TOTAL)
                ),
            }
        )
    return pd.DataFrame(records)


def _resolve_income_row(services_line: str, tipo_servicio: str) -> str | None:
    line = services_line.strip()
    tipo = _normalize_key(tipo_servicio)

    if line == LINE_FLORIDA:
        if tipo in _TRANSFER_TIPOS:
            return "INGRESO TRANSFER"
        if tipo in _DEDICATED_TIPOS:
            return "INGRESO DEDICATED"
        return None

    if line == LINE_INTERSTATE:
        if tipo == "DRAYAGE":
            return "INGRESO DRAYAGE"
        if tipo == "FTL":
            return "INGRESO INTERSTATE FTL"
        if tipo == "LTL":
            return "INGRESO INTERSTATE LTL"
        return None

    return None


def classify_income_cell(
    services_line: str,
    tipo_servicio: str,
    estado: str,
    invoicing_status: str,
) -> tuple[str, str] | None:
    """
    Devuelve (fila ingreso, columna resumen) según reglas de negocio 1–12.
    """
    row = _resolve_income_row(services_line, tipo_servicio)
    if row is None:
        return None

    estado_n = _normalize_key(estado)
    inv = _normalize_invoicing(invoicing_status)

    if estado_n == "FINALIZADO" and inv == INVOICE_TO_BE:
        return row, COL_APROBADO
    if estado_n == "FINALIZADO" and inv == INVOICE_PENDING:
        return row, COL_FINALIZADO
    if estado_n in _ESTADOS_EN_EJECUCION and inv == INVOICE_PENDING:
        return row, COL_EN_EJECUCION

    return None


def _empty_value_for_column(col: str) -> float:
    if col in (COL_TOTAL_ACUM, COL_CUMPLIMIENTO, COL_FACTURADO):
        return float("nan")
    return 0.0


def _empty_matrix() -> pd.DataFrame:
    data = {
        row: {col: _empty_value_for_column(col) for col in SUMMARY_COLUMNS}
        for row in INCOME_ROWS
    }
    frame = pd.DataFrame.from_dict(data, orient="index")[list(SUMMARY_COLUMNS)]
    frame.index.name = "BL"
    return frame


def annotate_bi_smart_classification(df: pd.DataFrame) -> pd.DataFrame:
    """Añade columnas de destino en la matriz de ingresos (validación)."""
    if df.empty:
        out = df.copy()
        out["Fila resumen (BL)"] = pd.Series(dtype=object)
        out["Columna resumen"] = pd.Series(dtype=object)
        return out

    out = df.copy()
    filas: list[str | None] = []
    columnas: list[str | None] = []
    for record in out.to_dict(orient="records"):
        classified = classify_income_cell(
            record["services_lines_name"],
            record["Tipo de Servicio"],
            record["Estado"],
            record["Invoicing status"],
        )
        if classified is None:
            filas.append(None)
            columnas.append(None)
        else:
            filas.append(classified[0])
            columnas.append(classified[1])
    out["Fila resumen (BL)"] = filas
    out["Columna resumen"] = columnas
    return out


def build_income_matrix_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Construye matriz BL x columnas de ingreso con reglas 1–12."""
    matrix = _empty_matrix()

    if df.empty:
        return _append_total_row(matrix)

    for record in df.to_dict(orient="records"):
        precio = record.get("Precio Total")
        if precio is None or (isinstance(precio, float) and pd.isna(precio)):
            continue

        classified = classify_income_cell(
            record["services_lines_name"],
            record["Tipo de Servicio"],
            record["Estado"],
            record["Invoicing status"],
        )
        if classified is None:
            continue

        row_key, col_key = classified
        current = matrix.at[row_key, col_key]
        base = 0.0 if pd.isna(current) else float(current)
        matrix.at[row_key, col_key] = base + float(precio)

    return _append_total_row(matrix)


def apply_primus_interstate_ltl(
    matrix: pd.DataFrame,
    *,
    aprobado_no_facturado: float,
    en_ejecucion: float,
) -> pd.DataFrame:
    """Suma totales Primus en INGRESO INTERSTATE LTL (APROBADO / EN EJECUCIÓN)."""
    out = matrix.copy()
    row = "INGRESO INTERSTATE LTL"

    for col_name, amount in (
        (COL_APROBADO, aprobado_no_facturado),
        (COL_EN_EJECUCION, en_ejecucion),
    ):
        current = out.at[row, col_name]
        base = 0.0 if pd.isna(current) else float(current)
        out.at[row, col_name] = base + float(amount)

    if "TOTAL" in out.index:
        out = _append_total_row(out.drop(index=["TOTAL"]))
    else:
        out = _append_total_row(out)
    return out


def _append_total_row(matrix: pd.DataFrame) -> pd.DataFrame:
    body = matrix.loc[[r for r in INCOME_ROWS if r in matrix.index]].copy()
    if body.empty:
        body = matrix.drop(index=["TOTAL"], errors="ignore")

    total = body.sum(numeric_only=True, min_count=1)
    for col in SUMMARY_COLUMNS:
        if col in (COL_TOTAL_ACUM, COL_CUMPLIMIENTO, COL_FACTURADO):
            total[col] = float("nan")
        elif col not in total.index:
            total[col] = 0.0

    total.name = "TOTAL"
    out = pd.concat([body, total.to_frame().T])
    out.index.name = "BL"
    return out


def build_bi_smart_contribution_summary(used: pd.DataFrame) -> pd.DataFrame:
    """Totales BI Smart por fila/columna del resumen (antes de aplicar a la matriz)."""
    columns = ["Fila resumen (BL)", "Columna resumen", "Total Precio Total"]
    if used.empty:
        return pd.DataFrame(columns=columns)
    return (
        used.groupby(["Fila resumen (BL)", "Columna resumen"], dropna=False)["Precio Total"]
        .sum(min_count=1)
        .reset_index()
        .rename(columns={"Precio Total": "Total Precio Total"})
    )


def matrix_for_display(matrix: pd.DataFrame) -> pd.DataFrame:
    """Convierte matriz indexada a tabla plana para Streamlit/CSV."""
    display = matrix.reset_index()
    if "index" in display.columns and "BL" not in display.columns:
        display = display.rename(columns={"index": "BL"})
    return display


def run_services_summary(
    *,
    year: int,
    month: int,
    primus_aprobado: float | None = None,
    primus_en_ejecucion: float | None = None,
    primus_detail: pd.DataFrame | None = None,
    consolidated_register: pd.DataFrame | None = None,
    eng: Engine | None = None,
) -> ServicesSummaryResult:
    """Carga mes, aplica reglas BI Smart, Primus y devuelve matriz + detalles de validación."""
    raw = load_services_snapshot(year=year, month=month, eng=eng)
    annotated = annotate_bi_smart_classification(raw)
    used = annotated[
        annotated["Fila resumen (BL)"].notna() & annotated["Columna resumen"].notna()
    ].copy()

    if used.empty:
        matrix = _append_total_row(_empty_matrix())
    else:
        matrix = build_income_matrix_summary(used)

    if primus_aprobado is not None or primus_en_ejecucion is not None:
        matrix = apply_primus_interstate_ltl(
            matrix,
            aprobado_no_facturado=float(primus_aprobado or 0),
            en_ejecucion=float(primus_en_ejecucion or 0),
        )

    register_facturado_detail = None
    if consolidated_register is not None and not consolidated_register.empty:
        from services.finance_register_income import (
            apply_register_facturado_to_matrix,
            build_register_facturado_detail,
        )

        register_facturado_detail = build_register_facturado_detail(consolidated_register)
        matrix = apply_register_facturado_to_matrix(matrix, consolidated_register)

    return ServicesSummaryResult(
        matrix=matrix,
        bi_smart_month_raw=annotated,
        bi_smart_used_in_matrix=used,
        primus_detail=primus_detail,
        consolidated_register=consolidated_register,
        register_facturado_detail=register_facturado_detail,
    )


def available_month_options(eng: Engine | None = None) -> list[tuple[int, int, str]]:
    db = eng or engine
    sql = text(
        """
        SELECT DISTINCT
            EXTRACT(YEAR FROM source_created_at)::int AS y,
            EXTRACT(MONTH FROM source_created_at)::int AS m
        FROM bi_smart_services_report_all
        WHERE source_created_at IS NOT NULL
        ORDER BY y DESC, m DESC
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        rows = []

    if rows:
        return [
            (
                int(r["y"]),
                int(r["m"]),
                f"{calendar.month_name[int(r['m'])]} {int(r['y'])}",
            )
            for r in rows
        ]

    today = datetime.now()
    options: list[tuple[int, int, str]] = []
    y, m = today.year, today.month
    for _ in range(13):
        options.append((y, m, f"{calendar.month_name[m]} {y}"))
        m -= 1
        if m < 1:
            m = 12
            y -= 1
    return options
