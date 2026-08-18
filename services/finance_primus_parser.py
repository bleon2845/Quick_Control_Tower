"""Lectura y agregación del archivo Primus para INGRESO INTERSTATE LTL y FTL."""

from __future__ import annotations

import io
import unicodedata
from typing import Any

import pandas as pd

from services.finance_bl_lines import BL_FTL, BL_LTL

ROW_INTERSTATE_LTL = BL_LTL
ROW_INTERSTATE_FTL = BL_FTL
COL_APROBADO = "APROBADO NO FACTURADO"
COL_EN_EJECUCION = "EN EJECUCIÓN"
COL_COLUMNA_RESUMEN = "Columna resumen"

COL_BILLTO_AMOUNT = "BillTo Amount"
COL_CURRENT_STATUS = "Current Status"
COL_MODE = "Mode"

MODE_LTL = "LTL"
MODE_FULL_TRUCKLOAD = "FULL TRUCKLOAD"

STATUS_READY_TO_INVOICE = "READY TO INVOICE"
STATUS_EXCLUDED = frozenset(
    {
        "INVOICED",
        "CANCELED",
        "CANCELED BY CARRIER",
        "CANCELLED",
        "CANCELLED BY CARRIER",
    }
)


def _decode_bytes(file_bytes: bytes) -> str:
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return file_bytes.decode("utf-8", errors="replace")


def _normalize_text(value: Any) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(text.split())


def _normalize_status(value: Any) -> str:
    return _normalize_text(value)


def _normalize_mode(value: Any) -> str:
    return _normalize_text(value)


def _normalize_column_name(value: Any) -> str:
    return str(value or "").strip()


def parse_billto_amount(value: Any) -> float | None:
    """
    Convierte montos con separador decimal ``.`` a formato con ``,`` y parsea a float.
    Ej.: ``3269.36`` → 3269.36
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip().replace("$", "").replace(" ", "")
    if not text:
        return None

    if "," not in text and "." in text:
        dot_idx = text.rfind(".")
        if len(text) - dot_idx - 1 == 2:
            text = f"{text[:dot_idx]},{text[dot_idx + 1:]}"
        else:
            text = text.replace(".", ",")

    if "," in text:
        if text.count(",") == 1 and text.count(".") == 0:
            text = text.replace(",", ".")
        else:
            text = text.replace(".", "").replace(",", ".")

    try:
        return float(text)
    except ValueError:
        return None


def _grid_from_single_line_commas(text: str) -> pd.DataFrame:
    """Archivo en una o pocas líneas separadas por comas."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows: list[list[str]] = []
    for line in lines:
        rows.append([cell.strip() for cell in line.split(",")])
    max_cols = max(len(row) for row in rows)
    normalized = [row + [""] * (max_cols - len(row)) for row in rows]
    return pd.DataFrame(normalized, dtype=str)


def _read_primus_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes), header=None, dtype=str)

    text = _decode_bytes(file_bytes)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) <= 3 and any("," in ln for ln in lines):
        return _grid_from_single_line_commas(text)

    buffer = io.BytesIO(file_bytes)
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            buffer.seek(0)
            return pd.read_csv(buffer, header=None, dtype=str, encoding=encoding)
        except Exception:
            continue
    buffer.seek(0)
    return pd.read_csv(buffer, header=None, dtype=str, encoding="utf-8", errors="replace")


def parse_primus_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    """
    1) Detecta CSV en una línea (comas) o lectura tabular normal.
    2) Elimina la primera fila; encabezados en la segunda.
    """
    grid = _read_primus_grid(file_bytes, filename=filename)
    if grid.empty or len(grid) < 2:
        raise ValueError("El archivo Primus debe tener al menos dos filas (descartar + encabezados).")

    grid = grid.drop(index=0).reset_index(drop=True)
    header = [_normalize_column_name(col) for col in grid.iloc[0].tolist()]
    data = grid.iloc[1:].copy()
    data.columns = header
    data = data.reset_index(drop=True)
    return data


def _require_columns(df: pd.DataFrame) -> None:
    missing = [
        col
        for col in (COL_BILLTO_AMOUNT, COL_CURRENT_STATUS, COL_MODE)
        if col not in df.columns
    ]
    if missing:
        found = ", ".join(df.columns.astype(str).tolist())
        raise ValueError(
            f"Faltan columnas en Primus: {', '.join(missing)}. Columnas detectadas: {found}"
        )


def filter_primus_rows_by_status(df: pd.DataFrame) -> pd.DataFrame:
    """Excluye INVOICED, CANCELED y CANCELED BY CARRIER en Current Status."""
    working = df.copy()
    working[COL_CURRENT_STATUS] = working[COL_CURRENT_STATUS].map(_normalize_status)
    mask = ~working[COL_CURRENT_STATUS].isin(STATUS_EXCLUDED)
    return working.loc[mask].copy()


def _filter_primus_rows_by_mode(df: pd.DataFrame, mode: str) -> pd.DataFrame:
    """Excluye INVOICED/CANCELED BY CARRIER y conserva solo el ``Mode`` indicado."""
    _require_columns(df)
    working = filter_primus_rows_by_status(df)
    working[COL_MODE] = working[COL_MODE].map(_normalize_mode)
    return working.loc[working[COL_MODE] == mode].copy()


def filter_primus_rows_ltl(df: pd.DataFrame) -> pd.DataFrame:
    """Excluye estados cancelados/facturados y conserva solo filas con Mode = LTL."""
    return _filter_primus_rows_by_mode(df, MODE_LTL)


def filter_primus_rows_ftl(df: pd.DataFrame) -> pd.DataFrame:
    """Excluye estados cancelados/facturados y conserva solo filas con Mode = FULL TRUCKLOAD."""
    return _filter_primus_rows_by_mode(df, MODE_FULL_TRUCKLOAD)


def filter_primus_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Alias de ``filter_primus_rows_ltl`` (compatibilidad)."""
    return filter_primus_rows_ltl(df)


def _assign_columna_resumen(filtered: pd.DataFrame) -> pd.DataFrame:
    ready_mask = filtered[COL_CURRENT_STATUS] == STATUS_READY_TO_INVOICE
    filtered[COL_COLUMNA_RESUMEN] = COL_EN_EJECUCION
    filtered.loc[ready_mask, COL_COLUMNA_RESUMEN] = COL_APROBADO
    return filtered


def _build_primus_mode_validation_detail(
    df: pd.DataFrame,
    *,
    mode: str,
    row_bl: str,
) -> pd.DataFrame:
    filtered = _filter_primus_rows_by_mode(df, mode).copy()
    if filtered.empty:
        return filtered
    filtered["BillTo Amount (num)"] = filtered[COL_BILLTO_AMOUNT].map(parse_billto_amount)
    filtered = filtered[filtered["BillTo Amount (num)"].notna()].copy()
    if filtered.empty:
        return filtered
    filtered = _assign_columna_resumen(filtered)
    filtered["Fila resumen (BL)"] = row_bl
    return filtered.drop(columns=["_amount"], errors="ignore")


def build_primus_validation_detail(df: pd.DataFrame) -> pd.DataFrame:
    """Filas Primus LTL y FULL TRUCKLOAD usadas en el resumen, con columna destino en la matriz."""
    _require_columns(df)
    parts: list[pd.DataFrame] = []
    for mode, row_bl in (
        (MODE_LTL, ROW_INTERSTATE_LTL),
        (MODE_FULL_TRUCKLOAD, ROW_INTERSTATE_FTL),
    ):
        part = _build_primus_mode_validation_detail(df, mode=mode, row_bl=row_bl)
        if not part.empty:
            parts.append(part)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def build_primus_contribution_summary(detail: pd.DataFrame) -> pd.DataFrame:
    """Totales Primus por fila/columna del resumen (antes de aplicar a la matriz)."""
    columns = ["Fila resumen (BL)", COL_COLUMNA_RESUMEN, "Total BillTo Amount"]
    if detail.empty:
        return pd.DataFrame(columns=columns)
    return (
        detail.groupby(["Fila resumen (BL)", COL_COLUMNA_RESUMEN], dropna=False)[
            "BillTo Amount (num)"
        ]
        .sum(min_count=1)
        .reset_index()
        .rename(columns={"BillTo Amount (num)": "Total BillTo Amount"})
    )


def build_primus_analytics_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Resumen agregado por Mode, Current Status y Columna resumen
    (APROBADO NO FACTURADO / EN EJECUCIÓN) con suma de BillTo Amount.
    """
    columns = [COL_MODE, COL_CURRENT_STATUS, COL_COLUMNA_RESUMEN, "billto_amount", "row_count"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    _require_columns(df)
    filtered = filter_primus_rows_by_status(df).copy()
    filtered[COL_MODE] = filtered[COL_MODE].map(_normalize_mode)
    filtered["billto_amount"] = filtered[COL_BILLTO_AMOUNT].map(parse_billto_amount)
    filtered = filtered[filtered["billto_amount"].notna()].copy()
    if filtered.empty:
        return pd.DataFrame(columns=columns)

    filtered = _assign_columna_resumen(filtered)
    grouped = (
        filtered.groupby([COL_MODE, COL_CURRENT_STATUS, COL_COLUMNA_RESUMEN], dropna=False)
        .agg(billto_amount=("billto_amount", "sum"), row_count=("billto_amount", "count"))
        .reset_index()
    )
    return grouped[columns]


def _sum_parsed_amounts(series: pd.Series) -> float:
    """Suma montos parseados; vacío o inválido → 0.0 (evita float('') en sumas vacías)."""
    if series is None or series.empty:
        return 0.0
    total = pd.to_numeric(series, errors="coerce").sum(min_count=1)
    if total is None or (isinstance(total, float) and pd.isna(total)):
        return 0.0
    return float(total)


def _summarize_primus_mode_for_income_matrix(df: pd.DataFrame, mode: str) -> tuple[float, float]:
    """
    Totales Primus por modo hacia la matriz de ingresos.

  - Excluye ``INVOICED``, ``CANCELED`` y ``CANCELED BY CARRIER``.
  - ``READY TO INVOICE`` → APROBADO NO FACTURADO (APPROVED – PENDING INVOICING).
  - Cualquier otro estado válido → EN EJECUCIÓN (IN PROGRESS).
    """
    filtered = _filter_primus_rows_by_mode(df, mode).copy()
    filtered["_amount"] = pd.to_numeric(
        filtered[COL_BILLTO_AMOUNT].map(parse_billto_amount),
        errors="coerce",
    )
    filtered = filtered[filtered["_amount"].notna()].copy()

    ready_mask = filtered[COL_CURRENT_STATUS] == STATUS_READY_TO_INVOICE
    aprobado = _sum_parsed_amounts(filtered.loc[ready_mask, "_amount"])
    en_ejecucion = _sum_parsed_amounts(filtered.loc[~ready_mask, "_amount"])
    return aprobado, en_ejecucion


def summarize_primus_for_income_matrix(df: pd.DataFrame) -> tuple[float, float]:
    """
    Returns:
        (aprobado_no_facturado, en_ejecucion) para INGRESO INTERSTATE LTL (Mode = LTL).
    """
    _require_columns(df)
    return _summarize_primus_mode_for_income_matrix(df, MODE_LTL)


def summarize_primus_ftl_for_income_matrix(df: pd.DataFrame) -> tuple[float, float]:
    """
    Returns:
        (aprobado_no_facturado, en_ejecucion) para INGRESO INTERSTATE FTL (Mode = FULL TRUCKLOAD).
    """
    _require_columns(df)
    return _summarize_primus_mode_for_income_matrix(df, MODE_FULL_TRUCKLOAD)
