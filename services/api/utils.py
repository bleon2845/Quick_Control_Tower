from typing import Any, Dict
import pandas as pd


def flatten_dict(
    data: Dict[str, Any] | None,
    parent_key: str = "",
    sep: str = "_"
) -> Dict[str, Any]:
    """
    Aplana diccionarios anidados.
    Las listas se mantienen sin aplanar para tratarlas aparte.
    """
    if not data:
        return {}

    items: Dict[str, Any] = {}

    for key, value in data.items():
        new_key = f"{parent_key}{sep}{key}" if parent_key else key

        if isinstance(value, dict):
            items.update(flatten_dict(value, new_key, sep=sep))
        elif isinstance(value, list):
            items[new_key] = value
        else:
            items[new_key] = value

    return items


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    df.columns = [
        str(col)
        .strip()
        .replace(".", "_")
        .replace(" ", "_")
        .replace("-", "_")
        .upper()
        for col in df.columns
    ]
    return df