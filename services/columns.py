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
def convert_api_datetime_columns_to_mdy(
    df: pd.DataFrame,
    columns: list,
    subtract_hours: int = 6,
) -> pd.DataFrame:
    """
    Convert API ASN datetime columns to month/day/year datetime values.
    Keeps dtype as datetime64 for downstream filters/calculations.
    Missing columns are ignored.
    """
    df = df.copy()

    def to_naive_timestamp(value):
        if pd.isna(value):
            return pd.NaT
        if isinstance(value, pd.Timestamp) and value.tzinfo is not None:
            return value.tz_convert(None)
        return value

    def parse_mixed_datetime(value):
        if pd.isna(value):
            return pd.NaT

        text = str(value).strip()
        if not text:
            return pd.NaT

        # ISO/API format with explicit time component after "T"
        # e.g. 2026-05-01T14:30:00 or 2026-05-01T14:30:00Z
        if "T" in text and re.match(r"^\d{4}-\d{1,2}-\d{1,2}T", text):
            parsed_iso = pd.to_datetime(text, errors="coerce", utc=True)
            if pd.notna(parsed_iso):
                return to_naive_timestamp(parsed_iso)

        # For slash/hyphen dates (e.g. 10/04/2026), prefer day-first to avoid
        # month/day inversion in BOOKEDIN* fields.
        if re.match(r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", text):
            parsed_dayfirst = pd.to_datetime(text, errors="coerce", dayfirst=True)
            if pd.notna(parsed_dayfirst):
                return to_naive_timestamp(parsed_dayfirst)

        # First try generic parser for ISO/API formats.
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.notna(parsed):
            return to_naive_timestamp(parsed)

        # Fallback for day-first formats that can arrive mixed.
        return to_naive_timestamp(pd.to_datetime(text, errors="coerce", dayfirst=True))

    offset = pd.Timedelta(hours=subtract_hours) if subtract_hours else pd.Timedelta(0)

    def adjust_timezone_offset(value):
        parsed = parse_mixed_datetime(value)
        if pd.isna(parsed):
            return pd.NaT
        if not subtract_hours:
            return parsed

        has_non_zero_time = (
            parsed.hour != 0
            or parsed.minute != 0
            or parsed.second != 0
            or parsed.microsecond != 0
            or parsed.nanosecond != 0
        )
        if not has_non_zero_time:
            return parsed

        return parsed - offset

    for col in columns:
        if col in df.columns:
            df[col] = df[col].apply(adjust_timezone_offset)

    return df

# Funtions for business days difference
def add_business_days_diff_column(df: pd.DataFrame,new_column_name: str,end_date_column: str,start_date_column: str,fallback_start_date_column: str | None = None,) -> pd.DataFrame:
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
def add_on_time_status_column(df: pd.DataFrame,source_days_column: str,target_column: str,threshold_days: int = 2,type_column: str = "TYPE",thresholds_by_type: dict | None = None,) -> pd.DataFrame:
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

# Funtions for classifying POREFERENCE as RETURN/NORMAL
def add_type_from_poreference_column(df: pd.DataFrame,source_column: str = "POREFERENCE",target_column: str = "TYPE",) -> pd.DataFrame:
    """
    Create TYPE column from POREFERENCE content:
    - contains RETURN / RETURNS / RETORNOS -> RETURN
    - LANDERS + POREFERENCE not starting with a number -> RETURN
    - otherwise -> NORMAL
    """
    if source_column not in df.columns:
        raise ValueError(f"Column {source_column} not found")

    out = df.copy()
    source_values = out[source_column].astype("string").fillna("").str.strip()
    pattern = r"\b(?:RETURN|RETURNS|RETORNOS)\b"
    is_return = source_values.str.contains(pattern, case=False, regex=True, na=False)

    # Rule only for LANDERS:
    # if POREFERENCE does not start with a number, classify as RETURN.
    client_series = pd.Series("", index=out.index, dtype="string")
    if "CLIENTSHORTNAME" in out.columns:
        client_series = out["CLIENTSHORTNAME"].astype("string").fillna("").str.upper().str.strip()
    elif "CLIENT" in out.columns:
        client_series = out["CLIENT"].astype("string").fillna("").str.upper().str.strip()

    starts_with_number = source_values.str.match(r"^\d", na=False)
    is_landers_non_numeric_poref = (client_series == "LANDERS") & (~starts_with_number)

    out[target_column] = np.where(is_return | is_landers_non_numeric_poref, "RETURN", "NORMAL")
    return out

# Funtions for calculating received percentage column
def add_received_pct_column(
    df: pd.DataFrame,
    expected_column: str = "QUANTITYEXPECTED",
    received_column: str = "QUANTITYBOOKED",
    target_column: str = "RECEIVED_PCT",
    decimals: int = 1,
    default_value: float = 0,
) -> pd.DataFrame:
    """
    Add a safe received percentage column:
    (received / expected) * 100.
    Handles empty/non-numeric values and division by zero.
    """
    required_columns = [expected_column, received_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    out = df.copy()
    expected_values = pd.to_numeric(out[expected_column], errors="coerce").fillna(0)
    received_values = pd.to_numeric(out[received_column], errors="coerce").fillna(0)

    valid_mask = expected_values > 0
    received_pct = ((received_values / expected_values) * 100).round(decimals)

    out = new_column_with_condition(
        out,
        target_column,
        valid_mask,
        received_pct,
        default_value,
    )

    return out

# Funtions for adding order name/value columns
def add_order_namevalue_columns(
    df_orders: pd.DataFrame,
    df_status_orders: pd.DataFrame,
    target_names: list[str] | None = None,
    order_column: str = "ORDER_NUMBER",
    name_column: str = "NAME",
    value_column: str = "VALUE",
) -> pd.DataFrame:
    """
    Add order-level name/value pairs as columns into df_orders.
    The target headers are uppercased and merged by ORDER_NUMBER.
    """
    target_names = target_names or [
        "DespatchByUser",
        "PickingFinishTime",
        "PickingStartTime",
        "PickingType",
        "PickingUser",
        "SourceCourierServiceName",
    ]

    if order_column not in df_orders.columns:
        raise ValueError(f"Column {order_column} not found in df_orders")

    required_status_columns = [order_column, name_column, value_column]
    missing_status_columns = [col for col in required_status_columns if col not in df_status_orders.columns]
    if missing_status_columns:
        raise ValueError(f"Missing required columns in df_status_orders: {missing_status_columns}")

    out = df_orders.copy()
    status_df = df_status_orders.copy()

    status_df[order_column] = status_df[order_column].astype("string").str.strip()
    status_df[name_column] = status_df[name_column].astype("string").str.strip()
    status_df[value_column] = status_df[value_column].astype("string").str.strip()

    target_name_map = {str(name).upper().strip(): str(name).upper().strip() for name in target_names}
    status_df["NAME_NORMALIZED"] = status_df[name_column].str.upper().str.strip()
    status_df = status_df[status_df["NAME_NORMALIZED"].isin(set(target_name_map.keys()))]

    if status_df.empty:
        for target_header in target_name_map.values():
            if target_header not in out.columns:
                out[target_header] = None
        return out

    status_wide = (
        status_df
        .pivot_table(
            index=order_column,
            columns="NAME_NORMALIZED",
            values=value_column,
            aggfunc="first",
            dropna=False,
        )
        .reset_index()
    )

    status_wide.columns.name = None

    # Keep only requested columns in the same order, using uppercase headers.
    selected_columns = [order_column]
    for target_header in target_name_map.values():
        if target_header not in status_wide.columns:
            status_wide[target_header] = None
        selected_columns.append(target_header)
    status_wide = status_wide[selected_columns]

    out[order_column] = out[order_column].astype("string").str.strip()
    out = out.merge(status_wide, on=order_column, how="left")
    return out

# Funtions for mapping a column from a dictionary
def map_column_from_dict(
    df: pd.DataFrame,
    source_column: str,
    target_column: str,
    mapping: dict,
    default_value=None,
) -> pd.DataFrame:
    """Map source column values to a target column using a dictionary."""
    if source_column not in df.columns:
        raise ValueError(f"Column {source_column} not found")

    out = df.copy()
    source_values = pd.to_numeric(out[source_column], errors="coerce").astype("Int64")
    out[target_column] = source_values.map(mapping)

    if default_value is not None:
        out[target_column] = out[target_column].fillna(default_value)

    return out

# Funtions for subtracting hours from datetime columns
def subtract_hours_from_datetime_columns(
    df: pd.DataFrame,
    columns: list[str],
    hours: int = 6,
) -> pd.DataFrame:
    """Subtract a fixed number of hours from datetime columns."""
    out = df.copy()
    delta = pd.Timedelta(hours=hours)

    for col in columns:
        if col in out.columns:
            out[col] = pd.to_datetime(out[col], errors="coerce") - delta

    return out

# Funtions for converting holidays to datetime format
def _to_holiday_dates(holidays: list[str]) -> set[pd.Timestamp]:
    parsed = pd.to_datetime(pd.Series(holidays), errors="coerce").dropna()
    return set(parsed.dt.normalize().tolist())

# Funtions for calculating business timedelta excluding holidays
def _business_timedelta_excluding_holidays(
    start_value,
    end_value,
    holiday_dates: set[pd.Timestamp],
) -> pd.Timedelta | pd.NaT:
    start = pd.to_datetime(start_value, errors="coerce")
    end = pd.to_datetime(end_value, errors="coerce")

    if pd.isna(start) or pd.isna(end) or end < start:
        return pd.NaT

    total = pd.Timedelta(0)
    current = start

    while current < end:
        day_start = current.normalize()
        next_day = day_start + pd.Timedelta(days=1)
        segment_end = min(end, next_day)

        is_weekday = day_start.weekday() < 5
        is_holiday = day_start in holiday_dates
        if is_weekday and not is_holiday:
            total += segment_end - current

        current = segment_end

    return total

# Funtions for adding business duration days and hours columns
def add_business_duration_days_hours_columns(
    df: pd.DataFrame,
    start_column: str,
    end_column: str,
    holidays: list[str],
    days_column: str,
    hours_column: str,
) -> pd.DataFrame:
    """
    Add business elapsed time split in days and hours.
    Weekends and provided holidays are excluded as non-business days.
    """
    if start_column not in df.columns:
        raise ValueError(f"Column {start_column} not found")
    if end_column not in df.columns:
        raise ValueError(f"Column {end_column} not found")

    out = df.copy()
    holiday_dates = _to_holiday_dates(holidays)

    durations = out.apply(
        lambda row: _business_timedelta_excluding_holidays(
            row[start_column],
            row[end_column],
            holiday_dates,
        ),
        axis=1,
    )

    total_hours = durations.apply(
        lambda value: value.total_seconds() / 3600 if pd.notna(value) else pd.NA
    )
    days_values = total_hours.apply(
        lambda value: round(float(value / 24), 2) if pd.notna(value) else pd.NA
    ).astype("Float64")
    hours_values = total_hours.apply(
        lambda value: round(float(value % 24), 2) if pd.notna(value) else pd.NA
    ).astype("Float64")

    out[days_column] = days_values
    out[hours_column] = hours_values
    return out


def add_elapsed_duration_days_hours_columns(
    df: pd.DataFrame,
    start_column: str,
    end_column: str,
    days_column: str,
    hours_column: str,
) -> pd.DataFrame:
    """
    Add elapsed (continuous) time in days and total hours.
    Unlike business duration, this includes weekends/holidays and all hours.
    """
    if start_column not in df.columns:
        raise ValueError(f"Column {start_column} not found")
    if end_column not in df.columns:
        raise ValueError(f"Column {end_column} not found")

    out = df.copy()
    start_values = pd.to_datetime(out[start_column], errors="coerce")
    end_values = pd.to_datetime(out[end_column], errors="coerce")

    duration = end_values - start_values
    valid_mask = start_values.notna() & end_values.notna() & (duration >= pd.Timedelta(0))

    total_hours = pd.Series(pd.NA, index=out.index, dtype="Float64")
    total_hours.loc[valid_mask] = (
        duration.loc[valid_mask].dt.total_seconds() / 3600
    ).astype("Float64")

    days_values = total_hours.apply(
        lambda value: round(float(value / 24), 2) if pd.notna(value) else pd.NA
    ).astype("Float64")
    hours_values = total_hours.apply(
        lambda value: round(float(value), 2) if pd.notna(value) else pd.NA
    ).astype("Float64")

    out[days_column] = days_values
    out[hours_column] = hours_values
    return out

# Funtions for adding observation column for missing datetime columns
def add_observation_missing_datetime_columns(
    df: pd.DataFrame,
    required_columns: list[str],
    target_column: str = "OBSERVATION",
) -> pd.DataFrame:
    """Add observation text listing required datetime columns without value."""
    out = df.copy()
    missing_columns_in_df = [col for col in required_columns if col not in out.columns]

    def _row_observation(row: pd.Series) -> str | None:
        missing = list(missing_columns_in_df)
        for col in required_columns:
            if col in out.columns and pd.isna(pd.to_datetime(row[col], errors="coerce")):
                missing.append(col)

        if not missing:
            return None

        ordered_missing = []
        seen = set()
        for col in missing:
            if col not in seen:
                ordered_missing.append(col)
                seen.add(col)

        return "Missing datetime data: " + ", ".join(ordered_missing)

    out[target_column] = out.apply(_row_observation, axis=1)
    return out

# Funtions for creating CLIENTSHORTNAME from CLIENTID
def add_clientshortname_from_clientid(
    df: pd.DataFrame,
    clientid_column: str,
    target_column: str,
    mapping: dict[int, str],
) -> pd.DataFrame:
    """Create CLIENTSHORTNAME-like column from CLIENTID dictionary."""
    if clientid_column not in df.columns:
        raise ValueError(f"Column {clientid_column} not found")

    out = df.copy()
    client_ids = pd.to_numeric(out[clientid_column], errors="coerce").astype("Int64")
    out[target_column] = client_ids.map(mapping)
    return out

# Funtions for configurable ONTIME rules by client
def add_ontime_by_client_rules(
    df: pd.DataFrame,
    client_column: str = "CLIENTSHORTNAME",
    target_column: str = "ONTIME",
    rules: dict | None = None,
    default_rule: dict | None = None,
) -> pd.DataFrame:
    """
    Apply ONTIME rules per client using a configurable rules dictionary.

    Supported rule types:
    - "landers_required_or_cutoff":
        * if required date exists -> On Time when REQUIRED_DESPATCH_DATE <= DESPATCH_DATE
        * if required date missing -> On Time when DESPATCH_DATE hour < cutoff_hour
    - "max_days":
        * On Time when source_days_column <= max_days
    """
    if client_column not in df.columns:
        raise ValueError(f"Column {client_column} not found")

    out = df.copy()
    out[target_column] = None

    rules = rules or {}
    normalized_clients = out[client_column].astype("string").fillna("").str.upper().str.strip()

    for client_name, rule in rules.items():
        normalized_client_name = str(client_name).upper().strip()
        mask_client = normalized_clients == normalized_client_name
        if not mask_client.any():
            continue

        rule_type = str(rule.get("type", "")).strip().lower()

        if rule_type == "landers_required_or_cutoff":
            required_column = rule.get("required_date_column", "REQUIREDDESPATCHDATE")
            evaluation_column = rule.get("evaluation_datetime_column", "PICKINGFINISHTIME_EFFECTIVE")
            despatch_column = rule.get("despatch_date_column", "DESPATCHDATE")
            cutoff_hour = int(rule.get("cutoff_hour", 18))
            inclusive_required = bool(rule.get("inclusive_required_comparison", True))

            if evaluation_column in out.columns:
                evaluation_dates = pd.to_datetime(out[evaluation_column], errors="coerce")
            elif despatch_column in out.columns:
                evaluation_dates = pd.to_datetime(out[despatch_column], errors="coerce")
            else:
                continue

            required_dates = (
                pd.to_datetime(out[required_column], errors="coerce")
                if required_column in out.columns
                else pd.Series(pd.NaT, index=out.index)
            )

            has_required = required_dates.notna()
            valid_evaluation = evaluation_dates.notna()

            with_required = mask_client & has_required & valid_evaluation
            without_required = mask_client & (~has_required) & valid_evaluation

            # LANDERS rule:
            # - if required date exists:
            #   * evaluation date < required date => On Time (hour does not matter)
            #   * evaluation date == required date => On Time only if hour < cutoff
            #   * evaluation date > required date => Late
            # - if required date missing: only cutoff-hour validation.
            required_date_only = required_dates[with_required].dt.normalize()
            eval_date_only = evaluation_dates[with_required].dt.normalize()
            eval_before_cutoff = evaluation_dates[with_required].dt.hour < cutoff_hour
            on_time_with_required = (
                (eval_date_only < required_date_only)
                | (
                    ((eval_date_only == required_date_only) if inclusive_required else False)
                    & eval_before_cutoff
                )
            )
            out.loc[with_required, target_column] = np.where(
                on_time_with_required,
                "On Time",
                "Late",
            )

            out.loc[without_required, target_column] = np.where(
                evaluation_dates[without_required].dt.hour < cutoff_hour,
                "On Time",
                "Late",
            )

        elif rule_type == "max_days":
            source_days_column = str(rule.get("source_days_column", "")).strip()
            max_days = int(rule.get("max_days", 0))
            if not source_days_column or source_days_column not in out.columns:
                continue

            day_values = pd.to_numeric(out[source_days_column], errors="coerce")
            valid_days = mask_client & day_values.notna()
            out.loc[valid_days, target_column] = np.where(
                day_values[valid_days] <= max_days,
                "On Time",
                "Late",
            )

    if default_rule and str(default_rule.get("type", "")).strip().lower() == "max_days":
        configured_clients = {str(name).upper().strip() for name in rules}
        source_days_column = str(default_rule.get("source_days_column", "")).strip()
        max_days = int(default_rule.get("max_days", 0))
        if source_days_column and source_days_column in out.columns:
            not_configured = ~normalized_clients.isin(configured_clients)
            pending = out[target_column].isna()
            day_values = pd.to_numeric(out[source_days_column], errors="coerce")
            mask_default = not_configured & pending & day_values.notna()
            out.loc[mask_default, target_column] = np.where(
                day_values[mask_default] <= max_days,
                "On Time",
                "Late",
            )

    return out


# Funtions for applying client-specific name alignment rules between FIRSTNAME and COMPANYNAME (LANDERS and WALMART)
def apply_firstname_companyname_validations(
    df: pd.DataFrame,
    firstname_column: str = "FIRSTNAME",
    companyname_column: str = "COMPANYNAME",
) -> pd.DataFrame:
    """
    Apply client-specific name alignment rules between FIRSTNAME and COMPANYNAME:
    - If FIRSTNAME contains LANDERS USA and COMPANYNAME contains AMAZON -> FIRSTNAME = AMAZON.
    - If FIRSTNAME contains WALMART -> COMPANYNAME = WALMART.
    """
    if firstname_column not in df.columns:
        return df

    out = df.copy()

    # Support uploads where company column can arrive as COMPANY_NAME.
    resolved_company_column = companyname_column
    if resolved_company_column not in out.columns and "COMPANY_NAME" in out.columns:
        resolved_company_column = "COMPANY_NAME"

    firstname_series = out[firstname_column].astype("string").fillna("").str.upper().str.strip()

    if resolved_company_column in out.columns:
        company_series = out[resolved_company_column].astype("string").fillna("").str.upper().str.strip()
        landers_mask = firstname_series.str.contains(r"\bLANDERS\s+USA\b", regex=True, na=False)
        amazon_company_mask = company_series.str.contains(r"\bAMAZON\b", regex=True, na=False)
        out.loc[landers_mask & amazon_company_mask, firstname_column] = "AMAZON"

    walmart_mask = firstname_series.str.contains(r"\bWALMART\b", regex=True, na=False)
    if resolved_company_column in out.columns:
        out.loc[walmart_mask, resolved_company_column] = "WALMART"

    return out


