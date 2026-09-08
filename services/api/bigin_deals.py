"""Extracción de deals (Pipelines) desde Bigin / Zoho CRM.

No hay filtro incremental por ``Modified_Time``: cada sync pide **todos** los
registros (paginado) y el load hace UPSERT por ``zoho_id``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import requests

from services.api.bigin_auth import get_bigin_access_token
from services.bigin_config import BIGIN_BASE_URL

_PER_PAGE = 200
_MAX_FIELDS_PER_REQUEST = 50
_MODULE = "Pipelines"


def get_all_fields() -> list[str]:
    access_token = get_bigin_access_token()
    url = f"{BIGIN_BASE_URL}/settings/fields"
    headers = {"Authorization": f"Zoho-oauthtoken {access_token}"}
    params = {"module": _MODULE}
    response = requests.get(url, headers=headers, params=params, timeout=120)
    data = response.json()
    if "fields" not in data:
        raise RuntimeError(f"Error obteniendo fields: {data}")
    api_names: list[str] = []
    for field in data["fields"]:
        api_name = field.get("api_name")
        if api_name:
            api_names.append(api_name)
    return api_names


def _chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _flatten_value(value: Any) -> Any:
    if isinstance(value, dict):
        if "name" in value:
            return value.get("name")
        return str(value)
    if isinstance(value, list):
        return str(value)
    return value


def _get_records_page(
    *,
    fields_csv: str,
    page: int | None,
    page_token: str | None,
    per_page: int,
) -> dict[str, Any]:
    access_token = get_bigin_access_token()
    url = f"{BIGIN_BASE_URL}/{_MODULE}"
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
        raise RuntimeError(f"Error obteniendo deals: {data}")
    return data


def _merge_field_batches_one_page(
    *,
    page: int | None,
    page_token: str | None,
    field_batches: list[list[str]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    info: dict[str, Any] = {}
    for i, batch in enumerate(field_batches):
        payload = _get_records_page(
            fields_csv=",".join(batch),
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
            merged[str(rid)] = {**merged.get(str(rid), {}), **flat}
    return list(merged.values()), info


def fetch_all_deals() -> list[dict[str, Any]]:
    """Paginación completa (``more_records`` / ``next_page_token``). Sin filtro por fecha."""
    fields = get_all_fields()
    if not fields:
        return []
    field_batches = _chunks(fields, _MAX_FIELDS_PER_REQUEST)
    print(f"\nTOTAL CAMPOS: {len(fields)} (batches de ≤{_MAX_FIELDS_PER_REQUEST})\n")

    all_rows: list[dict[str, Any]] = []
    page = 1
    page_token: str | None = None
    page_iterations = 0

    while True:
        page_iterations += 1
        if page_iterations > 5000:
            raise RuntimeError("Límite de paginación alcanzado en Pipelines")
        merged, info = _merge_field_batches_one_page(
            page=page if page_token is None else None,
            page_token=page_token,
            field_batches=field_batches,
        )
        if not merged:
            break
        all_rows.extend(merged)
        print(f"  Página {page_iterations}: +{len(merged)} (acum={len(all_rows)})")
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


def get_bigin_deals(page: int = 1, per_page: int = 200) -> list[dict[str, Any]]:
    """Una sola página (compat). Preferir ``fetch_all_deals`` / ``deals_to_dataframe``."""
    fields = get_all_fields()
    batches = _chunks(fields, _MAX_FIELDS_PER_REQUEST) if fields else []
    if not batches:
        return []
    merged, _info = _merge_field_batches_one_page(
        page=page,
        page_token=None,
        field_batches=batches,
    )
    # per_page is honored by API via _PER_PAGE constant in page fetch; keep signature.
    _ = per_page
    return merged


def deals_to_dataframe() -> pd.DataFrame:
    deals = fetch_all_deals()
    if not deals:
        return pd.DataFrame()
    return pd.DataFrame(deals)


if __name__ == "__main__":
    df = deals_to_dataframe()
    print("\nDATAFRAME:\n")
    print(df.head())
    print("\nCOLUMNAS:\n")
    print(df.columns.tolist())
    print("\nTOTAL REGISTROS:")
    print(len(df))
