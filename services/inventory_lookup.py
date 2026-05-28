"""Carga de inventario, maestros de pistoleo y búsqueda por ubicación + SKU."""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from services.loader import load_csv, normalize_columns

_PALLET_COLUMN_CANDIDATES = (
    "PALLET",
    "PALLET_ID",
    "PALLETCODE",
)

_SKU_COLUMN_CANDIDATES = (
    "SKU",
    "ITEM_SKU",
    "PRODUCT_CODE",
)

_QUANTITY_COLUMN_CANDIDATES = (
    "UNITS",
    "QUANTITY",
    "QTY",
)

_FROM_LOCATION_COLUMN_CANDIDATES = (
    "FROM_LOCATION",
    "FROM_LOCATION_",
)

_DESCRIPTION_COLUMN_CANDIDATES = (
    "DESCRIPTION",
    "DESC",
    "PRODUCT_DESCRIPTION",
)

PALLET_CODE_PREFIX = "LP"

_REQUIRED_COLUMNS = (
    "USER",
    "PALLET",
    "FROM_LOCATION",
    "TO_LOCATION_(TRANSFER)",
    "TRANSFER",
    "SKU",
    "DESCRIPTION",
    "TYPE",
    "CASES",
    "UNITS",
    "PALLETQTY",
)


def load_master_list_excel(file_bytes: bytes) -> set[str]:
    """Lee Excel de una sola columna con el listado permitido al pistolear."""
    raw = pd.read_excel(io.BytesIO(file_bytes), header=None)
    if raw.empty or raw.shape[1] < 1:
        raise ValueError("El archivo debe tener una columna con valores.")

    values: set[str] = set()
    for value in raw.iloc[:, 0]:
        normalized = normalize_scan_value(value)
        if normalized:
            values.add(normalized)
    if not values:
        raise ValueError("No se encontraron códigos en la primera columna.")
    return values


def build_master_scan_catalog(
    *,
    locations: set[str] | None = None,
    skus: set[str] | None = None,
) -> dict[str, set[str]]:
    return {
        "locations": set(locations or set()),
        "skus": set(skus or set()),
    }


INVENTORY_FILE_COLUMNS: tuple[str, ...] = (
    "LOCATION",
    "SKU",
    "CASES",
    "UNITS",
    "PALLET_QTY",
)

LOCATION_COLUMN = "LOCATION"
SKU_COLUMN = "SKU"
CASES_COLUMN = "CASES"
UNITS_COLUMN = "UNITS"
PALLET_QTY_COLUMN = "PALLET_QTY"


def validate_inventory_file_columns(df: pd.DataFrame) -> None:
    """El archivo debe traer LOCATION, SKU, CASES, UNITS, PALLET QTY (normalizado a PALLET_QTY)."""
    missing = [col for col in INVENTORY_FILE_COLUMNS if col not in df.columns]
    if missing:
        friendly = ", ".join(
            "PALLET QTY" if col == "PALLET_QTY" else col for col in missing
        )
        raise ValueError(f"Faltan columnas requeridas: {friendly}")


def prepare_inventory_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Valida columnas y deja solo las requeridas."""
    validate_inventory_file_columns(df)
    return df[list(INVENTORY_FILE_COLUMNS)].copy()


def build_scan_catalog_from_inventory(df: pd.DataFrame) -> dict[str, set[str]]:
    """Ubicaciones y SKU permitidos al pistolear, desde el mismo archivo cargado."""
    return build_master_scan_catalog(
        locations=_column_value_set(df, LOCATION_COLUMN),
        skus=_column_value_set(df, SKU_COLUMN),
    )


def load_inventory_file(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    """Lee CSV o Excel y normaliza nombres de columnas."""
    lower_name = file_name.lower()
    if lower_name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(file_bytes))
    elif lower_name.endswith(".csv"):
        df = load_csv(file_bytes)
    else:
        raise ValueError("Formato no soportado. Use CSV o Excel (.xlsx, .xls).")

    if df.empty:
        raise ValueError("El archivo está vacío.")

    return normalize_columns(df)


def _pick_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    col_set = set(columns)
    for candidate in candidates:
        if candidate in col_set:
            return candidate
    return None


def detect_inventory_columns(df: pd.DataFrame) -> dict[str, str | None]:
    """Sugiere columnas clave para flujo de pistoleo por pallet."""
    columns = list(df.columns)
    pallet_col = _pick_column(columns, _PALLET_COLUMN_CANDIDATES)
    sku_col = _pick_column(columns, _SKU_COLUMN_CANDIDATES)
    qty_col = _pick_column(columns, _QUANTITY_COLUMN_CANDIDATES)
    from_location_col = _pick_column(columns, _FROM_LOCATION_COLUMN_CANDIDATES)
    description_col = _pick_column(columns, _DESCRIPTION_COLUMN_CANDIDATES)

    return {
        "pallet_column": pallet_col,
        "sku_column": sku_col,
        "quantity_column": qty_col,
        "from_location_column": from_location_col,
        "description_column": description_col,
    }


def normalize_scan_value(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    if text.endswith(".0") and text[:-2].isdigit():
        return text[:-2]
    return text


def _pallet_match(stored: str, needle: str) -> bool:
    return stored == needle


def _column_value_set(df: pd.DataFrame, column: str) -> set[str]:
    if column not in df.columns:
        return set()
    return {
        normalized
        for normalized in (normalize_scan_value(value) for value in df[column])
        if normalized
    }


def is_valid_pallet_format(scanned: str) -> bool:
    """El LP debe comenzar con el prefijo ``LP`` (p. ej. LP00001683)."""
    return normalize_scan_value(scanned).startswith(PALLET_CODE_PREFIX)


def build_scan_catalog(
    df: pd.DataFrame,
    *,
    location_column: str = "FROM_LOCATION",
    pallet_column: str = "PALLET",
    sku_column: str = "SKU",
) -> dict[str, set[str]]:
    """Valores permitidos al pistolear, derivados del archivo cargado."""
    all_pallets = _column_value_set(df, pallet_column)
    return {
        "locations": _column_value_set(df, location_column),
        "skus": _column_value_set(df, sku_column),
        "pallets": {code for code in all_pallets if code.startswith(PALLET_CODE_PREFIX)},
    }


def validate_scanned_location(scanned: str, catalog: dict[str, set[str]]) -> tuple[bool, str | None]:
    needle = normalize_scan_value(scanned)
    if needle in catalog.get("locations", set()):
        return True, None
    return False, f"Ubicación **{scanned}** no está en el archivo de inventario."


def validate_scanned_sku(scanned: str, catalog: dict[str, set[str]]) -> tuple[bool, str | None]:
    needle = normalize_scan_value(scanned)
    if needle in catalog.get("skus", set()):
        return True, None
    return False, f"SKU **{scanned}** no está en el archivo de inventario."


def _exact_match_series(series: pd.Series, needle: str) -> pd.Series:
    normalized = series.map(normalize_scan_value)
    return normalized.map(lambda value: _pallet_match(value, needle))


def lookup_pallet(
    df: pd.DataFrame,
    scanned: str,
    *,
    pallet_column: str,
) -> dict[str, Any] | None:
    """Busca una fila por PALLET (coincidencia exacta normalizada)."""
    if df.empty or not scanned.strip():
        return None

    needle = normalize_scan_value(scanned)
    mask = _exact_match_series(df[pallet_column], needle)
    matches = df.loc[mask]

    if matches.empty:
        return None

    return matches.iloc[0].to_dict()


def lookup_inventory_row_by_location_sku(
    df: pd.DataFrame,
    *,
    location: str,
    sku: str,
    location_column: str = LOCATION_COLUMN,
    sku_column: str = SKU_COLUMN,
) -> dict[str, Any] | None:
    """Busca fila por ubicación + SKU (coincidencia exacta)."""
    if df.empty or not (location.strip() and sku.strip()):
        return None

    loc_needle = normalize_scan_value(location)
    sku_needle = normalize_scan_value(sku)

    mask = _exact_match_series(df[location_column], loc_needle) & _exact_match_series(
        df[sku_column], sku_needle
    )
    matches = df.loc[mask]
    if matches.empty:
        return None
    return matches.iloc[0].to_dict()


def lookup_inventory_row(
    df: pd.DataFrame,
    *,
    location: str,
    pallet: str,
    sku: str,
    location_column: str = "FROM_LOCATION",
    pallet_column: str = "PALLET",
    sku_column: str = "SKU",
) -> dict[str, Any] | None:
    """Compatibilidad: búsqueda con LP (preferir ``lookup_inventory_row_by_location_sku``)."""
    if not pallet.strip():
        return lookup_inventory_row_by_location_sku(
            df,
            location=location,
            sku=sku,
            location_column=location_column,
            sku_column=sku_column,
        )
    if df.empty or not (location.strip() and pallet.strip() and sku.strip()):
        return None

    loc_needle = normalize_scan_value(location)
    pallet_needle = normalize_scan_value(pallet)
    sku_needle = normalize_scan_value(sku)

    mask = (
        _exact_match_series(df[location_column], loc_needle)
        & _exact_match_series(df[pallet_column], pallet_needle)
        & _exact_match_series(df[sku_column], sku_needle)
    )
    matches = df.loc[mask]
    if matches.empty:
        return None
    return matches.iloc[0].to_dict()


def ensure_inventory_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Garantiza columnas esperadas; crea las faltantes vacías."""
    out = df.copy()
    for col in _REQUIRED_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    return out


def export_scanned_rows_to_documents(df_scanned: pd.DataFrame) -> Path:
    """Exporta los pallets registrados a Documents del usuario."""
    documents_dir = Path.home() / "Documents"
    documents_dir.mkdir(parents=True, exist_ok=True)
    filename = f"inventory_scanned_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    target = documents_dir / filename
    df_scanned.to_csv(target, index=False, encoding="utf-8-sig")
    return target
