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
from services.finance_bl_lines import (
    BL_DEDICATED,
    BL_DRAYAGE,
    BL_FTL,
    BL_LTL,
    BL_TRANSFER,
    INCOME_ROWS,
)
from utils.formatters import format_number

LINE_FLORIDA = "FLORIDA LOCAL INLAND FREIGHT"
LINE_INTERSTATE = "INTERSTATE INLAND FREIGHT"

SERVICE_LINES: tuple[str, ...] = (LINE_FLORIDA, LINE_INTERSTATE)

PAYLOAD_TIPO_SERVICIO = "Tipo de Servicio"
PAYLOAD_PRECIO_TOTAL = "Precio Total"

SUMMARY_COLUMNS: tuple[str, ...] = (
    "BUDGET",
    "FACTURADO",
    "APROBADO NO FACTURADO",
    "FINALIZADO NO APROBADO",
    "EN EJECUCIÓN",
    "TOTAL ACUMULADO",
    "% CUMPLIMIENTO",
    "PROMEDIO DIA",
)

COL_BUDGET = "BUDGET"
COL_FACTURADO = "FACTURADO"
COL_APROBADO = "APROBADO NO FACTURADO"
COL_FINALIZADO = "FINALIZADO NO APROBADO"
COL_EN_EJECUCION = "EN EJECUCIÓN"
COL_TOTAL_ACUM = "TOTAL ACUMULADO"
COL_CUMPLIMIENTO = "% CUMPLIMIENTO"
COL_PROMEDIO_DIA = "PROMEDIO DIA"
COL_CLOSING_FORECAST = "CLOSING FORECAST"
COL_COMPLIANCE_FORECAST = "% COMPLIANCE FORECAST"

BUDGET_COMPLIANCE_DISPLAY_NAMES: dict[str, str] = {
    COL_FACTURADO: "INVOICED",
    COL_APROBADO: "APPROVED – PENDING INVOICING",
    COL_FINALIZADO: "COMPLETED - PENDING APPROVAL",
    COL_EN_EJECUCION: "IN PROGRESS",
    COL_TOTAL_ACUM: "ACCUMULATED TOTAL",
    COL_CUMPLIMIENTO: "COMPL. %",
    COL_PROMEDIO_DIA: "AVG DAY",
    COL_CLOSING_FORECAST: "CLOSING FORECAST",
    COL_COMPLIANCE_FORECAST: "% COMPL. FORECAST",
}

_COLS_FOR_TOTAL_ACUM: tuple[str, ...] = (
    COL_FACTURADO,
    COL_APROBADO,
    COL_FINALIZADO,
    COL_EN_EJECUCION,
)

_AMOUNT_DISPLAY_COLUMNS: tuple[str, ...] = (
    COL_BUDGET,
    COL_FACTURADO,
    COL_APROBADO,
    COL_FINALIZADO,
    COL_EN_EJECUCION,
    COL_TOTAL_ACUM,
    COL_PROMEDIO_DIA,
)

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
    primus_analytics: pd.DataFrame | None = None
    quickapp_analytics: pd.DataFrame | None = None
    register_facturado_detail: pd.DataFrame | None = None
    customer_missing: list[str] | None = None
    customer_month_summary: pd.DataFrame | None = None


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


def _snapshot_rows_to_dataframe(rows: list[Any]) -> pd.DataFrame:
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
    return _snapshot_rows_to_dataframe(list(rows))


def load_all_services_snapshot(*, eng: Engine | None = None) -> pd.DataFrame:
    """Carga todas las filas del snapshot local BI Smart (sin filtro de mes)."""
    db = eng or engine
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
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return _snapshot_rows_to_dataframe(list(rows))


def _resolve_income_row(services_line: str, tipo_servicio: str) -> str | None:
    line = services_line.strip()
    tipo = _normalize_key(tipo_servicio)

    if line == LINE_FLORIDA:
        if tipo in _TRANSFER_TIPOS:
            return BL_TRANSFER
        if tipo in _DEDICATED_TIPOS:
            return BL_DEDICATED
        return None

    if line == LINE_INTERSTATE:
        if tipo == "DRAYAGE":
            return BL_DRAYAGE
        if tipo == "FTL":
            return BL_FTL
        if tipo == "LTL":
            return BL_LTL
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
    if col in (COL_TOTAL_ACUM, COL_CUMPLIMIENTO, COL_PROMEDIO_DIA):
        return float("nan")
    return 0.0


def _numeric_cell(value: Any) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _row_total_acumulado(row: pd.Series) -> float:
    return sum(_numeric_cell(row.get(col)) for col in _COLS_FOR_TOTAL_ACUM)


def _apply_derived_to_row(
    row: pd.Series,
    *,
    cutoff_days: int,
) -> pd.Series:
    """TOTAL ACUMULADO, % CUMPLIMIENTO y PROMEDIO DIA para una fila."""
    out = row.copy()
    total_acum = _row_total_acumulado(out)
    out[COL_TOTAL_ACUM] = total_acum

    budget = _numeric_cell(out.get(COL_BUDGET))
    if budget != 0:
        out[COL_CUMPLIMIENTO] = total_acum / budget
    else:
        out[COL_CUMPLIMIENTO] = 0.0

    if cutoff_days > 0:
        out[COL_PROMEDIO_DIA] = total_acum / cutoff_days
    else:
        out[COL_PROMEDIO_DIA] = 0.0

    return out


def finalize_compliance_matrix(
    matrix: pd.DataFrame,
    *,
    cutoff_days: int,
) -> pd.DataFrame:
    """Calcula columnas derivadas por fila y vuelve a generar la fila TOTAL."""
    body = matrix.drop(index=["TOTAL"], errors="ignore").copy()

    for col in SUMMARY_COLUMNS:
        if col not in body.columns:
            body[col] = float("nan")

    for bl_name in body.index:
        body.loc[bl_name] = _apply_derived_to_row(body.loc[bl_name], cutoff_days=cutoff_days)

    return _append_total_row(body, cutoff_days=cutoff_days)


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
    """Suma totales Primus en LTL (APROBADO / EN EJECUCIÓN)."""
    out = matrix.copy()
    row = BL_LTL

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


def _append_total_row(matrix: pd.DataFrame, *, cutoff_days: int = 0) -> pd.DataFrame:
    body = matrix.loc[[r for r in INCOME_ROWS if r in matrix.index]].copy()
    if body.empty:
        body = matrix.drop(index=["TOTAL"], errors="ignore")

    total = body.sum(numeric_only=True, min_count=1)
    for col in SUMMARY_COLUMNS:
        if col not in total.index:
            total[col] = 0.0

    total = _apply_derived_to_row(total, cutoff_days=cutoff_days)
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


def apply_budget_to_matrix(matrix: pd.DataFrame, budget_by_bl: dict[str, float]) -> pd.DataFrame:
    """Rellena columna BUDGET por fila BL según tabla budget del mes/año del análisis."""
    body = matrix.drop(index=["TOTAL"], errors="ignore").copy()

    if COL_BUDGET not in body.columns:
        ordered = [COL_BUDGET] + [c for c in SUMMARY_COLUMNS if c != COL_BUDGET]
        for col in ordered:
            if col not in body.columns:
                body[col] = float("nan")
        body = body[ordered]

    for bl_name in body.index:
        if bl_name in budget_by_bl:
            body.at[bl_name, COL_BUDGET] = float(budget_by_bl[bl_name])
        else:
            body.at[bl_name, COL_BUDGET] = 0.0

    return _append_total_row(body)


def _coerce_display_amount(value: Any) -> float:
    return _numeric_cell(value)


def _format_amount_display(value: Any) -> str:
    return format_number(_coerce_display_amount(value), decimals=0)


def _format_cumplimiento_display(value: Any) -> str:
    return f"{format_number(_coerce_display_amount(value) * 100, decimals=2)}%"


def _bl_row_card_metrics(row: pd.Series) -> dict[str, float]:
    return {
        "budget": _numeric_cell(row.get(COL_BUDGET)),
        "invoiced": _numeric_cell(row.get(COL_FACTURADO)),
        "in_progress": (
            _numeric_cell(row.get(COL_APROBADO))
            + _numeric_cell(row.get(COL_FINALIZADO))
            + _numeric_cell(row.get(COL_EN_EJECUCION))
        ),
        "executed": _numeric_cell(row.get(COL_TOTAL_ACUM)),
        "compliance": _numeric_cell(row.get(COL_CUMPLIMIENTO)),
    }


def _remaining_work_days(*, work_days: int, cutoff_days: int) -> int:
    return max(int(work_days) - int(cutoff_days), 0)


def _closing_forecast(
    accumulated: float,
    *,
    cutoff_days: int,
    remaining_work_days: int,
) -> float:
    if cutoff_days <= 0:
        return float(accumulated)
    projected = float(accumulated) / float(cutoff_days) * float(remaining_work_days)
    return projected + float(accumulated)


def _compliance_forecast(closing_forecast: float, budget: float) -> float:
    if budget <= 0:
        return 0.0
    return float(closing_forecast) / float(budget)


def build_bl_compliance_summary(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
) -> pd.DataFrame:
    """Resumen por BL con cierre proyectado; incluye fila TOTAL."""
    if matrix is None or matrix.empty:
        return pd.DataFrame()

    remaining_days = _remaining_work_days(
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    rows: list[dict[str, object]] = []
    for bl in INCOME_ROWS:
        if bl not in matrix.index:
            continue
        metrics = _bl_row_card_metrics(matrix.loc[bl])
        budget = metrics["budget"]
        executed = metrics["executed"]
        closing = _closing_forecast(
            executed,
            cutoff_days=cutoff_days,
            remaining_work_days=remaining_days,
        )
        rows.append(
            {
                "BL": bl,
                COL_BUDGET: budget,
                COL_FACTURADO: metrics["invoiced"],
                "IN_PROGRESS": metrics["in_progress"],
                COL_TOTAL_ACUM: executed,
                COL_CLOSING_FORECAST: closing,
                COL_COMPLIANCE_FORECAST: _compliance_forecast(closing, budget),
                COL_CUMPLIMIENTO: metrics["compliance"],
            }
        )
    if not rows:
        return pd.DataFrame()

    summary = pd.DataFrame(rows)
    total_budget = float(summary[COL_BUDGET].sum())
    total_executed = float(summary[COL_TOTAL_ACUM].sum())
    total_closing = float(summary[COL_CLOSING_FORECAST].sum())
    total_row = {
        "BL": "TOTAL",
        COL_BUDGET: total_budget,
        COL_FACTURADO: float(summary[COL_FACTURADO].sum()),
        "IN_PROGRESS": float(summary["IN_PROGRESS"].sum()),
        COL_TOTAL_ACUM: total_executed,
        COL_CLOSING_FORECAST: total_closing,
        COL_COMPLIANCE_FORECAST: _compliance_forecast(total_closing, total_budget),
        COL_CUMPLIMIENTO: _compliance_forecast(total_executed, total_budget),
    }
    return pd.concat([summary, pd.DataFrame([total_row])], ignore_index=True)


def bl_compliance_summary_for_display(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
) -> pd.DataFrame:
    """Tabla por BL con etiquetas en inglés y formato de montos / %."""
    summary = build_bl_compliance_summary(
        matrix,
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    if summary.empty:
        return summary

    display = summary.copy()
    amount_cols = (
        COL_BUDGET,
        COL_FACTURADO,
        "IN_PROGRESS",
        COL_TOTAL_ACUM,
        COL_CLOSING_FORECAST,
    )
    for col in amount_cols:
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(_format_amount_display)

    for col in (COL_COMPLIANCE_FORECAST, COL_CUMPLIMIENTO):
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(
                _format_cumplimiento_display
            )

    rename = {
        COL_BUDGET: "BUDGET",
        COL_FACTURADO: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_FACTURADO],
        "IN_PROGRESS": "IN PROGRESS",
        COL_TOTAL_ACUM: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_TOTAL_ACUM],
        COL_CLOSING_FORECAST: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_FORECAST],
        COL_COMPLIANCE_FORECAST: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPLIANCE_FORECAST],
        COL_CUMPLIMIENTO: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CUMPLIMIENTO],
    }
    display = display.rename(
        columns={k: v for k, v in rename.items() if k in display.columns}
    )
    ordered = [
        "BL",
        "BUDGET",
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_FACTURADO],
        "IN PROGRESS",
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_TOTAL_ACUM],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CUMPLIMIENTO],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_FORECAST],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPLIANCE_FORECAST],
    ]
    return display[[c for c in ordered if c in display.columns]]


def bl_compliance_forecast_totals(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
) -> dict[str, float]:
    """Totales ejecutado / cierre proyectado para el mes de análisis."""
    summary = build_bl_compliance_summary(
        matrix,
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    if summary.empty:
        return {
            "total_executed": 0.0,
            "closing_forecast": 0.0,
            "compliance_forecast_pct": 0.0,
        }
    total_row = summary.loc[summary["BL"] == "TOTAL"]
    if total_row.empty:
        total_row = summary.iloc[[-1]]
    row = total_row.iloc[0]
    return {
        "total_executed": _numeric_cell(row.get(COL_TOTAL_ACUM)),
        "closing_forecast": _numeric_cell(row.get(COL_CLOSING_FORECAST)),
        "compliance_forecast_pct": _numeric_cell(row.get(COL_COMPLIANCE_FORECAST)) * 100.0,
    }


def parse_compliance_pct_label(value: str) -> float | None:
    """Convierte etiqueta «12,34%» a número 12.34."""
    text = str(value or "").strip().replace("%", "").strip()
    if not text:
        return None
    text = text.replace(".", "").replace(",", ".") if text.count(",") == 1 else text
    try:
        return float(text)
    except ValueError:
        return None


def budget_compliance_summary_totals(matrix: pd.DataFrame) -> dict[str, float]:
    """Valores de la fila TOTAL para tarjetas resumen (matriz numérica)."""
    empty = {
        "total_budget": 0.0,
        "total_invoiced": 0.0,
        "total_in_progress": 0.0,
        "total_executed": 0.0,
        "compliance": 0.0,
    }
    if matrix is None or matrix.empty or "TOTAL" not in matrix.index:
        return empty

    row = matrix.loc["TOTAL"]
    return {
        "total_budget": _numeric_cell(row.get(COL_BUDGET)),
        "total_invoiced": _numeric_cell(row.get(COL_FACTURADO)),
        "total_in_progress": (
            _numeric_cell(row.get(COL_APROBADO))
            + _numeric_cell(row.get(COL_FINALIZADO))
            + _numeric_cell(row.get(COL_EN_EJECUCION))
        ),
        "total_executed": _numeric_cell(row.get(COL_TOTAL_ACUM)),
        "compliance": _numeric_cell(row.get(COL_CUMPLIMIENTO)),
    }


def matrix_for_display(matrix: pd.DataFrame) -> pd.DataFrame:
    """Matriz plana: montos enteros (1.234), % con 2 decimales; vacíos como 0."""
    display = matrix.reset_index()
    if "index" in display.columns and "BL" not in display.columns:
        display = display.rename(columns={"index": "BL"})

    for col in _AMOUNT_DISPLAY_COLUMNS:
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(_format_amount_display)

    if COL_CUMPLIMIENTO in display.columns:
        display[COL_CUMPLIMIENTO] = display[COL_CUMPLIMIENTO].map(
            _coerce_display_amount
        ).map(_format_cumplimiento_display)

    rename = {
        old: new for old, new in BUDGET_COMPLIANCE_DISPLAY_NAMES.items() if old in display.columns
    }
    if rename:
        display = display.rename(columns=rename)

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
            filter_register_for_period,
        )

        register_period = filter_register_for_period(
            consolidated_register,
            year=year,
            month=month,
        )
        register_facturado_detail = build_register_facturado_detail(register_period)
        matrix = apply_register_facturado_to_matrix(matrix, register_period)

    from services.finance_budget import load_budget_for_period

    budget_by_bl = load_budget_for_period(year=year, month=month, eng=eng)
    matrix = apply_budget_to_matrix(matrix, budget_by_bl)

    from services.finance_business_days import compute_month_business_metrics

    cutoff_days = compute_month_business_metrics(year, month).cutoff_days
    matrix = finalize_compliance_matrix(matrix, cutoff_days=cutoff_days)

    return ServicesSummaryResult(
        matrix=matrix,
        bi_smart_month_raw=annotated,
        bi_smart_used_in_matrix=used,
        primus_detail=primus_detail,
        consolidated_register=consolidated_register,
        register_facturado_detail=register_facturado_detail,
    )


def available_month_options(eng: Engine | None = None) -> list[tuple[int, int, str]]:
    """
    Meses disponibles para Analysis: unión de BI Smart, quickbooks_analytics y
    quickbooks, siempre incluye el mes calendario actual y excluye fechas futuras.
    """
    db = eng or engine
    today = datetime.now()
    cap_year, cap_month = today.year, today.month

    sql = text(
        """
        SELECT DISTINCT y, m
        FROM (
            SELECT
                EXTRACT(YEAR FROM source_created_at)::int AS y,
                EXTRACT(MONTH FROM source_created_at)::int AS m
            FROM bi_smart_services_report_all
            WHERE source_created_at IS NOT NULL
            UNION
            SELECT year AS y, month AS m
            FROM quickbooks_analytics
            UNION
            SELECT
                EXTRACT(YEAR FROM date)::int AS y,
                EXTRACT(MONTH FROM date)::int AS m
            FROM quickbooks
            WHERE date IS NOT NULL
        ) periods
        ORDER BY y DESC, m DESC
        """
    )
    periods: set[tuple[int, int]] = {(cap_year, cap_month)}
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
        for row in rows:
            periods.add((int(row["y"]), int(row["m"])))
    except Exception:
        pass

    filtered = sorted(
        (
            (year, month)
            for year, month in periods
            if (year < cap_year) or (year == cap_year and month <= cap_month)
        ),
        key=lambda item: (item[0], item[1]),
        reverse=True,
    )

    if filtered:
        return [
            (year, month, f"{calendar.month_name[month]} {year}")
            for year, month in filtered
        ]

    options: list[tuple[int, int, str]] = []
    y, m = cap_year, cap_month
    for _ in range(13):
        options.append((y, m, f"{calendar.month_name[m]} {y}"))
        m -= 1
        if m < 1:
            m = 12
            y -= 1
    return options
