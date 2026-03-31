import io
import pandas as pd


# Load CSV with multiple encoding fallbacks
def load_csv(file_bytes: bytes) -> pd.DataFrame:

    encodings = ["utf-8", "latin-1", "cp1252"]
    last_error = None

    for encoding in encodings:
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
            return df
        except Exception as error:
            last_error = error

    raise ValueError(f"Error reading CSV file: {last_error}")

# Normalize Columns
def normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize column names:
    - Trim spaces
    - Replace spaces with underscore
    - Uppercase

    Example:
    'Order Number ' → 'ORDER_NUMBER'
    """

    df = dataframe.copy()

    df.columns = [
        str(col)
        .strip()
        .replace(" ", "_")
        .upper()
        for col in df.columns
    ]

    return df

# Validate Columns
def validate_columns(
    dataframe: pd.DataFrame,
    required_columns: list
) -> dict:
    """
    Validate if dataframe contains required columns.

    Parameters
    ----------
    dataframe : pd.DataFrame
    required_columns : list

    Returns
    -------
    dict
    """

    df_columns = set(dataframe.columns)
    required_columns_set = set([col.upper() for col in required_columns])

    missing_columns = list(required_columns_set - df_columns)
    extra_columns = list(df_columns - required_columns_set)

    return {
        "is_valid": len(missing_columns) == 0,
        "missing_columns": missing_columns,
        "extra_columns": extra_columns,
    }

# Main loader function that combines all steps
def loader_csv(file_bytes: bytes, required_columns: list) -> pd.DataFrame:
    """
    Full pipeline:
    - Load CSV
    - Normalize columns
    - Validate structure

    Returns clean dataframe ready for analysis
    """

    df = load_csv(file_bytes)

    df = normalize_columns(df)

    validation = validate_columns(df, required_columns)

    if not validation["is_valid"]:
        raise ValueError(
            f"Missing columns: {validation['missing_columns']}"
        )

    return df