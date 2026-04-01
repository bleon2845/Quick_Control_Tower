import re
import unicodedata
import pandas as pd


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


def add_canonical_customer_column(
    df: pd.DataFrame,
    source_column: str = "COMPANY_NAME",
    target_column: str = "CUSTOMER_GROUP"
) -> pd.DataFrame:
    if source_column not in df.columns:
        raise ValueError(f"Column {source_column} not found")

    df = df.copy()
    df[target_column] = df[source_column].apply(canonical_customer_name)
    return df