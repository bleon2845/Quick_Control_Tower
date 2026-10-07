"""Shared helpers for warehouse Excel/CSV loaders."""

from __future__ import annotations

import io
import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd

_MISSING = {None, "", "NAN", "NONE", "NULL", "N/A", "-"}


def normalize_header(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "").strip().upper())
    text = text.replace("×", "X")
    return text


def read_tabular_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))
    for encoding in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="replace")


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and not str(value).strip():
        return True
    if str(value).strip().upper() in _MISSING:
        return True
    return False


def coerce_text(value: Any) -> str | None:
    if is_missing(value):
        return None
    text = str(value).strip()
    return text or None


COLOMBIA_TZ = timezone(timedelta(hours=-5))


def colombia_today() -> date:
    return datetime.now(COLOMBIA_TZ).date()


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(int(year), int(month), 1)
    if int(month) == 12:
        return start, date(int(year) + 1, 1, 1)
    return start, date(int(year), int(month) + 1, 1)


def round_pallets(value: Any) -> float | None:
    number = coerce_number(value)
    if number is None:
        return None
    return round(float(number), 1)


def coerce_number(value: Any) -> float | None:
    if is_missing(value):
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        number = float(value)
        return None if math.isnan(number) or math.isinf(number) else number
    text = str(value).strip().replace(",", "").replace("$", "").replace("%", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def values_equal(left: Any, right: Any) -> bool:
    if is_missing(left) and is_missing(right):
        return True
    if is_missing(left) or is_missing(right):
        return False
    left_num = coerce_number(left)
    right_num = coerce_number(right)
    if left_num is not None and right_num is not None:
        return abs(left_num - right_num) < 1e-9
    return str(left).strip() == str(right).strip()
