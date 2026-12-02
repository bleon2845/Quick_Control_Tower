from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pandas as pd

from typing import Any, Dict, List, Optional

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import require_mintsoft_config

ASN_LIST_ENDPOINT = "/api/ASN/List"

_LEGACY_CLIENT_IDS = [7, 11, 12, 42, 45, 51, 52, 54, 57, 56]

ETL_ASN_BOOKED_IN_DAYS_DEFAULT = 5

# Claves posibles de ítems en la respuesta Mintsoft (PascalCase / camelCase).
_ASN_ITEMS_KEYS = ("Items", "items", "ASNItems", "asnItems")


def get_asn_client_ids_from_db() -> List[int]:
    """``mintsoft_id`` con ``active = 'Y'`` en ``mintsoft_client``."""
    try:
        from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

        return get_active_client_ids_from_db()
    except Exception:
        return list(_LEGACY_CLIENT_IDS)


def get_etl_asn_client_ids() -> List[int]:
    """
    Clientes del ETL ASN — por defecto ``mintsoft_client`` con ``active = 'Y'``.

    ``ETL_ASN_CLIENT_IDS=42,52`` — lista explícita (pruebas / validación).
    """
    raw = os.environ.get("ETL_ASN_CLIENT_IDS", "").strip()
    if raw:
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    return get_asn_client_ids_from_db()


def asn_booked_in_interval_params(
    *,
    days_back: int | None = None,
    start_dt: datetime | None = None,
    end_dt: datetime | None = None,
) -> Dict[str, str]:
    """
    Ventana ``BookedInStartInterval`` / ``BookedInEndInterval`` para ``/api/ASN/List``.

    Por defecto: inicio del día UTC de hace N días (00:00) → ahora (UTC).
    """
    days = days_back
    if days is None:
        days = int(os.environ.get("ETL_ASN_BOOKED_IN_DAYS", str(ETL_ASN_BOOKED_IN_DAYS_DEFAULT)))

    end = end_dt or datetime.now(timezone.utc)
    if start_dt is not None:
        start = start_dt
    else:
        start_date = (end - timedelta(days=max(1, days))).date()
        start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)

    return {
        "BookedInStartInterval": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "BookedInEndInterval": end.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def resolve_etl_asn_api_params() -> tuple[Dict[str, Any], str]:
    """
    Parámetros de ``/api/ASN/List`` para ETL y validación.

    ``ETL_ASN_DATE_RANGE`` (default ``booked_in_interval``):
    - ``booked_in_interval`` — ``BookedInStartInterval`` / ``BookedInEndInterval`` (5 días)
    - ``none`` — sin filtros de fecha (~100 ASN recientes)
    - ``custom`` — ``ETL_ASN_SINCE_DATE``, ``ETL_ASN_TO_DATE`` (legacy)

    ``ETL_ASN_STATUS_ID`` → ``ASNStatusId`` (opcional).
    """
    mode = os.environ.get("ETL_ASN_DATE_RANGE", "booked_in_interval").strip().lower()
    params: Dict[str, Any] = {}

    if mode == "none":
        pass
    elif mode == "custom":
        since = os.environ.get("ETL_ASN_SINCE_DATE", "").strip()
        to_date = os.environ.get("ETL_ASN_TO_DATE", "").strip()
        if since:
            params["SinceDate"] = since
        if to_date:
            params["ToDate"] = to_date
    else:
        mode = "booked_in_interval"
        params.update(asn_booked_in_interval_params())

    status_id = os.environ.get("ETL_ASN_STATUS_ID", "").strip()
    if status_id:
        params["ASNStatusId"] = int(status_id)

    return params, mode


def describe_etl_asn_api_params(api_params: Dict[str, Any], *, mode: str) -> str:
    """Mensaje legible para logs del ETL / validación ASN."""
    if mode == "none" or not api_params:
        return (
            "Sin filtros BookedIn en la API "
            "(~100 ASN recientes por cliente; IncludeASNItems=True)"
        )
    if mode == "booked_in_interval":
        start = api_params.get("BookedInStartInterval", "?")
        end = api_params.get("BookedInEndInterval", "?")
        days = os.environ.get("ETL_ASN_BOOKED_IN_DAYS", str(ETL_ASN_BOOKED_IN_DAYS_DEFAULT))
        msg = (
            f"Filtro BookedIn: últimos {days} día(s) — "
            f"BookedInStartInterval={start} BookedInEndInterval={end}"
        )
        if api_params.get("ASNStatusId") is not None:
            msg += f" ASNStatusId={api_params['ASNStatusId']}"
        return msg
    parts = [f"ETL_ASN filtros API ({mode}):"]
    for key, value in sorted(api_params.items()):
        parts.append(f"  {key}={value!r}")
    return "\n".join(parts)


def _normalize_record_keys(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        str(k)
        .strip()
        .replace(".", "_")
        .replace(" ", "_")
        .replace("-", "_")
        .upper(): v
        for k, v in row.items()
    }


def _build_params_with_client_id(

    base_params: Optional[Dict[str, Any]],

    client_id: int,

) -> Dict[str, Any]:

    """

    Parámetros por cliente — misma lógica que el dashboard Inbound.

    ``IncludeASNItems`` obligatorio para traer líneas de cada ASN.

    """

    params = dict(base_params or {})

    params["ClientId"] = client_id

    params["IncludeASNItems"] = True

    return params





def _pop_asn_items(asn: Dict[str, Any]) -> List[Dict[str, Any]]:

    """Extrae y elimina la lista de ítems del dict ASN (varias convenciones de nombre)."""

    for key in _ASN_ITEMS_KEYS:

        if key not in asn:

            continue

        raw = asn.pop(key)

        if raw is None:

            return []

        if isinstance(raw, list):

            return [x for x in raw if isinstance(x, dict)]

        if isinstance(raw, dict):

            return [raw]

    return []





def fetch_asn_list_for_client(

    client_id: int,

    *,

    endpoint: str = ASN_LIST_ENDPOINT,

    params: Optional[Dict[str, Any]] = None,

    timeout: int = 90,

) -> List[Dict[str, Any]]:

    """Una llamada API por ``client_id`` (máx. ~100 ASN recientes por cliente)."""

    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)

    current_params = _build_params_with_client_id(params, client_id)

    response = api.get(endpoint=endpoint, params=current_params)



    if response is None:

        return []

    if not isinstance(response, list):

        raise TypeError(

            f"Respuesta inesperada para cliente {client_id}: "

            f"se esperaba list, recibió {type(response)}"

        )

    return [row for row in response if isinstance(row, dict)]


def fetch_asn_for_client_ids(
    client_ids: List[int],
    *,
    params: Optional[Dict[str, Any]] = None,
    annotate_client_seq: bool = False,
) -> List[Dict[str, Any]]:
    """Una llamada ``/api/ASN/List`` por cliente; consolida la respuesta."""
    all_rows: List[Dict[str, Any]] = []
    for seq, client_id in enumerate(client_ids, start=1):
        try:
            response = fetch_asn_list_for_client(client_id, params=params)
        except Exception as error:
            print(f"Error loading ASN for client {client_id}: {error}")
            continue
        for row in response:
            if not isinstance(row, dict):
                continue
            row_copy = dict(row)
            row_copy["_requested_client_id"] = client_id
            if annotate_client_seq:
                row_copy["_api_client_seq"] = seq
            all_rows.append(row_copy)
    return all_rows


def build_asn_detail_records(asn_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Filas detalle (cabecera + ITEM_*) sin pandas — ruta rápida para ETL validación."""
    detail_rows: List[Dict[str, Any]] = []

    for asn in asn_list:
        if not isinstance(asn, dict):
            continue

        asn_copy = dict(asn)
        items = _pop_asn_items(asn_copy)
        flat_header = flatten_dict(asn_copy)
        flat_header["_requested_client_id"] = flat_header.get(
            "_requested_client_id"
        ) or asn.get("_requested_client_id")
        if asn.get("_api_client_seq") is not None:
            flat_header["_api_client_seq"] = asn.get("_api_client_seq")

        if not items:
            detail_rows.append(_normalize_record_keys(flat_header))
            continue

        for item in items:
            if not isinstance(item, dict):
                continue
            item_copy = dict(item)
            item_copy.pop("ASNItemAllocations", None)
            item_copy.pop("ASNItemNameValues", None)
            flat_item = flatten_dict(item_copy)
            merged = {
                **flat_header,
                **{f"ITEM_{k}": v for k, v in flat_item.items()},
            }
            if asn.get("_api_client_seq") is not None:
                merged["_api_client_seq"] = asn.get("_api_client_seq")
            detail_rows.append(_normalize_record_keys(merged))

    return detail_rows


def _fetch_asn_by_clients(

    endpoint: str,

    params: Optional[Dict[str, Any]] = None,

    client_ids: Optional[List[int]] = None,

) -> List[Dict[str, Any]]:

    """Consulta la API una vez por cada cliente y consolida la respuesta."""

    all_rows: List[Dict[str, Any]] = []

    client_ids = client_ids if client_ids is not None else get_asn_client_ids_from_db()



    for client_id in client_ids:

        try:

            response = fetch_asn_list_for_client(

                client_id, endpoint=endpoint, params=params

            )

        except Exception as error:

            print(f"Error loading ASN for client {client_id}: {error}")

            continue



        for row in response:

            row_copy = dict(row)

            row_copy["_requested_client_id"] = client_id

            all_rows.append(row_copy)



    return all_rows





def build_asn_dataframes_from_asn_list(

    asn_list: List[Dict[str, Any]],

) -> Dict[str, pd.DataFrame]:

    """

    Misma transformación que usa el dashboard Inbound vía ``get_asn_dataframes``:

    cabecera aplanada + ``ITEM_*`` por línea, ``normalize_columns`` al final.

    """

    detail_rows: List[Dict[str, Any]] = []

    allocation_rows: List[Dict[str, Any]] = []

    item_namevalue_rows: List[Dict[str, Any]] = []



    for asn in asn_list:

        if not isinstance(asn, dict):

            continue



        asn_copy = dict(asn)

        items = _pop_asn_items(asn_copy)

        flat_header = flatten_dict(asn_copy)



        asn_id = flat_header.get("ID")

        client_shortname = flat_header.get("CLIENTSHORTNAME")

        po_reference = flat_header.get("POReference") or flat_header.get("POREFERENCE")

        requested_client_id = flat_header.get("_requested_client_id")



        if not items:

            detail_rows.append(dict(flat_header))

            continue



        for item in items:

            if not isinstance(item, dict):

                continue



            item_copy = dict(item)

            allocations = item_copy.pop("ASNItemAllocations", None) or []

            item_name_values = item_copy.pop("ASNItemNameValues", None) or []



            flat_item = flatten_dict(item_copy)

            item_id = flat_item.get("ID")

            item_sku = flat_item.get("SKU")



            detail_rows.append({

                **flat_header,

                **{f"ITEM_{k}": v for k, v in flat_item.items()},

            })



            for nv in item_name_values:

                if not isinstance(nv, dict):

                    continue

                flat_nv = flatten_dict(nv)

                item_namevalue_rows.append({

                    "ASN_ID": asn_id,

                    "CLIENTSHORTNAME": client_shortname,

                    "POREFERENCE": po_reference,

                    "REQUESTED_CLIENT_ID": requested_client_id,

                    "ASN_ITEM_ID": item_id,

                    "ITEM_SKU": item_sku,

                    **flat_nv,

                })



            for allocation in allocations:

                if not isinstance(allocation, dict):

                    continue

                flat_allocation = flatten_dict(allocation)

                allocation_rows.append({

                    "ASN_ID": asn_id,

                    "CLIENTSHORTNAME": client_shortname,

                    "POREFERENCE": po_reference,

                    "REQUESTED_CLIENT_ID": requested_client_id,

                    "ASN_ITEM_ID": item_id,

                    "ITEM_SKU": item_sku,

                    **flat_allocation,

                })



    df_asn_detail = normalize_columns(pd.DataFrame(detail_rows))

    df_asn_item_allocations = normalize_columns(pd.DataFrame(allocation_rows))

    df_asn_item_namevalues = normalize_columns(pd.DataFrame(item_namevalue_rows))



    return {

        "asn_detail": df_asn_detail,

        "asn_item_allocations": df_asn_item_allocations,

        "asn_item_namevalues": df_asn_item_namevalues,

    }





def asn_response_to_detail_rows(

    asn_list: List[Dict[str, Any]],

    *,

    requested_client_id: int | None = None,

) -> List[Dict[str, Any]]:

    """Filas ``asn_detail`` normalizadas (misma salida que el dashboard)."""

    if requested_client_id is not None:

        asn_list = [

            {**dict(a), "_requested_client_id": requested_client_id}

            if isinstance(a, dict)

            else a

            for a in asn_list

        ]

    frames = build_asn_dataframes_from_asn_list(asn_list)

    df = frames["asn_detail"]

    if df.empty:

        return []

    return df.to_dict(orient="records")





def get_asn_dataframes(

    endpoint: str = ASN_LIST_ENDPOINT,

    params: Dict[str, Any] | None = None,

    client_ids: List[int] | None = None,

) -> Dict[str, pd.DataFrame]:

    response = _fetch_asn_by_clients(

        endpoint=endpoint,

        params=params,

        client_ids=client_ids,

    )

    return build_asn_dataframes_from_asn_list(response)





def get_asn_dataframes_from_db() -> Dict[str, pd.DataFrame]:

    """Lee ``staging.mintsoft_asn_line`` con columnas ya normalizadas en ``row_payload``."""

    from sqlalchemy import text



    from services.database import engine



    with engine.connect() as conn:

        rows = conn.execute(

            text(

                """

                SELECT row_payload

                FROM staging.mintsoft_asn_line

                ORDER BY client_id, asn_id, asn_item_id

                """

            )

        ).fetchall()



    if not rows:

        empty = pd.DataFrame()

        return {

            "asn_detail": empty,

            "asn_item_allocations": empty,

            "asn_item_namevalues": empty,

        }



    payloads = [r[0] if isinstance(r[0], dict) else dict(r[0]) for r in rows]

    df_asn_detail = pd.DataFrame(payloads)

    if not df_asn_detail.empty:

        df_asn_detail.columns = [

            str(c).strip().replace(".", "_").upper() for c in df_asn_detail.columns

        ]

    empty = pd.DataFrame()

    return {

        "asn_detail": df_asn_detail,

        "asn_item_allocations": empty,

        "asn_item_namevalues": empty,

    }


