"""Matriz de ingresos por servicios sincronizados desde BI Smart."""

from __future__ import annotations

import calendar
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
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
    BL_WH_QUICK,
    INCOME_ROWS,
)
from utils.formatters import format_number

LINE_FLORIDA = "FLORIDA LOCAL INLAND FREIGHT"
LINE_INTERSTATE = "INTERSTATE INLAND FREIGHT"

SERVICE_LINES: tuple[str, ...] = (LINE_FLORIDA, LINE_INTERSTATE)

PAYLOAD_TIPO_SERVICIO = "Tipo de Servicio"
PAYLOAD_PRECIO_TOTAL = "Precio Total"
PAYLOAD_GANANCIAS = "Ganancias"
PAYLOAD_SERVICE_ID_KEYS: tuple[str, ...] = (
    "ID Servicio",
    "ID",
    "id",
    "services_id",
    "Services ID",
    "Service ID",
    "services ID",
)

SUMMARY_COLUMNS: tuple[str, ...] = (
    "BUDGET",
    "FACTURADO",
    "APROBADO NO FACTURADO",
    "FINALIZADO NO APROBADO",
    "EN EJECUCIÓN",
    "TOTAL ACUMULADO",
    "PROMEDIO DIA",
)

COL_BUDGET = "BUDGET"
COL_FACTURADO = "FACTURADO"
COL_APROBADO = "APROBADO NO FACTURADO"
COL_FINALIZADO = "FINALIZADO NO APROBADO"
COL_EN_EJECUCION = "EN EJECUCIÓN"
COL_TOTAL_ACUM = "TOTAL ACUMULADO"
COL_PROMEDIO_DIA = "PROMEDIO DIA"
COL_CLOSING_FORECAST = "CLOSING FORECAST"
COL_COMPLIANCE_FORECAST = "% COMPLIANCE FORECAST"
COL_PROSP_90 = "PROSP. 90%"
COL_CLOSING_PLUS_DEALS = "CLOSING + DEALS"
COL_COMPL_PLUS_DEALS = "% COMPL. + (DEALS 90%)"

BUDGET_COMPLIANCE_DISPLAY_NAMES: dict[str, str] = {
    COL_FACTURADO: "INVOICED",
    COL_APROBADO: "APPROVED – PENDING INVOICING",
    COL_FINALIZADO: "COMPLETED - PENDING APPROVAL",
    COL_EN_EJECUCION: "IN PROGRESS",
    COL_TOTAL_ACUM: "ACCUMULATED TOTAL",
    COL_PROMEDIO_DIA: "AVG DAY",
    COL_CLOSING_FORECAST: "CLOSING FORECAST",
    COL_COMPLIANCE_FORECAST: "% COMPL. FORECAST",
    COL_PROSP_90: "PROSP. 90%",
    COL_CLOSING_PLUS_DEALS: "CLOSING + DEALS",
    COL_COMPL_PLUS_DEALS: "% COMPL. + (DEALS 90%)",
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
    quickapp_service_classification: pd.DataFrame | None = None
    quickapp_fecha_solicitud_through: date | None = None
    register_facturado_detail: pd.DataFrame | None = None
    customer_missing: list[str] | None = None
    customer_month_summary: pd.DataFrame | None = None


def _payload_value(payload: Any, key: str) -> Any:
    if payload is None:
        return None
    if isinstance(payload, dict):
        return payload.get(key)
    return None


def _parse_payload_amount(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("$", "").replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def compute_quickapp_gp(payload: Any) -> tuple[float | None, float | None]:
    """GP $ = Precio Total − Ganancias; GP % = GP $ / Precio Total when price > 0."""
    if not isinstance(payload, dict):
        payload = {}
    precio = _parse_payload_amount(_payload_value(payload, PAYLOAD_PRECIO_TOTAL))
    ganancias = _parse_payload_amount(_payload_value(payload, PAYLOAD_GANANCIAS))
    if precio is None or ganancias is None:
        return None, None
    gp_usd = precio - ganancias
    gp_pct = (gp_usd / precio) if precio else None
    return gp_usd, gp_pct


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


def analysis_fecha_solicitud_cutoff_exclusive(
    as_of: date | datetime | None = None,
) -> pd.Timestamp:
    """Inicio del día de Analysis; ``fecha_solicitud`` debe ser estrictamente anterior."""
    if as_of is None:
        return pd.Timestamp.today().normalize()
    return pd.Timestamp(as_of).normalize()


def analysis_fecha_solicitud_through_date(
    as_of: date | datetime | None = None,
) -> date:
    """Último día calendario incluido en QuickApp (día anterior al Analysis)."""
    return (analysis_fecha_solicitud_cutoff_exclusive(as_of) - pd.Timedelta(days=1)).date()


def format_analysis_fecha_solicitud_through_label(
    as_of: date | datetime | None = None,
) -> str:
    return analysis_fecha_solicitud_through_date(as_of).strftime("%Y-%m-%d")


def _coerce_fecha_solicitud_series(series: pd.Series) -> pd.Series:
    """Normaliza fechas a naive UTC para comparar con ``month_bounds`` / cutoff."""
    dates = pd.to_datetime(series, errors="coerce", utc=True)
    if isinstance(dates.dtype, pd.DatetimeTZDtype):
        dates = dates.dt.tz_convert("UTC").dt.tz_localize(None)
    return dates


def filter_services_through_yesterday(
    df: pd.DataFrame,
    *,
    as_of: date | datetime | None = None,
) -> pd.DataFrame:
    """Filtra servicios con Fecha de solicitud hasta el día anterior a ``as_of``."""
    if df is None or df.empty:
        return df
    if "fecha_solicitud" not in df.columns:
        return df.iloc[0:0].copy()

    cutoff_exclusive = analysis_fecha_solicitud_cutoff_exclusive(as_of)
    dates = _coerce_fecha_solicitud_series(df["fecha_solicitud"])
    return df.loc[dates.notna() & (dates < cutoff_exclusive)].copy()


def filter_quickapp_for_analysis_period(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
    as_of: date | datetime | None = None,
) -> pd.DataFrame:
    """Filas del mes de Analysis con ``fecha_solicitud`` hasta el día anterior a ``as_of``."""
    if df is None or df.empty:
        return df
    if "fecha_solicitud" not in df.columns:
        return df.iloc[0:0].copy()

    start, end = month_bounds(year, month)
    cutoff_exclusive = analysis_fecha_solicitud_cutoff_exclusive(as_of)
    dates = _coerce_fecha_solicitud_series(df["fecha_solicitud"])
    mask = (
        dates.notna()
        & (dates >= start)
        & (dates < end)
        & (dates < cutoff_exclusive)
    )
    return df.loc[mask].copy()


def _snapshot_service_id(payload: dict[str, Any]) -> str:
    for key in PAYLOAD_SERVICE_ID_KEYS:
        value = _payload_value(payload, key)
        if value is None or (isinstance(value, float) and pd.isna(value)):
            continue
        text_val = str(value).strip()
        if text_val:
            return text_val
    return ""


def _snapshot_fecha_solicitud(row: dict[str, Any], payload: dict[str, Any]) -> Any:
    value = row.get("fecha_solicitud")
    if value is None:
        value = _payload_value(payload, "Fecha de solicitud")
    if value is None:
        value = _payload_value(payload, "Fecha de Solicitud")
    return value


def _snapshot_rows_to_dataframe(rows: list[Any]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    records: list[dict[str, Any]] = []
    for row in rows:
        payload = row.get("row_payload") or {}
        records.append(
            {
                "service_id": _snapshot_service_id(payload),
                "fecha_solicitud": _snapshot_fecha_solicitud(row, payload),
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
                "Empresa": str(_payload_value(payload, "Empresa") or "").strip(),
            }
        )
    return pd.DataFrame(records)


def load_services_snapshot(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Carga filas del snapshot local filtradas por mes de ``fecha_solicitud``."""
    db = eng or engine
    start, end = month_bounds(year, month)
    sql = text(
        """
        SELECT
            fecha_solicitud,
            services_lines_name,
            estado,
            invoicing_status,
            row_payload
        FROM bi_smart_services_report_all
        WHERE services_lines_name IN (
            'FLORIDA LOCAL INLAND FREIGHT',
            'INTERSTATE INLAND FREIGHT'
        )
          AND fecha_solicitud >= :start_at
          AND fecha_solicitud < :end_at
        """
    )
    with db.connect() as conn:
        rows = conn.execute(
            sql,
            {"start_at": start.to_pydatetime(), "end_at": end.to_pydatetime()},
        ).mappings().all()
    return _snapshot_rows_to_dataframe(list(rows))


def diagnose_budget_compliance_numeric_issues(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> dict[str, object]:
    """Detect rows that may break Budget Compliance numeric parsing."""
    db = eng or engine
    start, end = month_bounds(year, month)
    empty_precio = 0
    empty_budget = 0
    issues: list[str] = []

    try:
        sql_precio = text(
            """
            SELECT COUNT(*) AS cnt
            FROM bi_smart_services_report_all
            WHERE services_lines_name IN (
                'FLORIDA LOCAL INLAND FREIGHT',
                'INTERSTATE INLAND FREIGHT'
            )
              AND fecha_solicitud >= :start_at
              AND fecha_solicitud < :end_at
              AND COALESCE(TRIM(row_payload->>'Precio Total'), '') = ''
            """
        )
        with db.connect() as conn:
            empty_precio = int(
                conn.execute(
                    sql_precio,
                    {"start_at": start.to_pydatetime(), "end_at": end.to_pydatetime()},
                ).scalar()
                or 0
            )
    except Exception:
        pass

    try:
        sql_budget = text(
            """
            SELECT COUNT(*) AS cnt
            FROM budget
            WHERE year = :year
              AND month = :month
              AND (
                budget IS NULL
                OR TRIM(CAST(budget AS text)) = ''
              )
            """
        )
        with db.connect() as conn:
            empty_budget = int(
                conn.execute(sql_budget, {"year": year, "month": month}).scalar() or 0
            )
    except Exception:
        pass

    if empty_precio:
        issues.append(
            f"{empty_precio} servicio(s) en bi_smart_services_report_all con "
            f"Precio Total vacío (mes {month}/{year})"
        )
    if empty_budget:
        issues.append(
            f"{empty_budget} fila(s) en budget sin monto válido (mes {month}/{year})"
        )

    return {
        "year": year,
        "month": month,
        "emptyPrecioTotal": empty_precio,
        "emptyBudgetRows": empty_budget,
        "issues": issues,
    }


def load_all_services_snapshot(*, eng: Engine | None = None) -> pd.DataFrame:
    """Carga todas las filas del snapshot local BI Smart (sin filtro de mes)."""
    db = eng or engine
    sql = text(
        """
        SELECT
            fecha_solicitud,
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
    if col in (COL_TOTAL_ACUM, COL_PROMEDIO_DIA):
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
    """TOTAL ACUMULADO y PROMEDIO DIA para una fila."""
    out = row.copy()
    total_acum = _row_total_acumulado(out)
    out[COL_TOTAL_ACUM] = total_acum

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
        precio = _coerce_precio_total(record.get("Precio Total"))
        if precio is None:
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
        matrix.at[row_key, col_key] = base + precio

    return _append_total_row(matrix)


def _apply_primus_interstate_row(
    matrix: pd.DataFrame,
    *,
    row: str,
    aprobado_no_facturado: float,
    en_ejecucion: float,
) -> pd.DataFrame:
    """Suma totales Primus en una fila BL (APROBADO / EN EJECUCIÓN)."""
    out = matrix.copy()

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


def apply_primus_interstate_ltl(
    matrix: pd.DataFrame,
    *,
    aprobado_no_facturado: float,
    en_ejecucion: float,
) -> pd.DataFrame:
    """Suma totales Primus LTL (Mode = LTL) en APROBADO / EN EJECUCIÓN."""
    return _apply_primus_interstate_row(
        matrix,
        row=BL_LTL,
        aprobado_no_facturado=aprobado_no_facturado,
        en_ejecucion=en_ejecucion,
    )


def apply_primus_interstate_ftl(
    matrix: pd.DataFrame,
    *,
    aprobado_no_facturado: float,
    en_ejecucion: float,
) -> pd.DataFrame:
    """Suma totales Primus FTL (Mode = FULL TRUCKLOAD) en APROBADO / EN EJECUCIÓN."""
    return _apply_primus_interstate_row(
        matrix,
        row=BL_FTL,
        aprobado_no_facturado=aprobado_no_facturado,
        en_ejecucion=en_ejecucion,
    )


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


def bi_smart_classification_detail_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Detalle fila a fila con clasificación hacia Budget Compliance."""
    if df is None or df.empty:
        return pd.DataFrame()

    display = df.copy()
    if "fecha_solicitud" in display.columns:
        display["fecha_solicitud"] = pd.to_datetime(
            display["fecha_solicitud"], errors="coerce"
        )

    included = display["Fila resumen (BL)"].notna() & display["Columna resumen"].notna()
    display["Included in Budget Compliance"] = included.map(
        {True: "Yes", False: "No — no matching rule"}
    )

    col_display = display["Columna resumen"].map(BUDGET_COMPLIANCE_DISPLAY_NAMES)
    display["Budget Compliance Column (UI)"] = col_display.fillna("")

    ordered = [
        "service_id",
        "fecha_solicitud",
        "services_lines_name",
        "Tipo de Servicio",
        "Estado",
        "Invoicing status",
        "Precio Total",
        "Fila resumen (BL)",
        "Columna resumen",
        "Budget Compliance Column (UI)",
        "Included in Budget Compliance",
    ]
    for col in ordered:
        if col not in display.columns:
            display[col] = None
    display = display[ordered].sort_values(
        by=["fecha_solicitud", "services_lines_name", "Tipo de Servicio"],
        ascending=[False, True, True],
        na_position="last",
    )

    rename = {
        "service_id": "Service ID",
        "fecha_solicitud": "Fecha de Solicitud",
        "services_lines_name": "Services Line Name",
        "Tipo de Servicio": "Tipo de Servicio",
        "Estado": "Estado",
        "Invoicing status": "Invoicing Status",
        "Precio Total": "Precio Total",
        "Fila resumen (BL)": "Budget Compliance BL",
        "Columna resumen": "Budget Compliance Column",
    }
    display = display.rename(columns=rename)
    if "Fecha de Solicitud" in display.columns:
        display["Fecha de Solicitud"] = display["Fecha de Solicitud"].dt.strftime(
            "%Y-%m-%d %H:%M"
        ).fillna("")
    return display.reset_index(drop=True)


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


def _bl_row_card_metrics(
    row: pd.Series,
    *,
    bl: str,
    month_closed: bool = False,
) -> dict[str, float]:
    budget = _numeric_cell(row.get(COL_BUDGET))
    invoiced = _numeric_cell(row.get(COL_FACTURADO))
    if month_closed:
        return {
            "budget": budget,
            "invoiced": invoiced,
            "in_progress": 0.0,
            "executed": invoiced,
        }
    if bl == BL_WH_QUICK:
        # Remaining budget only; never report negative IN PROGRESS when
        # invoiced already exceeds budget (over-compliance).
        in_progress = max(budget - invoiced, 0.0)
        executed = invoiced + in_progress
    else:
        in_progress = (
            _numeric_cell(row.get(COL_APROBADO))
            + _numeric_cell(row.get(COL_FINALIZADO))
            + _numeric_cell(row.get(COL_EN_EJECUCION))
        )
        executed = _numeric_cell(row.get(COL_TOTAL_ACUM))
    return {
        "budget": budget,
        "invoiced": invoiced,
        "in_progress": in_progress,
        "executed": executed,
    }


def _remaining_work_days(*, work_days: int, cutoff_days: int) -> int:
    return max(int(work_days) - int(cutoff_days), 0)


def _remaining_work_days_for_bl(
    bl: str,
    *,
    work_days: int,
    cutoff_days: int,
) -> int:
    """Días laborables restantes; FTL resta 2 días adicionales al forecast."""
    remaining = _remaining_work_days(work_days=work_days, cutoff_days=cutoff_days)
    if bl == BL_FTL:
        remaining = max(remaining - 2, 0)
    return remaining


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


# Drayage deja de proyectar ritmo a partir de este mes (Closing = Accumulated).
DRAYAGE_ACCUMULATED_CLOSING_FROM = (2026, 12)


def _drayage_closing_is_accumulated(*, year: int | None, month: int | None) -> bool:
    if year is None or month is None:
        return False
    return (int(year), int(month)) >= DRAYAGE_ACCUMULATED_CLOSING_FROM


def _closing_forecast_for_bl(
    *,
    bl: str,
    metrics: dict[str, float],
    cutoff_days: int,
    remaining_work_days: int,
    month_closed: bool = False,
    year: int | None = None,
    month: int | None = None,
) -> float:
    if month_closed:
        return metrics["invoiced"]
    if bl == BL_WH_QUICK:
        return metrics["invoiced"] + metrics["in_progress"]
    if bl == BL_DRAYAGE and _drayage_closing_is_accumulated(year=year, month=month):
        # From December 2026: no pace; Closing Forecast = Accumulated Total.
        return metrics["executed"]
    return _closing_forecast(
        metrics["executed"],
        cutoff_days=cutoff_days,
        remaining_work_days=remaining_work_days,
    )


def build_bl_compliance_summary(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
    month_closed: bool = False,
    prosp_90_by_bl: dict[str, float] | None = None,
    year: int | None = None,
    month: int | None = None,
) -> pd.DataFrame:
    """Resumen por BL con cierre proyectado; incluye fila TOTAL."""
    if matrix is None or matrix.empty:
        return pd.DataFrame()

    prosp_lookup = prosp_90_by_bl or {}
    rows: list[dict[str, object]] = []
    for bl in INCOME_ROWS:
        if bl not in matrix.index:
            continue
        metrics = _bl_row_card_metrics(matrix.loc[bl], bl=bl, month_closed=month_closed)
        budget = metrics["budget"]
        executed = metrics["executed"]
        remaining_days = _remaining_work_days_for_bl(
            bl,
            work_days=work_days,
            cutoff_days=cutoff_days,
        )
        closing = _closing_forecast_for_bl(
            bl=bl,
            metrics=metrics,
            cutoff_days=cutoff_days,
            remaining_work_days=remaining_days,
            month_closed=month_closed,
            year=year,
            month=month,
        )
        prosp_90 = 0.0 if month_closed else float(prosp_lookup.get(bl, 0.0) or 0.0)
        closing_plus = closing + prosp_90
        rows.append(
            {
                "BL": bl,
                COL_BUDGET: budget,
                COL_FACTURADO: metrics["invoiced"],
                "IN_PROGRESS": metrics["in_progress"],
                COL_TOTAL_ACUM: executed,
                COL_CLOSING_FORECAST: closing,
                COL_COMPLIANCE_FORECAST: _compliance_forecast(closing, budget),
                COL_PROSP_90: prosp_90,
                COL_CLOSING_PLUS_DEALS: closing_plus,
                COL_COMPL_PLUS_DEALS: _compliance_forecast(closing_plus, budget),
            }
        )
    if not rows:
        return pd.DataFrame()

    summary = pd.DataFrame(rows)
    total_budget = float(summary[COL_BUDGET].sum())
    total_executed = float(summary[COL_TOTAL_ACUM].sum())
    total_closing = float(summary[COL_CLOSING_FORECAST].sum())
    total_prosp = float(summary[COL_PROSP_90].sum())
    total_closing_plus = float(summary[COL_CLOSING_PLUS_DEALS].sum())
    total_row = {
        "BL": "TOTAL",
        COL_BUDGET: total_budget,
        COL_FACTURADO: float(summary[COL_FACTURADO].sum()),
        "IN_PROGRESS": float(summary["IN_PROGRESS"].sum()),
        COL_TOTAL_ACUM: total_executed,
        COL_CLOSING_FORECAST: total_closing,
        COL_COMPLIANCE_FORECAST: _compliance_forecast(total_closing, total_budget),
        COL_PROSP_90: total_prosp,
        COL_CLOSING_PLUS_DEALS: total_closing_plus,
        COL_COMPL_PLUS_DEALS: _compliance_forecast(total_closing_plus, total_budget),
    }
    return pd.concat([summary, pd.DataFrame([total_row])], ignore_index=True)


def bl_compliance_summary_for_display(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
    month_closed: bool = False,
    year: int | None = None,
    month: int | None = None,
    prosp_90_by_bl: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Tabla por BL con etiquetas en inglés y formato de montos / %."""
    prosp = prosp_90_by_bl
    if prosp is None and year is not None and month is not None and not month_closed:
        try:
            from services.finance_prospecting_90 import prospecting_90_amounts_by_finance_bl

            prosp = prospecting_90_amounts_by_finance_bl(year, month)
        except Exception:
            prosp = {}
    summary = build_bl_compliance_summary(
        matrix,
        work_days=work_days,
        cutoff_days=cutoff_days,
        month_closed=month_closed,
        prosp_90_by_bl=prosp,
        year=year,
        month=month,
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
        COL_PROSP_90,
        COL_CLOSING_PLUS_DEALS,
    )
    for col in amount_cols:
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(_format_amount_display)

    for col in (COL_COMPLIANCE_FORECAST, COL_COMPL_PLUS_DEALS):
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(_format_cumplimiento_display)

    rename = {
        COL_BUDGET: "BUDGET",
        COL_FACTURADO: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_FACTURADO],
        "IN_PROGRESS": "IN PROGRESS",
        COL_TOTAL_ACUM: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_TOTAL_ACUM],
        COL_CLOSING_FORECAST: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_FORECAST],
        COL_COMPLIANCE_FORECAST: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPLIANCE_FORECAST],
        COL_PROSP_90: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_PROSP_90],
        COL_CLOSING_PLUS_DEALS: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_PLUS_DEALS],
        COL_COMPL_PLUS_DEALS: BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPL_PLUS_DEALS],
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
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_FORECAST],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPLIANCE_FORECAST],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_PROSP_90],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CLOSING_PLUS_DEALS],
        BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_COMPL_PLUS_DEALS],
    ]
    return display[[c for c in ordered if c in display.columns]]


def bl_closing_forecast_by_bl(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
    month_closed: bool = False,
    year: int | None = None,
    month: int | None = None,
) -> tuple[dict[str, float], dict[str, float]]:
    """CLOSING FORECAST y % compliance forecast (0–100) por BL (sin fila TOTAL)."""
    summary = build_bl_compliance_summary(
        matrix,
        work_days=work_days,
        cutoff_days=cutoff_days,
        month_closed=month_closed,
        year=year,
        month=month,
    )
    if summary.empty:
        return {}, {}

    closing: dict[str, float] = {}
    compliance_pct: dict[str, float] = {}
    for _, row in summary.loc[summary["BL"] != "TOTAL"].iterrows():
        bl = str(row["BL"])
        closing[bl] = _numeric_cell(row.get(COL_CLOSING_FORECAST))
        compliance_pct[bl] = _numeric_cell(row.get(COL_COMPLIANCE_FORECAST)) * 100.0
    return closing, compliance_pct


def bl_compliance_forecast_totals(
    matrix: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
    month_closed: bool = False,
    year: int | None = None,
    month: int | None = None,
) -> dict[str, float]:
    """Totales ejecutado / cierre proyectado para el mes de análisis."""
    summary = build_bl_compliance_summary(
        matrix,
        work_days=work_days,
        cutoff_days=cutoff_days,
        month_closed=month_closed,
        year=year,
        month=month,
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


def budget_compliance_summary_totals(
    matrix: pd.DataFrame,
    *,
    month_closed: bool = False,
) -> dict[str, float]:
    """Valores agregados para tarjetas resumen (respeta reglas por BL)."""
    empty = {
        "total_budget": 0.0,
        "total_invoiced": 0.0,
        "total_in_progress": 0.0,
        "total_executed": 0.0,
    }
    if matrix is None or matrix.empty:
        return empty

    body = matrix.drop(index=["TOTAL"], errors="ignore")
    totals = empty.copy()
    for bl in INCOME_ROWS:
        if bl not in body.index:
            continue
        metrics = _bl_row_card_metrics(body.loc[bl], bl=bl, month_closed=month_closed)
        totals["total_budget"] += metrics["budget"]
        totals["total_invoiced"] += metrics["invoiced"]
        totals["total_in_progress"] += metrics["in_progress"]
        totals["total_executed"] += metrics["executed"]
    return totals


def matrix_for_display(matrix: pd.DataFrame) -> pd.DataFrame:
    """Matriz plana: montos enteros (1.234), % con 2 decimales; vacíos como 0."""
    display = matrix.reset_index()
    if "index" in display.columns and "BL" not in display.columns:
        display = display.rename(columns={"index": "BL"})

    for col in _AMOUNT_DISPLAY_COLUMNS:
        if col in display.columns:
            display[col] = display[col].map(_coerce_display_amount).map(_format_amount_display)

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
    primus_ftl_aprobado: float | None = None,
    primus_ftl_en_ejecucion: float | None = None,
    primus_detail: pd.DataFrame | None = None,
    consolidated_register: pd.DataFrame | None = None,
    as_of: date | datetime | None = None,
    eng: Engine | None = None,
) -> ServicesSummaryResult:
    """Carga mes, aplica reglas BI Smart, Primus y devuelve matriz + detalles de validación."""
    raw = load_services_snapshot(year=year, month=month, eng=eng)
    raw = filter_quickapp_for_analysis_period(
        raw,
        year=year,
        month=month,
        as_of=as_of,
    )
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

    if primus_ftl_aprobado is not None or primus_ftl_en_ejecucion is not None:
        matrix = apply_primus_interstate_ftl(
            matrix,
            aprobado_no_facturado=float(primus_ftl_aprobado or 0),
            en_ejecucion=float(primus_ftl_en_ejecucion or 0),
        )

    register_facturado_detail = None
    if consolidated_register is not None and not consolidated_register.empty:
        from services.finance_register_income import (
            apply_register_facturado_to_matrix,
            build_register_facturado_detail,
            filter_income_register_rows,
            filter_register_for_period,
        )

        register_period = filter_income_register_rows(
            filter_register_for_period(
                consolidated_register,
                year=year,
                month=month,
            )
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


def merge_analysis_month_options(
    *,
    operational_periods: set[tuple[int, int]],
    budget_periods: set[tuple[int, int]],
    today: date,
) -> list[tuple[int, int, str]]:
    """
    Une meses operativos (hasta el mes calendario actual) con meses que ya
    tienen presupuesto, aunque el mes no esté cerrado o sea futuro.
    """
    cap = (int(today.year), int(today.month))
    kept: set[tuple[int, int]] = {cap}
    kept.update(budget_periods)
    for year, month in operational_periods:
        period = (int(year), int(month))
        if period <= cap:
            kept.add(period)

    filtered = sorted(kept, key=lambda item: (item[0], item[1]), reverse=True)
    if filtered:
        return [
            (year, month, f"{calendar.month_name[month]} {year}")
            for year, month in filtered
        ]

    options: list[tuple[int, int, str]] = []
    y, m = cap
    for _ in range(13):
        options.append((y, m, f"{calendar.month_name[m]} {y}"))
        m -= 1
        if m < 1:
            m = 12
            y -= 1
    return options


def available_month_options(eng: Engine | None = None) -> list[tuple[int, int, str]]:
    """
    Meses disponibles para Analysis: BI Smart, quickbooks_analytics, quickbooks
    y ``budget``. El mes calendario actual (Colombia) siempre entra. Los meses
    futuros solo aparecen si ya hay presupuesto cargado; no hace falta Close Month.
    """
    from services.finance_budget import load_budget_periods
    from services.finance_view_context import colombia_today

    db = eng or engine
    today = colombia_today()

    sql = text(
        """
        SELECT DISTINCT y, m
        FROM (
            SELECT
                EXTRACT(YEAR FROM fecha_solicitud)::int AS y,
                EXTRACT(MONTH FROM fecha_solicitud)::int AS m
            FROM bi_smart_services_report_all
            WHERE fecha_solicitud IS NOT NULL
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
    operational: set[tuple[int, int]] = set()
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
        for row in rows:
            operational.add((int(row["y"]), int(row["m"])))
    except Exception:
        pass

    try:
        budget_periods = set(load_budget_periods(eng=db))
    except Exception:
        budget_periods = set()

    return merge_analysis_month_options(
        operational_periods=operational,
        budget_periods=budget_periods,
        today=today,
    )
