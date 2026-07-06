"""Detección y lectura de exportaciones tipo registro (QuickBooks / similar)."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

# Encabezados esperados en la fila de títulos (misma fila, columnas no necesariamente contiguas).
FINANCE_REGISTER_HEADERS: tuple[str, ...] = (
    "Date",
    "Transaction Type",
    "Num",
    "Name",
    "Memo/Description",
    "Account",
    "Split",
    "Amount",
    "Balance",
)

# Filas en blanco típicas entre encabezado y primera transacción.
DEFAULT_DATA_ROW_OFFSET = 2

_MAX_HEADER_SCAN_ROWS = 250

_HEADER_ALIASES: dict[str, str] = {
    "date": "Date",
    "transaction date": "Date",
    "transaction type": "Transaction Type",
    "num": "Num",
    "name": "Name",
    "memo/description": "Memo/Description",
    "memo / description": "Memo/Description",
    "memo": "Memo/Description",
    "description": "Memo/Description",
    "account": "Account",
    "full name": "Account",
    "account name": "Account",
    "split": "Split",
    "item split account": "Split",
    "amount": "Amount",
    "balance": "Balance",
}


@dataclass(frozen=True)
class FinanceRegisterParseResult:
    dataframe: pd.DataFrame
    header_row: int
    data_start_row: int
    data_end_row: int
    column_indices: dict[str, int]


def _normalize_header_label(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _header_lookup_key(label: str) -> str:
    return _normalize_header_label(label).lower()


def _resolve_canonical_header(label: str) -> str | None:
    key = _header_lookup_key(label)
    if not key:
        return None
    if key in _HEADER_ALIASES:
        return _HEADER_ALIASES[key]
    for canonical in FINANCE_REGISTER_HEADERS:
        if key == _header_lookup_key(canonical):
            return canonical
    return None


def _cell_is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return str(value).strip() == ""


def _looks_like_date(value: Any) -> bool:
    if _cell_is_empty(value):
        return False
    if isinstance(value, pd.Timestamp):
        return True
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Seriales de fecha Excel (aprox. 1990–2100).
        if 20000 <= float(value) <= 80000:
            return True
    parsed = pd.to_datetime(value, errors="coerce", dayfirst=False)
    return pd.notna(parsed)


def load_raw_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    """Carga el archivo sin encabezado para escanear la cuadrícula completa."""
    name = (filename or "").lower()
    buffer = io.BytesIO(file_bytes)
    if name.endswith(".csv"):
        last_error: Exception | None = None
        for encoding in ("utf-8", "latin-1", "cp1252"):
            try:
                buffer.seek(0)
                return pd.read_csv(
                    buffer,
                    header=None,
                    dtype=object,
                    encoding=encoding,
                    keep_default_na=False,
                )
            except Exception as error:
                last_error = error
        raise ValueError(f"No se pudo leer el CSV: {last_error}")
    return pd.read_excel(buffer, header=None, dtype=object)


def find_header_row_and_columns(raw: pd.DataFrame) -> tuple[int, dict[str, int]]:
    """Localiza la fila y el índice de columna de cada encabezado requerido."""
    if raw.empty:
        raise ValueError("El archivo está vacío.")

    scan_limit = min(len(raw), _MAX_HEADER_SCAN_ROWS)
    required = set(FINANCE_REGISTER_HEADERS)

    for row_idx in range(scan_limit):
        row = raw.iloc[row_idx]
        found: dict[str, int] = {}
        for col_idx, cell in enumerate(row):
            canonical = _resolve_canonical_header(_normalize_header_label(cell))
            if canonical and canonical not in found:
                found[canonical] = col_idx
        if required.issubset(found.keys()):
            return row_idx, found

    raise ValueError(
        "No se encontró una fila con todos los encabezados: "
        + ", ".join(FINANCE_REGISTER_HEADERS)
    )


def _find_data_start_row(
    raw: pd.DataFrame,
    *,
    header_row: int,
    date_col: int,
) -> int:
    """Primera fila de datos: por defecto 2 filas bajo el encabezado; si no hay fecha, busca cerca."""
    preferred = header_row + DEFAULT_DATA_ROW_OFFSET
    if preferred < len(raw) and _looks_like_date(raw.iloc[preferred, date_col]):
        return preferred

    for offset in range(1, 8):
        candidate = header_row + offset
        if candidate >= len(raw):
            break
        if _looks_like_date(raw.iloc[candidate, date_col]):
            return candidate

    raise ValueError(
        "No se encontraron filas de datos con fecha válida después del encabezado."
    )


def _find_data_end_row(
    raw: pd.DataFrame,
    *,
    data_start_row: int,
    date_col: int,
) -> int:
    """Última fila con valor en la columna Date (referencia para todas las columnas)."""
    last_row = data_start_row - 1
    for row_idx in range(data_start_row, len(raw)):
        if _looks_like_date(raw.iloc[row_idx, date_col]):
            last_row = row_idx
    if last_row < data_start_row:
        raise ValueError("No hay transacciones con fecha en el rango detectado.")
    return last_row


def _extract_register_dataframe(
    raw: pd.DataFrame,
    *,
    data_start_row: int,
    data_end_row: int,
    column_indices: dict[str, int],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for row_idx in range(data_start_row, data_end_row + 1):
        record = {
            header: raw.iloc[row_idx, column_indices[header]]
            for header in FINANCE_REGISTER_HEADERS
        }
        rows.append(record)

    df = pd.DataFrame(rows, columns=list(FINANCE_REGISTER_HEADERS))
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    for money_col in ("Amount", "Balance"):
        df[money_col] = pd.to_numeric(
            df[money_col].astype(str).str.replace(",", "", regex=False),
            errors="coerce",
        )
    return df


def parse_finance_register(file_bytes: bytes, *, filename: str) -> FinanceRegisterParseResult:
    """
    Detecta encabezados en cualquier columna, salta ~2 filas en blanco y lee hasta
    la última fila con fecha en la columna Date.
    """
    raw = load_raw_grid(file_bytes, filename=filename)
    header_row, column_indices = find_header_row_and_columns(raw)
    date_col = column_indices["Date"]
    data_start_row = _find_data_start_row(
        raw, header_row=header_row, date_col=date_col
    )
    data_end_row = _find_data_end_row(
        raw, data_start_row=data_start_row, date_col=date_col
    )
    dataframe = _extract_register_dataframe(
        raw,
        data_start_row=data_start_row,
        data_end_row=data_end_row,
        column_indices=column_indices,
    )
    return FinanceRegisterParseResult(
        dataframe=dataframe,
        header_row=header_row,
        data_start_row=data_start_row,
        data_end_row=data_end_row,
        column_indices=column_indices,
    )
