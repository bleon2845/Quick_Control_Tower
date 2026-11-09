"""Presupuesto mensual por BL (carga, validación y tabla ``budget``)."""

from __future__ import annotations

import calendar
import io
import re
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_quickbooks_analytics import load_facturado_analytics_long
from services.finance_bl_lines import (
    INCOME_ROWS,
    migrate_legacy_bl_in_database,
    normalize_bl_name,
)

FACTURADO_COLUMN_SUFFIX = " Invoiced"
INVOICED_COLUMN_SUFFIX = FACTURADO_COLUMN_SUFFIX
BUDGET_COLUMN_SUFFIX = " Budget"
EXECUTION_COLUMN_SUFFIX = " % Execution"

BUDGET_COLUMNS: tuple[str, ...] = ("BL", "BUDGET", "MONTH", "YEAR")

# Filas de ejemplo en la plantilla (BL alineados al resumen de ingresos).
_BUDGET_TEMPLATE_SAMPLE_ROWS: tuple[tuple[str, str, int, int], ...] = (
    (INCOME_ROWS[0], "", 6, 2026),
    (INCOME_ROWS[1], "", 6, 2026),
    (INCOME_ROWS[2], "", 6, 2026),
    (INCOME_ROWS[3], "", 6, 2026),
    (INCOME_ROWS[4], "", 6, 2026),
    (INCOME_ROWS[5], "", 6, 2026),
)


def build_budget_template_csv() -> bytes:
    """Plantilla CSV con encabezados BL, BUDGET, MONTH, YEAR para descarga en la plataforma."""
    rows = [
        dict(zip(BUDGET_COLUMNS, sample, strict=True))
        for sample in _BUDGET_TEMPLATE_SAMPLE_ROWS
    ]
    frame = pd.DataFrame(rows, columns=list(BUDGET_COLUMNS))
    return frame.to_csv(index=False).encode("utf-8-sig")

_MONTH_NAME_TO_NUM: dict[str, int] = {
    name.lower(): num for num, name in enumerate(calendar.month_name) if name
}
_MONTH_NAME_TO_NUM.update(
    {name[:3].lower(): num for num, name in enumerate(calendar.month_abbr) if name}
)


def ensure_budget_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "025_budget.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    try:
        migrate_legacy_bl_in_database(eng=db)
    except Exception:
        pass


def _normalize_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().upper())


def _read_budget_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))

    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="replace")


def parse_budget_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    """Lee CSV/Excel y normaliza columnas a BL, BUDGET, MONTH, YEAR."""
    raw = _read_budget_grid(file_bytes, filename=filename)
    if raw.empty:
        raise ValueError("El archivo de presupuesto está vacío.")

    rename_map: dict[str, str] = {}
    for col in raw.columns:
        key = _normalize_header(col)
        if key in BUDGET_COLUMNS:
            rename_map[col] = key
    missing = [c for c in BUDGET_COLUMNS if c not in rename_map.values()]
    if missing:
        found = ", ".join(str(c) for c in raw.columns)
        raise ValueError(
            f"Faltan columnas obligatorias: {', '.join(missing)}. "
            f"Columnas detectadas: {found}"
        )

    out = raw.rename(columns={k: v for k, v in rename_map.items()}).loc[
        :, list(BUDGET_COLUMNS)
    ].copy()
    return out


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and not str(value).strip():
        return True
    return False


def _coerce_month(value: Any) -> int | None:
    if _is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        month = int(value)
        return month if 1 <= month <= 12 else None
    text_val = str(value).strip()
    if text_val.isdigit():
        month = int(text_val)
        return month if 1 <= month <= 12 else None
    return _MONTH_NAME_TO_NUM.get(text_val.lower())


def _coerce_year(value: Any) -> int | None:
    if _is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        year = int(value)
        return year if 1900 <= year <= 2100 else None
    text_val = str(value).strip()
    if text_val.isdigit():
        year = int(text_val)
        return year if 1900 <= year <= 2100 else None
    return None


def _coerce_budget(value: Any) -> float | None:
    if _is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)
    text_val = str(value).strip().replace(",", "").replace("$", "")
    if not text_val:
        return None
    try:
        return float(text_val)
    except ValueError:
        return None


def validate_budget_df(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Valida que cada fila tenga BL, BUDGET, MONTH y YEAR completos y válidos."""
    errors: list[str] = []
    for idx, row in df.iterrows():
        row_label = int(idx) + 2  # encabezado en fila 1
        missing_fields: list[str] = []

        if _is_missing(row.get("BL")):
            missing_fields.append("BL")
        if _coerce_budget(row.get("BUDGET")) is None:
            missing_fields.append("BUDGET")
        if _coerce_month(row.get("MONTH")) is None:
            missing_fields.append("MONTH")
        if _coerce_year(row.get("YEAR")) is None:
            missing_fields.append("YEAR")

        if missing_fields:
            bl = row.get("BL", "")
            month = row.get("MONTH", "")
            year = row.get("YEAR", "")
            errors.append(
                f"Fila {row_label} (BL={bl!r}, MONTH={month!r}, YEAR={year!r}): "
                f"falta(n) {', '.join(missing_fields)}"
            )

    return (len(errors) == 0, errors)


def normalize_budget_df(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte el archivo validado a tipos listos para persistir."""
    rows: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        bl = normalize_bl_name(str(row["BL"]).strip())
        budget = _coerce_budget(row["BUDGET"])
        month = _coerce_month(row["MONTH"])
        year = _coerce_year(row["YEAR"])
        if budget is None or month is None or year is None or not bl:
            continue
        rows.append({"bl": bl, "budget": budget, "month": month, "year": year})
    return pd.DataFrame(rows)


def upsert_budget_rows(df: pd.DataFrame, *, eng: Engine | None = None) -> int:
    """Inserta/actualiza solo las filas cargadas (clave BL + YEAR + MONTH)."""
    ensure_budget_schema(eng)
    normalized = normalize_budget_df(df)
    if normalized.empty:
        return 0

    db = eng or engine
    sql = text(
        """
        INSERT INTO budget (bl, budget, month, year, updated_at)
        VALUES (:bl, :budget, :month, :year, now())
        ON CONFLICT (bl, year, month)
        DO UPDATE SET
            budget = EXCLUDED.budget,
            updated_at = now()
        """
    )
    records = normalized.to_dict(orient="records")
    with db.begin() as conn:
        for record in records:
            conn.execute(sql, record)
    return len(records)


def load_budget_for_period(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> dict[str, float]:
    """Mapa BL → presupuesto para el mes/año del análisis."""
    db = eng or engine
    try:
        ensure_budget_schema(eng)
        sql = text(
            """
            SELECT bl, budget
            FROM budget
            WHERE year = :year AND month = :month
            """
        )
        with db.connect() as conn:
            rows = conn.execute(sql, {"year": year, "month": month}).mappings().all()
    except OperationalError:
        return {}
    except Exception:
        return {}

    result: dict[str, float] = {}
    for row in rows:
        bl = normalize_bl_name(str(row["bl"] or "").strip())
        budget = _coerce_budget(row.get("budget"))
        if bl and budget is not None:
            result[bl] = budget
    return result


def load_budget_periods(*, eng: Engine | None = None) -> list[tuple[int, int]]:
    """Meses distintos con presupuesto cargado, más reciente primero."""
    db = eng or engine
    try:
        ensure_budget_schema(eng)
        sql = text(
            """
            SELECT DISTINCT year, month
            FROM budget
            ORDER BY year DESC, month DESC
            """
        )
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except OperationalError:
        return []
    except Exception:
        return []
    return [(int(row["year"]), int(row["month"])) for row in rows]


def load_budget_refresh_stamp(*, eng: Engine | None = None) -> str:
    """Máximo ``updated_at`` de ``budget`` para invalidar caché al recargar presupuesto."""
    db = eng or engine
    try:
        ensure_budget_schema(eng)
        sql = text("SELECT COALESCE(MAX(updated_at)::text, '') AS stamp FROM budget")
        with db.connect() as conn:
            stamp = conn.execute(sql).scalar()
    except OperationalError:
        return ""
    except Exception:
        return ""
    return str(stamp or "").strip()


def load_budget_ytd_by_bl(
    *,
    year: int,
    through_month: int,
    eng: Engine | None = None,
) -> dict[str, float]:
    """Mapa BL → presupuesto acumulado de enero hasta ``through_month`` (inclusive)."""
    db = eng or engine
    month_cap = max(1, min(int(through_month), 12))
    try:
        ensure_budget_schema(eng)
        sql = text(
            """
            SELECT bl, SUM(budget) AS budget
            FROM budget
            WHERE year = :year
              AND month >= 1
              AND month <= :through_month
            GROUP BY bl
            """
        )
        with db.connect() as conn:
            rows = conn.execute(
                sql,
                {"year": int(year), "through_month": month_cap},
            ).mappings().all()
    except OperationalError:
        return {}
    except Exception:
        return {}

    result: dict[str, float] = {}
    for row in rows:
        bl = normalize_bl_name(str(row["bl"] or "").strip())
        budget = _coerce_budget(row.get("budget"))
        if bl and budget is not None:
            result[bl] = result.get(bl, 0.0) + budget
    return result


def _period_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def _column_period_base(col: str) -> str:
    for suffix in (
        EXECUTION_COLUMN_SUFFIX,
        INVOICED_COLUMN_SUFFIX,
        BUDGET_COLUMN_SUFFIX,
    ):
        if str(col).endswith(suffix):
            return str(col)[: -len(suffix)].strip()
    return str(col).strip()


def _column_type_order(col: str) -> int:
    name = str(col)
    if name.endswith(BUDGET_COLUMN_SUFFIX) or name in ("TOTAL", "TOTAL Budget"):
        return 0
    if name.endswith(INVOICED_COLUMN_SUFFIX) or name == "TOTAL Invoiced":
        return 1
    if name.endswith(EXECUTION_COLUMN_SUFFIX) or name == "TOTAL % Execution":
        return 2
    return 3


def _period_sort_key(col: str) -> tuple[int, int, int]:
    """Ordena columnas de periodo (Budget / Invoiced / % EXECUTION)."""
    base = _column_period_base(col)
    parts = base.split()
    if len(parts) != 2:
        return (0, 0, _column_type_order(col))
    try:
        month_num = list(calendar.month_abbr).index(parts[0])
    except ValueError:
        month_num = 0
    try:
        year_num = int(parts[1])
    except ValueError:
        year_num = 0
    return (year_num, month_num, _column_type_order(col))


def _apply_year_month_filters(
    df: pd.DataFrame,
    *,
    year_filter: str,
    month_filter: str,
    period_filter: str,
) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    if year_filter != "All":
        try:
            out = out[out["YEAR"] == int(year_filter)]
        except ValueError:
            pass
    allowed_months = _month_numbers_from_filters(
        month_filter=month_filter,
        period_filter=period_filter,
    )
    if allowed_months is not None:
        out = out[out["MONTH"].isin(allowed_months)]
    return out


def _reindex_income_bl_rows(pivot: pd.DataFrame) -> pd.DataFrame:
    if pivot.empty or "BL" not in pivot.columns:
        return pivot
    pivot = pivot.copy()
    pivot["BL"] = pivot["BL"].map(
        lambda v: normalize_bl_name(str(v)) if pd.notna(v) and str(v).strip() != "TOTAL" else v
    )
    pivot = pivot.set_index("BL")
    known_rows = [r for r in INCOME_ROWS if r in pivot.index]
    other_rows = [r for r in pivot.index if r not in INCOME_ROWS and r != "TOTAL"]
    if "TOTAL" in pivot.index:
        other_rows.append("TOTAL")
    pivot = pivot.reindex(known_rows + other_rows)
    pivot.index.name = "BL"
    return pivot.reset_index()


def _month_numbers_from_filters(
    *,
    month_filter: str,
    period_filter: str,
) -> set[int] | None:
    """None = todos los meses; set = meses permitidos."""
    month_map = {
        "January": 1,
        "February": 2,
        "March": 3,
        "April": 4,
        "May": 5,
        "June": 6,
        "July": 7,
        "August": 8,
        "September": 9,
        "October": 10,
        "November": 11,
        "December": 12,
    }
    if month_filter != "All":
        selected = month_map.get(month_filter)
        return {selected} if selected else None

    if period_filter != "All":
        quarter_map = {
            "Q1": {1, 2, 3},
            "Q2": {4, 5, 6},
            "Q3": {7, 8, 9},
            "Q4": {10, 11, 12},
        }
        return quarter_map.get(period_filter)

    return None


def load_budget_history_pivot(
    *,
    year_filter: str = "All",
    month_filter: str = "All",
    period_filter: str = "All",
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Vista histórica: filas BL, columnas por mes (horizontal)."""
    ensure_budget_schema(eng)
    db = eng or engine
    sql = text(
        """
        SELECT bl, budget, month, year
        FROM budget
        ORDER BY year, month, bl
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        rows = []

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(
        [
            {
                "BL": normalize_bl_name(str(r["bl"]).strip()),
                "BUDGET": budget,
                "MONTH": int(r["month"]),
                "YEAR": int(r["year"]),
            }
            for r in rows
            if (budget := _coerce_budget(r.get("budget"))) is not None
        ]
    )

    df = _apply_year_month_filters(
        df,
        year_filter=year_filter,
        month_filter=month_filter,
        period_filter=period_filter,
    )

    if df.empty:
        return pd.DataFrame()

    df["_period"] = df.apply(
        lambda r: _period_label(int(r["YEAR"]), int(r["MONTH"])),
        axis=1,
    )
    pivot = df.pivot_table(
        index="BL",
        columns="_period",
        values="BUDGET",
        aggfunc="sum",
    )

    pivot = pivot.reindex(sorted(pivot.columns, key=_period_sort_key), axis=1)
    pivot.columns = [f"{col}{BUDGET_COLUMN_SUFFIX}" for col in pivot.columns]
    return _reindex_income_bl_rows(pivot.reset_index())


def load_facturado_history_pivot(
    *,
    year_filter: str = "All",
    month_filter: str = "All",
    period_filter: str = "All",
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Vista histórica FACTURADO desde ``quickbooks_analytics`` por mes."""
    df = load_facturado_analytics_long(eng=eng)
    if df.empty:
        return pd.DataFrame()

    df = _apply_year_month_filters(
        df,
        year_filter=year_filter,
        month_filter=month_filter,
        period_filter=period_filter,
    )
    if df.empty:
        return pd.DataFrame()

    df["_period"] = df.apply(
        lambda r: _period_label(int(r["YEAR"]), int(r["MONTH"])),
        axis=1,
    )
    pivot = df.pivot_table(
        index="BL",
        columns="_period",
        values="FACTURADO",
        aggfunc="sum",
    )
    pivot = pivot.reindex(sorted(pivot.columns, key=_period_sort_key), axis=1)
    pivot.columns = [f"{col}{INVOICED_COLUMN_SUFFIX}" for col in pivot.columns]
    return _reindex_income_bl_rows(pivot.reset_index())


def _append_execution_columns(merged: pd.DataFrame) -> pd.DataFrame:
    """Calcula ``Jan 2026 % EXECUTION`` = Invoiced / Budget por periodo."""
    if merged.empty or "BL" not in merged.columns:
        return merged

    out = merged.copy()
    periods: set[str] = set()
    for col in out.columns:
        if str(col).endswith(BUDGET_COLUMN_SUFFIX):
            periods.add(_column_period_base(col))

    ordered = ["BL"]
    sorted_periods = sorted(periods, key=lambda p: _period_sort_key(f"{p}{BUDGET_COLUMN_SUFFIX}"))
    for period in sorted_periods:
        budget_col = f"{period}{BUDGET_COLUMN_SUFFIX}"
        invoiced_col = f"{period}{INVOICED_COLUMN_SUFFIX}"
        execution_col = f"{period}{EXECUTION_COLUMN_SUFFIX}"
        if budget_col in out.columns:
            ordered.append(budget_col)
        if invoiced_col in out.columns:
            ordered.append(invoiced_col)
        if budget_col in out.columns and invoiced_col in out.columns:
            budget_vals = pd.to_numeric(out[budget_col], errors="coerce").fillna(0)
            invoiced_vals = pd.to_numeric(out[invoiced_col], errors="coerce").fillna(0)
            out[execution_col] = 0.0
            mask = budget_vals > 0
            out.loc[mask, execution_col] = (invoiced_vals[mask] / budget_vals[mask]) * 100
            ordered.append(execution_col)

    trailing = [c for c in out.columns if c not in ordered]
    return out[ordered + trailing]


def merge_budget_and_facturado_history(
    budget: pd.DataFrame,
    facturado: pd.DataFrame,
) -> pd.DataFrame:
    """Combina pivots Budget e Invoiced por BL; añade % EXECUTION por mes."""
    if budget.empty and facturado.empty:
        return pd.DataFrame()
    if budget.empty:
        merged = facturado.copy()
    elif facturado.empty:
        merged = budget.copy()
    else:
        merged = budget.merge(facturado, on="BL", how="outer")
        merged = merged.fillna(0)

    return _append_execution_columns(merged)


def append_budget_pivot_totals(pivot: pd.DataFrame) -> pd.DataFrame:
    """Añade totales por fila/columna y % EXECUTION agregado."""
    if pivot.empty or "BL" not in pivot.columns:
        return pivot

    out = pivot.copy()
    value_cols = [c for c in out.columns if c != "BL"]
    budget_cols = [c for c in value_cols if str(c).endswith(BUDGET_COLUMN_SUFFIX)]
    invoiced_cols = [c for c in value_cols if str(c).endswith(INVOICED_COLUMN_SUFFIX)]
    execution_cols = [c for c in value_cols if str(c).endswith(EXECUTION_COLUMN_SUFFIX)]

    for col in value_cols:
        if col not in execution_cols:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    if budget_cols:
        out["TOTAL Budget"] = out[budget_cols].sum(axis=1)
    if invoiced_cols:
        out["TOTAL Invoiced"] = out[invoiced_cols].sum(axis=1)
    if budget_cols and invoiced_cols:
        total_budget = out["TOTAL Budget"]
        total_invoiced = out["TOTAL Invoiced"]
        out["TOTAL % Execution"] = 0.0
        mask = total_budget > 0
        out.loc[mask, "TOTAL % Execution"] = (
            total_invoiced[mask] / total_budget[mask]
        ) * 100

    sum_cols = [
        c
        for c in out.columns
        if c != "BL" and not str(c).endswith(EXECUTION_COLUMN_SUFFIX)
    ]
    totals = out[sum_cols].sum(numeric_only=True, min_count=1)
    total_row: dict[str, object] = {"BL": "TOTAL"}
    for col in sum_cols:
        total_row[col] = float(totals[col])
    if budget_cols and invoiced_cols:
        tb = float(total_row.get("TOTAL Budget", 0) or 0)
        ti = float(total_row.get("TOTAL Invoiced", 0) or 0)
        total_row["TOTAL % Execution"] = (ti / tb * 100) if tb > 0 else 0.0

    out = pd.concat([out, pd.DataFrame([total_row])], ignore_index=True)

    for col in execution_cols:
        period = _column_period_base(col)
        budget_col = f"{period}{BUDGET_COLUMN_SUFFIX}"
        invoiced_col = f"{period}{INVOICED_COLUMN_SUFFIX}"
        if budget_col in out.columns and invoiced_col in out.columns:
            b = pd.to_numeric(out[budget_col], errors="coerce").fillna(0)
            i = pd.to_numeric(out[invoiced_col], errors="coerce").fillna(0)
            out[col] = 0.0
            mask = b > 0
            out.loc[mask, col] = (i[mask] / b[mask]) * 100

    return out


def pending_budget_to_display(pending: pd.DataFrame) -> pd.DataFrame:
    """Convierte carga pendiente (BL, BUDGET, MONTH, YEAR) a tabla ancha con totales."""
    if pending.empty or "BL" not in pending.columns:
        return pending

    df = pending.copy()
    df["PERIOD"] = df.apply(
        lambda r: f"{calendar.month_abbr[int(r['MONTH'])]} {int(r['YEAR'])}",
        axis=1,
    )
    wide = df.pivot_table(index="BL", columns="PERIOD", values="BUDGET", aggfunc="sum")
    wide = wide.reset_index()
    if "BL" not in wide.columns:
        wide = wide.rename(columns={wide.columns[0]: "BL"})
    return format_budget_pivot_display(append_budget_pivot_totals(wide))


def build_budget_history_display(
    *,
    year_filter: str = "All",
    month_filter: str = "All",
    period_filter: str = "All",
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Historial HISTORY BUDGET: presupuesto por mes + FACTURADO (quickbooks_analytics)."""
    budget = load_budget_history_pivot(
        year_filter=year_filter,
        month_filter=month_filter,
        period_filter=period_filter,
        eng=eng,
    )
    facturado = load_facturado_history_pivot(
        year_filter=year_filter,
        month_filter=month_filter,
        period_filter=period_filter,
        eng=eng,
    )
    history = merge_budget_and_facturado_history(budget, facturado)
    if history.empty:
        return history
    return format_budget_pivot_display(append_budget_pivot_totals(history))


def format_budget_pivot_display(pivot: pd.DataFrame) -> pd.DataFrame:
    """Formatea montos sin decimales (separador de miles con punto)."""
    from utils.formatters import format_number

    if pivot.empty:
        return pivot

    out = pivot.copy()

    def _fmt(value: object) -> str:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return "0"
        try:
            return format_number(float(value), decimals=0)
        except (TypeError, ValueError):
            return str(value)

    def _fmt_pct(value: object) -> str:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return "0%"
        try:
            return f"{format_number(float(value), decimals=2)}%"
        except (TypeError, ValueError):
            return str(value)

    for col in out.columns:
        if col == "BL":
            continue
        if str(col).endswith(EXECUTION_COLUMN_SUFFIX):
            out[col] = out[col].map(_fmt_pct)
        else:
            out[col] = out[col].map(_fmt)
    return out
