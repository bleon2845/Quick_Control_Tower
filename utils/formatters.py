def format_number(number, decimals=0):
    try:
        number = float(number)
    except:
        return "0"

    return f"{number:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def finance_table_for_csv_export(df) -> "pd.DataFrame":
    """DataFrame listo para CSV: números sin separadores de miles ni símbolo $."""
    import pandas as pd

    if df is None or df.empty:
        return df

    export = df.copy()
    for col in export.columns:
        export[col] = export[col].map(_csv_export_cell)
    return export


def _csv_export_cell(value: object) -> object:
    import pandas as pd

    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, (int, float)):
        return float(value) if isinstance(value, float) else int(value)
    text = str(value).strip()
    if text in {"", "—", "-"}:
        return ""
    if text.endswith("%"):
        pct_text = text[:-1].strip().replace(",", ".")
        try:
            return float(pct_text)
        except ValueError:
            return text
    if text.startswith("$"):
        text = text[1:].strip()
    amount = _parse_display_amount(text)
    if amount is not None:
        return amount
    return text


def _parse_display_amount(text: str) -> float | None:
    cleaned = text.strip()
    if not cleaned:
        return None
    # Miles con punto: 14.251 o 1.234.567
    if cleaned.replace(".", "").isdigit() and "." in cleaned:
        return float(cleaned.replace(".", ""))
    # Decimal con coma: 14.251,50
    if "," in cleaned:
        normalized = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(normalized)
        except ValueError:
            return None
    try:
        return float(cleaned)
    except ValueError:
        return None
