"""Fetch activity modules (Calls, Tasks, Events, …) from Zoho Bigin API v2."""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pandas as pd
import requests

from services.api.bigin_auth import get_bigin_access_token
from services.bigin_config import BIGIN_BASE_URL
from services.secrets_env import get_config_value

_MAX_FIELDS_PER_REQUEST = 50
_DEFAULT_MODULES = ("Calls", "Tasks", "Events")
_PER_PAGE = 200

# PostgreSQL column names reserved for the core row (do not duplicate as promoted).
_ACTIVITY_SQL_RESERVED = frozenset(
    {
        "activity_module",
        "zoho_id",
        "subject",
        "status",
        "owner_name",
        "priority",
        "created_time",
        "modified_time",
        "start_time",
        "end_time",
        "description",
        "payload",
        "db_updated_at",
        "id",
    }
)

# Default Zoho API field names promoted to real columns (override with BIGIN_ACTIVITY_PROMOTED_COLUMNS).
_DEFAULT_PROMOTED_API_COLUMNS = (
    "Tag",
    "Venue",
    "Who_Id",
    "What_Id",
    "Due_Date",
    "Reminder",
    "WhatsApp",
    "Call_Type",
    "Caller_ID",
    "Remind_At",
    "$se_module",
    "Created_By",
    "Related_To",
    "Call_Agenda",
    "Call_Status",
    "Closed_Time",
    "Event_Title",
    "Modified_By",
    "End_DateTime",
    "Participants",
    "Call_Duration",
    "Check_In_Time",
    "Dialled_Number",
    "Start_DateTime",
    "$related_module",
    "Mensaje_LinKedin",
    "Last_Activity_Time",
    "Recurring_Activity",
    "Voice_Recording__s",
    "Call_Duration_in_seconds",
    "All_day",
)


def api_name_to_sql_column(api_name: str) -> str:
    """Map Zoho field API name to a safe PostgreSQL column name (snake_case)."""
    s = api_name.strip().replace("$", "")
    s = re.sub(r"[^0-9a-zA-Z_]+", "_", s)
    s = s.strip("_").lower()
    if not s:
        return ""
    if s[0].isdigit():
        s = f"c_{s}"
    return s


def get_promoted_activity_field_mapping() -> list[tuple[str, str]]:
    """Pairs (zoho_api_name, sql_column_name) for extra table columns.

    Env ``BIGIN_ACTIVITY_PROMOTED_COLUMNS``: comma-separated Zoho *API names* (e.g. Who_Id,What_Id).
    Names that map to a reserved core column are skipped.
    """
    raw = get_config_value("BIGIN_ACTIVITY_PROMOTED_COLUMNS")
    if raw:
        apis = [x.strip() for x in raw.split(",") if x.strip()]
    else:
        apis = list(_DEFAULT_PROMOTED_API_COLUMNS)

    out: list[tuple[str, str]] = []
    seen_sql: set[str] = set()
    for api in apis:
        sql = api_name_to_sql_column(api)
        if not sql or not re.match(r"^[a-z][a-z0-9_]*$", sql):
            continue
        if sql in _ACTIVITY_SQL_RESERVED:
            continue
        if sql in seen_sql:
            continue
        seen_sql.add(sql)
        out.append((api, sql))
    return out


def get_activity_modules() -> list[str]:
    raw = get_config_value("BIGIN_ACTIVITY_MODULES")
    if raw:
        out = [m.strip() for m in raw.split(",") if m.strip()]
        if out:
            return out
    return list(_DEFAULT_MODULES)


def get_module_field_api_names(module: str) -> list[str]:
    access_token = get_bigin_access_token()
    url = f"{BIGIN_BASE_URL}/settings/fields"
    headers = {"Authorization": f"Zoho-oauthtoken {access_token}"}
    response = requests.get(url, headers=headers, params={"module": module}, timeout=120)
    data = response.json()
    if "fields" not in data:
        raise RuntimeError(f"Error obteniendo fields para {module!r}: {data}")
    names: list[str] = []
    for field in data["fields"]:
        api_name = field.get("api_name")
        if api_name:
            names.append(api_name)
    if "id" not in names:
        names.insert(0, "id")
    return names


def _chunks(seq: list[str], size: int) -> list[list[str]]:
    return [seq[i : i + size] for i in range(0, len(seq), size)]


def _flatten_value(value: Any) -> Any:
    if isinstance(value, dict):
        if "name" in value:
            return value.get("name")
        return str(value)
    if isinstance(value, list):
        return str(value)
    return value


def _sanitize_for_json(obj: Any) -> Any:
    """Recursively coerce values so json.dumps is valid for PostgreSQL jsonb (no NaN / NaT / inf)."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, bool):
        return obj
    try:
        if pd.api.types.is_scalar(obj) and pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(obj, pd.Timestamp):
        return None if pd.isna(obj) else obj.isoformat()
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, float):
        return None if math.isnan(obj) or math.isinf(obj) else obj
    if isinstance(obj, Decimal):
        if obj.is_nan():
            return None
        return float(obj)
    if isinstance(obj, (str, int)):
        return obj
    if isinstance(obj, (bytes, bytearray)):
        return obj.decode("utf-8", errors="replace")
    try:
        if hasattr(obj, "item"):
            return _sanitize_for_json(obj.item())
    except Exception:
        pass
    return str(obj)


def _get_records_page(
    module: str,
    *,
    fields_csv: str,
    page: int | None,
    page_token: str | None,
    per_page: int,
) -> dict[str, Any]:
    access_token = get_bigin_access_token()
    url = f"{BIGIN_BASE_URL}/{module}"
    headers = {"Authorization": f"Zoho-oauthtoken {access_token}"}
    params: dict[str, Any] = {"fields": fields_csv, "per_page": per_page}
    if page_token:
        params["page_token"] = page_token
    elif page is not None:
        params["page"] = page
    else:
        params["page"] = 1
    response = requests.get(url, headers=headers, params=params, timeout=120)
    data = response.json()
    if "data" not in data:
        raise RuntimeError(f"Error obteniendo registros {module!r}: {data}")
    return data


def _merge_field_batches_one_page(
    module: str,
    *,
    page: int | None,
    page_token: str | None,
    field_batches: list[list[str]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """API allows max 50 fields; merge each record by id across batches (same page/token)."""
    merged: dict[str, dict[str, Any]] = {}
    info: dict[str, Any] = {}
    for i, batch in enumerate(field_batches):
        fields_csv = ",".join(batch)
        payload = _get_records_page(
            module,
            fields_csv=fields_csv,
            page=page,
            page_token=page_token,
            per_page=_PER_PAGE,
        )
        if i == 0:
            info = payload.get("info") or {}
        for rec in payload["data"]:
            rid = rec.get("id")
            if rid is None:
                continue
            flat = {k: _flatten_value(v) for k, v in rec.items()}
            merged[rid] = {**merged.get(rid, {}), **flat}
    return list(merged.values()), info


def fetch_all_activity_records(module: str) -> list[dict[str, Any]]:
    field_names = get_module_field_api_names(module)
    if not field_names:
        return []
    field_batches = _chunks(field_names, _MAX_FIELDS_PER_REQUEST)
    all_rows: list[dict[str, Any]] = []
    page = 1
    page_token: str | None = None
    page_iterations = 0

    while True:
        page_iterations += 1
        if page_iterations > 5000:
            raise RuntimeError(f"Límite de paginación alcanzado en módulo {module!r}")
        merged, info = _merge_field_batches_one_page(
            module,
            page=page if page_token is None else None,
            page_token=page_token,
            field_batches=field_batches,
        )
        if not merged:
            break
        all_rows.extend(merged)
        if not info.get("more_records"):
            break
        nt = info.get("next_page_token")
        if nt:
            page_token = nt
            page = 1
        else:
            page_token = None
            page += 1

    return all_rows


def activities_to_dataframe(modules: list[str] | None = None) -> pd.DataFrame:
    modules = modules or get_activity_modules()
    rows: list[dict[str, Any]] = []
    for mod in modules:
        print(f"\nExtrayendo módulo {mod!r}…")
        recs = fetch_all_activity_records(mod)
        print(f"  Registros obtenidos: {len(recs)}")
        for rec in recs:
            row = dict(rec)
            row["_activity_module"] = mod
            rows.append(row)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def _first_series(df: pd.DataFrame, candidates: tuple[str, ...]) -> pd.Series:
    for name in candidates:
        if name in df.columns:
            return df[name]
    return pd.Series([pd.NA] * len(df), index=df.index)


def transform_activities(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    if "id" in df.columns:
        df = df.rename(columns={"id": "zoho_id"})
    if "_activity_module" in df.columns:
        df = df.rename(columns={"_activity_module": "activity_module"})

    df["subject"] = _first_series(df, ("Subject", "Event_Title", "Title")).map(
        lambda x: None if pd.isna(x) else _flatten_value(x)
    )
    df["status"] = _first_series(df, ("Status",)).map(lambda x: None if pd.isna(x) else _flatten_value(x))
    if "Owner" in df.columns:
        df["owner_name"] = df["Owner"].map(_flatten_value)
    else:
        df["owner_name"] = pd.NA
    df["priority"] = _first_series(df, ("Priority",)).map(lambda x: None if pd.isna(x) else _flatten_value(x))

    start_src = _first_series(df, ("Call_Start_Time", "Start_DateTime"))
    end_src = _first_series(df, ("End_DateTime", "Call_End_Time", "Due_Date"))
    df["start_time"] = pd.to_datetime(start_src, errors="coerce")
    df["end_time"] = pd.to_datetime(end_src, errors="coerce")

    for col in ("created_time", "modified_time"):
        src = "Created_Time" if col == "created_time" else "Modified_Time"
        if src in df.columns:
            df[col] = pd.to_datetime(df[src], errors="coerce")
        else:
            df[col] = pd.NaT

    if "Description" in df.columns:
        df["description"] = df["Description"].map(lambda x: None if pd.isna(x) else _flatten_value(x))
    else:
        df["description"] = None

    promoted = get_promoted_activity_field_mapping()
    promoted_sql_cols: list[str] = []
    for api, sql in promoted:
        promoted_sql_cols.append(sql)
        if api in df.columns:
            df[sql] = df[api].map(lambda x: None if pd.isna(x) else _flatten_value(x))
        else:
            df[sql] = None

    payloads = []
    for _, row in df.iterrows():
        clean = _sanitize_for_json(row.to_dict())
        payloads.append(json.dumps(clean, ensure_ascii=False, allow_nan=False))
    df["payload"] = payloads

    keep = [
        "activity_module",
        "zoho_id",
        "subject",
        "status",
        "owner_name",
        "priority",
        "created_time",
        "modified_time",
        "start_time",
        "end_time",
        "description",
        *promoted_sql_cols,
        "payload",
    ]
    missing = [c for c in keep if c not in df.columns]
    for c in missing:
        if c != "payload":
            df[c] = None
    return df[keep]


if __name__ == "__main__":
    pdf = activities_to_dataframe()
    clean = transform_activities(pdf)
    print(clean.head())
    print(f"Total filas: {len(clean)}")
