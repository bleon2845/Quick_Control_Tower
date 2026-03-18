import io
import pandas as pd


REQUIRED_COLUMNS = [
    "Order Number",
    "Order Status",
    "At New Date",
    "Despatch Date",
    "Total Items",
    "Company Name",
    "FirstName",
    "Address 1",
    "Town",
    "County",
    "Delivery Notes",
    "Courier Service",
    "Channel",
    "ClientShortName",
    "Mintsoft Order Id",
    "Required Despatch Date",
    "Tracking Number",
]


def read_csv_with_fallback_encodings(file_bytes: bytes) -> pd.DataFrame:
    encodings_to_try = ["utf-8", "latin-1", "cp1252"]
    last_error = None

    for encoding in encodings_to_try:
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception as error:
            last_error = error

    raise ValueError(f"Error reading CSV file. Last error: {last_error}")


def normalize_column_name(column: str) -> str:
    return " ".join(str(column).strip().lower().split())


def validate_required_columns(dataframe: pd.DataFrame) -> dict:
    current_columns_map = {
        normalize_column_name(column): column
        for column in dataframe.columns
    }

    required_columns_map = {
        normalize_column_name(column): column
        for column in REQUIRED_COLUMNS
    }

    missing_columns = [
        original_required
        for normalized_required, original_required in required_columns_map.items()
        if normalized_required not in current_columns_map
    ]

    extra_columns = [
        original_current
        for normalized_current, original_current in current_columns_map.items()
        if normalized_current not in required_columns_map
    ]

    return {
        "is_valid": len(missing_columns) == 0,
        "missing_columns": missing_columns,
        "extra_columns": extra_columns,
    }


def compute_basic_metrics(dataframe: pd.DataFrame) -> dict:
    return {
        "rows": int(dataframe.shape[0]),
        "columns": int(dataframe.shape[1]),
        "missing_values": int(dataframe.isna().sum().sum()),
        "duplicates": int(dataframe.duplicated().sum()),
    }


def build_schema_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "column_name": dataframe.columns,
        "dtype": [str(dtype) for dtype in dataframe.dtypes],
        "null_count": dataframe.isna().sum().values,
        "null_percentage": (
            (dataframe.isna().sum() / len(dataframe)) * 100
        ).round(2).values if len(dataframe) > 0 else 0,
    })