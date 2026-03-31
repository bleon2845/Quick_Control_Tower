import pandas as pd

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

    despatch = pd.to_datetime(df["DESPATCH_DATE"], errors="coerce").dt.normalize()
    packed = pd.to_datetime(df["PACKED_DATE"], errors="coerce").dt.normalize()

    days = (despatch - packed).dt.days

    condition = despatch.notna() & packed.notna()

    df = new_column_with_condition(
        df,
        "DAYS_STAGE",
        condition,
        days,
        None  # Check if None or 0
    )

    return df