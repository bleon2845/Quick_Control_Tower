"""Lectura de archivos Drayage Quotes y FTL Quotes."""

from __future__ import annotations

import calendar
import io
import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

from services.finance_bl_lines import BL_DRAYAGE, BL_FTL

DRAYAGE_QUOTES_COLUMNS: tuple[str, ...] = (
    "Month",
    "Date",
    "Email Subject",
    "Customer",
    "BDM",
    "Origin",
    "Destination",
    "Rate",
    "Cost",
    "Profit",
    "% Profit",
    "Status",
    "Reason",
    "Comments",
)

FTL_QUOTES_COLUMNS: tuple[str, ...] = (
    "Month",
    "Date",
    "Quote or ID",
    "Email Subject",
    "BDM",
    "Origin",
    "Destination",
    "type of vehicle",
    "Customer",
    "Cost",
    "Rate",
    "Profit",
    "% Profit",
    "Status",
    "Reason",
    "Comments",
)

_HEADER_ALIASES: dict[str, str] = {
    "month": "Month",
    "date": "Date",
    "email subject": "Email Subject",
    "customer": "Customer",
    "bdm": "BDM",
    "origin": "Origin",
    "destination": "Destination",
    "rate": "Rate",
    "cost": "Cost",
    "profit": "Profit",
    "% profit": "% Profit",
    "percent profit": "% Profit",
    "pct profit": "% Profit",
    "status": "Status",
    "reason": "Reason",
    "comments": "Comments",
    "quote or id": "Quote or ID",
    "quote/id": "Quote or ID",
    "type of vehicle": "type of vehicle",
    "vehicle type": "type of vehicle",
}

_MONTH_NAME_TO_NUM: dict[str, int] = {
    name.lower(): num for num, name in enumerate(calendar.month_name) if name
}
_MONTH_NAME_TO_NUM.update(
    {name[:3].lower(): num for num, name in enumerate(calendar.month_abbr) if name}
)


@dataclass(frozen=True)
class QuotesParseResult:
    business_line: str
    dataframe: pd.DataFrame


def _normalize_header(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def _canonical_header(value: Any) -> str | None:
    key = _normalize_header(value).lower()
    if not key:
        return None
    return _HEADER_ALIASES.get(key)


def _read_upload_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))

    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="replace")


def _rename_required_columns(
    raw: pd.DataFrame,
    required: tuple[str, ...],
    *,
    file_label: str,
) -> pd.DataFrame:
    if raw.empty:
        raise ValueError(f"The {file_label} file is empty.")

    rename_map: dict[str, str] = {}
    for col in raw.columns:
        canonical = _canonical_header(col)
        if canonical and canonical in required and canonical not in rename_map.values():
            rename_map[col] = canonical

    missing = [col for col in required if col not in rename_map.values()]
    if missing:
        found = ", ".join(str(c) for c in raw.columns)
        raise ValueError(
            f"Missing required columns in {file_label}: {', '.join(missing)}. "
            f"Columns detected: {found}"
        )

    return raw.rename(columns=rename_map).loc[:, list(required)].copy()


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return not str(value).strip()


def _coerce_date(value: Any) -> pd.Timestamp | None:
    if _is_blank(value):
        return None
    parsed = pd.to_datetime(value, errors="coerce", dayfirst=False)
    if pd.isna(parsed):
        return None
    return pd.Timestamp(parsed)


def _parse_month_label(value: Any) -> tuple[int | None, int | None, str]:
    text_val = _normalize_header(value)
    if not text_val:
        return None, None, ""

    month_num: int | None = None
    year_num: int | None = None

    for token in re.findall(r"\d{4}|\w+", text_val):
        if token.isdigit() and len(token) == 4:
            year_num = int(token)
            continue
        month_candidate = _MONTH_NAME_TO_NUM.get(token.lower())
        if month_candidate:
            month_num = month_candidate

    if month_num is None and text_val.isdigit():
        month_candidate = int(text_val)
        if 1 <= month_candidate <= 12:
            month_num = month_candidate

    return year_num, month_num, text_val


def _coerce_money(value: Any) -> float:
    if _is_blank(value):
        return 0.0
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if pd.isna(value):
            return 0.0
        return float(value)
    text_val = str(value).strip().replace(",", "").replace("$", "")
    if not text_val:
        return 0.0
    try:
        return float(text_val)
    except ValueError:
        return 0.0


def _coerce_profit_pct(value: Any) -> float | None:
    if _is_blank(value):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if pd.isna(value):
            return None
        pct = float(value)
        if abs(pct) <= 1:
            return pct * 100
        return pct
    text_val = str(value).strip().replace("%", "").replace(",", "")
    if not text_val:
        return None
    try:
        return float(text_val)
    except ValueError:
        return None


def _normalize_status(value: Any) -> str:
    text_val = re.sub(r"\s+", " ", str(value or "").strip())
    if not text_val:
        return ""
    key = text_val.lower()
    if key.startswith("won") or key in {"win", "awarded", "closed won", "closed-won"}:
        return "Won"
    if (
        key.startswith("lost")
        or key.startswith("lose")
        or key in {
            "declined",
            "decline",
            "cancelled",
            "canceled",
            "not won",
            "did not win",
            "closed lost",
            "closed-lost",
            "rejected",
            "no",
        }
        or " lost" in f" {key}"
    ):
        return "Lost"
    if key.startswith("pending") or key in {"open", "in progress", "in review", "quote"}:
        return "Pending"
    return text_val


def _row_is_empty(row: pd.Series, *, text_columns: tuple[str, ...]) -> bool:
    for col in text_columns:
        if not _is_blank(row.get(col)):
            return False
    money_cols = ("Rate", "Cost", "Profit")
    for col in money_cols:
        if col in row.index and _coerce_money(row.get(col)) != 0:
            return False
    return True


def _optional_int(value: Any, *, min_value: int | None = None, max_value: int | None = None) -> int | None:
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if min_value is not None and number < min_value:
        return None
    if max_value is not None and number > max_value:
        return None
    return number


def _enrich_parsed_quotes(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()
    working["_quote_date"] = working["Date"].map(_coerce_date)
    month_meta = working["Month"].map(_parse_month_label)
    working["_month_label"] = month_meta.map(lambda item: item[2])
    working["_month_from_label"] = month_meta.map(lambda item: item[1])
    working["_year_from_label"] = month_meta.map(lambda item: item[0])

    years: list[int | None] = []
    months: list[int | None] = []
    for _, row in working.iterrows():
        quote_date = row["_quote_date"]
        if quote_date is not None and not pd.isna(quote_date):
            years.append(int(quote_date.year))
            months.append(int(quote_date.month))
            continue

        month_from_label = _optional_int(row["_month_from_label"], min_value=1, max_value=12)
        if month_from_label is not None:
            years.append(_optional_int(row["_year_from_label"], min_value=2000, max_value=2100))
            months.append(month_from_label)
            continue

        years.append(None)
        months.append(None)

    working["_parsed_year"] = years
    working["_parsed_month"] = months
    return working


def _drop_blank_rows(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    keep_mask = ~df.apply(
        lambda row: _row_is_empty(
            row,
            text_columns=(
                "Email Subject",
                "Customer",
                "BDM",
                "Origin",
                "Destination",
                "Status",
            ),
        ),
        axis=1,
    )
    return df.loc[keep_mask].copy()


def parse_drayage_quotes_file(file_bytes: bytes, *, filename: str) -> QuotesParseResult:
    raw = _read_upload_grid(file_bytes, filename=filename)
    renamed = _rename_required_columns(
        raw,
        DRAYAGE_QUOTES_COLUMNS,
        file_label="Drayage Quotes",
    )
    cleaned = _drop_blank_rows(_enrich_parsed_quotes(renamed))
    return QuotesParseResult(business_line=BL_DRAYAGE, dataframe=cleaned)


def parse_ftl_quotes_file(file_bytes: bytes, *, filename: str) -> QuotesParseResult:
    raw = _read_upload_grid(file_bytes, filename=filename)
    renamed = _rename_required_columns(
        raw,
        FTL_QUOTES_COLUMNS,
        file_label="FTL Quotes",
    )
    cleaned = _drop_blank_rows(_enrich_parsed_quotes(renamed))
    return QuotesParseResult(business_line=BL_FTL, dataframe=cleaned)


_DRAYAGE_TEMPLATE_SAMPLE: tuple[object, ...] = (
    "March 2026",
    "2026-03-05",
    "Sample quote request",
    "Sample Customer",
    "Sample BDM",
    "Los Angeles, CA",
    "New York, NY",
    1500,
    1000,
    500,
    "33%",
    "Pending",
    "",
    "",
)

_FTL_TEMPLATE_SAMPLE: tuple[object, ...] = (
    "March 2026",
    "2026-03-10",
    "Q-100",
    "Sample FTL quote",
    "Sample BDM",
    "Dallas, TX",
    "Houston, TX",
    "Dry Van",
    "Sample Customer",
    800,
    1200,
    400,
    "33%",
    "Pending",
    "",
    "",
)


def build_drayage_quotes_template_csv() -> bytes:
    frame = pd.DataFrame(
        [dict(zip(DRAYAGE_QUOTES_COLUMNS, _DRAYAGE_TEMPLATE_SAMPLE, strict=True))],
        columns=list(DRAYAGE_QUOTES_COLUMNS),
    )
    return frame.to_csv(index=False).encode("utf-8-sig")


def build_ftl_quotes_template_csv() -> bytes:
    frame = pd.DataFrame(
        [dict(zip(FTL_QUOTES_COLUMNS, _FTL_TEMPLATE_SAMPLE, strict=True))],
        columns=list(FTL_QUOTES_COLUMNS),
    )
    return frame.to_csv(index=False).encode("utf-8-sig")
