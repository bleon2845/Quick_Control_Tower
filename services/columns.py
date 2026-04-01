import pandas as pd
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