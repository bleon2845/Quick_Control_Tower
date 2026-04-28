import pandas as pd
import numpy as np
import re
import unicodedata


def delete_columns(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """Delete specified columns from the DataFrame."""
    return df.drop(columns=columns, errors='ignore')

def new_column(df: pd.DataFrame, column_name: str, default_value) -> pd.DataFrame:
    """Add a new column with a default value to the DataFrame."""
    df[column_name] = default_value
    return df

def delete_duplicate_rows(df: pd.DataFrame, column_name: str, keep: str) -> pd.DataFrame:
    """Delete duplicate rows from the DataFrame based on a specific column."""
    return df.drop_duplicates(subset=[column_name], keep=keep)

def new_column_with_condition(df: pd.DataFrame, column_name: str, condition, value_if_true, value_if_false) -> pd.DataFrame:
    """Add a new column with a default value to the DataFrame."""
    df[column_name] = value_if_true.where(condition, value_if_false)
    return df

def update_column(df: pd.DataFrame, column_name: str, condition, new_value) -> pd.DataFrame:
    """Update an existing column with new values."""
    df.loc[condition, column_name] = new_value
    return df

def rename_columns(df: pd.DataFrame, columns_mapping: dict) -> pd.DataFrame:
    """Rename columns in the DataFrame based on a mapping dictionary."""
    return df.rename(columns=columns_mapping)

def order_columns(df: pd.DataFrame, column_name: str, ascending: bool) -> pd.DataFrame:
    """order the DataFrame by a specific column."""
    return df.sort_values(by=column_name, ascending=ascending)

def modify_register(df: pd.DataFrame, column_name: str, condition, position:int) -> pd.DataFrame:
    """Modify specific register in column"""
    df[column_name] = df[column_name].str.split(condition).str[position]
    return df

def change_to_datetime(df: pd.DataFrame, column_name: str, error: str = 'coerce') -> pd.DataFrame:
    """Convert a column to datetime format."""
    df[column_name] = pd.to_datetime(df[column_name], errors=error)
    return df

def uppercase_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Uppercase all DataFrame column names."""
    out = df.copy()
    out.columns = out.columns.astype(str).str.upper()
    return out

def add_days_process_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    creation = pd.to_datetime(df["CREATION_DATE"], errors="coerce").dt.normalize()
    despatch = pd.to_datetime(df["DESPATCH_DATE"], errors="coerce").dt.normalize()

    days = (despatch - creation).dt.days

    condition = creation.notna() & despatch.notna()

    df = new_column_with_condition(
        df,
        "DAYS_PROCESS",
        condition,
        days,
        None  # Check if None or 0
    )

    return df


def format_datetime_columns(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    df = df.copy()

    for col in columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce") \
                        .dt.strftime("%m/%d/%Y %I:%M %p")

    return df

def add_days_packed_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    creation = pd.to_datetime(df["CREATION_DATE"], errors="coerce").dt.normalize()
    packed = pd.to_datetime(df["PACKED_DATE"], errors="coerce").dt.normalize()

    days = (packed - creation).dt.days

    condition = creation.notna() & packed.notna()

    df = new_column_with_condition(
        df,
        "DAYS_PACKED",
        condition,
        days,
        None  # Check if None or 0
    )

    return df

def add_days_stage_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Change format and normalize dates
    despatch = pd.to_datetime(df["DESPATCH_DATE"], errors="coerce").dt.normalize()
    packed = pd.to_datetime(df["PACKED_DATE"], errors="coerce").dt.normalize()

    # Current date normalized
    today = pd.Timestamp.today().normalize()

    # Check order status for stage calculation
    status = df["ORDER_STATUS"].astype(str).str.upper().str.strip()

    # Initialize DAYS_STAGE column with None values
    df["DAYS_STAGE"] = None

    # Case 1: Status DESPATCHED
    condition_despatched = despatch.notna() & packed.notna()

    df.loc[condition_despatched, "DAYS_STAGE"] = (
        despatch[condition_despatched] - packed[condition_despatched]
    ).dt.days

    # Case 2: Orders in PICKED status (not dispatched but packed)
    condition_picked = (status == "PICKED") & packed.notna()

    df.loc[condition_picked, "DAYS_STAGE"] = (
        today - packed[condition_picked]
    ).dt.days

    return df

def add_otif_status_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "DAYS_PACKED" not in df.columns:
        raise ValueError("Column DAYS_PACKED not found")

    days_packed = pd.to_numeric(df["DAYS_PACKED"], errors="coerce")

    df["OTIF_STATUS"] = None
    df.loc[days_packed <= 2, "OTIF_STATUS"] = "Cumple"
    df.loc[days_packed > 2, "OTIF_STATUS"] = "Incumple"

    return df

# Funtions for canonical customer name
def normalize_customer_text(value: str) -> str:
    if pd.isna(value):
        return ""

    value = str(value).strip().upper()

    # quitar acentos
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("utf-8")

    # reemplazos comunes
    value = value.replace("&", " AND ")
    value = value.replace("-", " ")
    value = value.replace("_", " ")

    # quitar dobles espacios
    value = re.sub(r"\s+", " ", value).strip()

    return value

def canonical_customer_name(value: str) -> str:
    text = normalize_customer_text(value)

    # quitar números de tienda / site / branch / warehouse al final si aplica
    text_no_store = re.sub(r"\b(STORE|SHOP|SITE|WHSE|WAREHOUSE|DC)?\s*#?\d+\b", "", text).strip()
    text_no_store = re.sub(r"\s+", " ", text_no_store).strip()

    # reglas de homologación
    customer_rules = {
        "WALMART": [
            r"\bWAL\s?MART\b",
            r"\bWALMART\b",
        ],
        "LIDL": [
            r"\bLIDL\b",
        ],
        "TESCO": [
            r"\bTESCO\b",
        ],
        "SAINSBURYS": [
            r"\bSAINSBURY'?S\b",
        ],
        "ASDA": [
            r"\bASDA\b",
        ],
        "ALDI": [
            r"\bALDI\b",
        ],
        "COSTCO": [
            r"\bCOSTCO\b",
        ],
        "TARGET": [
            r"\bTARGET\b",
        ],
        "AMAZON": [
            r"\bAMAZON\b",
        ],
    }

    for canonical_name, patterns in customer_rules.items():
        for pattern in patterns:
            if re.search(pattern, text_no_store):
                return canonical_name

    # fallback: devolver nombre limpio sin número de tienda
    return text_no_store

def add_canonical_customer_column(df: pd.DataFrame,source_column: str = "COMPANY_NAME",target_column: str = "CUSTOMER_GROUP") -> pd.DataFrame:
    if source_column not in df.columns:
        raise ValueError(f"Column {source_column} not found")

    df = df.copy()
    df[target_column] = df[source_column].apply(canonical_customer_name)
    return df


# New functions for ASN analysis

# Funtions for datetime columns
def fix_day_first_mixed_datetime_columns(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    df = df.copy()

    def parse_day_first_mixed(value):
        if pd.isna(value):
            return pd.NaT

        value = str(value).strip()

        # Formato día/mes/año con AM/PM
        try:
            return pd.to_datetime(value, format="%d/%m/%Y %I:%M:%S %p")
        except Exception:
            pass

        # Formato día/mes/año en 24 horas
        try:
            return pd.to_datetime(value, format="%d/%m/%Y %H:%M:%S")
        except Exception:
            pass

        # Fallback robusto
        return pd.to_datetime(value, errors="coerce", dayfirst=True)

    for col in columns:
        if col in df.columns:
            df[col] = df[col].apply(parse_day_first_mixed)

    return df

# Funtions for API ASN datetime columns
def convert_api_asn_datetime_columns_to_mdy(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """
    Convert API ASN datetime columns to month/day/year datetime values.
    Keeps dtype as datetime64 for downstream filters/calculations.
    Missing columns are ignored.
    """
    df = df.copy()

    def parse_mixed_datetime(value):
        if pd.isna(value):
            return pd.NaT

        text = str(value).strip()
        if not text:
            return pd.NaT

        # First try generic parser for ISO/API formats.
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.notna(parsed):
            return parsed

        # Fallback for day-first formats that can arrive mixed.
        return pd.to_datetime(text, errors="coerce", dayfirst=True)

    for col in columns:
        if col in df.columns:
            df[col] = df[col].apply(parse_mixed_datetime)

    return df


# Funtions for business days difference
def add_business_days_diff_column(
    df: pd.DataFrame,
    new_column_name: str,
    end_date_column: str,
    start_date_column: str,
    fallback_start_date_column: str | None = None,
) -> pd.DataFrame:
    """
    Create a column with business-day difference:
    end_date_column - start_date_column (excluding Saturdays and Sundays).
    If start_date_column is empty/invalid, fallback_start_date_column is used.
    """
    if end_date_column not in df.columns:
        raise ValueError(f"Column {end_date_column} not found")
    if start_date_column not in df.columns:
        raise ValueError(f"Column {start_date_column} not found")
    if fallback_start_date_column and fallback_start_date_column not in df.columns:
        raise ValueError(f"Column {fallback_start_date_column} not found")

    out = df.copy()

    end_dates = pd.to_datetime(out[end_date_column], errors="coerce").dt.normalize()
    start_dates = pd.to_datetime(out[start_date_column], errors="coerce").dt.normalize()
    effective_start_dates = start_dates

    if fallback_start_date_column:
        fallback_start_dates = pd.to_datetime(
            out[fallback_start_date_column], errors="coerce"
        ).dt.normalize()
        effective_start_dates = start_dates.combine_first(fallback_start_dates)

    valid_mask = end_dates.notna() & effective_start_dates.notna()
    business_days = pd.Series(pd.NA, index=out.index, dtype="Int64")

    if valid_mask.any():
        start_np = effective_start_dates.loc[valid_mask].to_numpy(dtype="datetime64[D]")
        end_np = end_dates.loc[valid_mask].to_numpy(dtype="datetime64[D]")

        # np.busday_count excludes weekend days (Mon-Fri are business days).
        business_days.loc[valid_mask] = np.busday_count(start_np, end_np).astype("int64")

    out[new_column_name] = business_days
    return out

# Funtions for calculating on time status
def add_on_time_status_column(
    df: pd.DataFrame,
    source_days_column: str,
    target_column: str,
    threshold_days: int = 2,
    type_column: str = "TYPE",
    thresholds_by_type: dict | None = None,
) -> pd.DataFrame:
    """
    Create ON_TIME status based on a days-difference column.
    If TYPE exists and thresholds_by_type is provided:
    - uses the configured threshold per TYPE value (case-insensitive)
    - if TYPE is not configured, uses threshold_days
    Otherwise, fallback threshold_days is used for all rows.
    """
    if source_days_column not in df.columns:
        raise ValueError(f"Column {source_days_column} not found")

    out = df.copy()
    days_values = pd.to_numeric(out[source_days_column], errors="coerce")
    out[target_column] = None

    if type_column in out.columns and thresholds_by_type:
        type_values = out[type_column].astype("string").str.upper().str.strip()
        normalized_thresholds = {
            str(type_name).upper().strip(): int(threshold)
            for type_name, threshold in thresholds_by_type.items()
        }
        row_thresholds = type_values.map(normalized_thresholds).fillna(threshold_days).astype(float)
        out.loc[days_values <= row_thresholds, target_column] = "On Time"
        out.loc[days_values > row_thresholds, target_column] = "Late"
    else:
        out.loc[days_values <= threshold_days, target_column] = "On Time"
        out.loc[days_values > threshold_days, target_column] = "Late"

    return out


def add_type_from_poreference_column(
    df: pd.DataFrame,
    source_column: str = "POREFERENCE",
    target_column: str = "TYPE",
) -> pd.DataFrame:
    """
    Create TYPE column from POREFERENCE content:
    - contains RETURN / RETURNS / RETORNOS -> RETURN
    - otherwise -> NORMAL
    """
    if source_column not in df.columns:
        raise ValueError(f"Column {source_column} not found")

    out = df.copy()
    source_values = out[source_column].astype("string").fillna("")
    pattern = r"\b(RETURN|RETURNS|RETORNOS)\b"
    is_return = source_values.str.contains(pattern, case=False, regex=True, na=False)
    out[target_column] = np.where(is_return, "RETURN", "NORMAL")
    return out
