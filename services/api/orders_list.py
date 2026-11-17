"""
Mintsoft Orders API — misma lógica que el dashboard Outbound (`api/app/services/kpi/outbound_service.py`).
"""

from __future__ import annotations

import os
import threading
import time as time_module
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import require_mintsoft_config

ORDERS_LIST_ENDPOINT = "/api/Order/List"

_LEGACY_CLIENT_IDS = [7, 11, 12, 42, 45, 51, 52, 54, 57, 56]
DEFAULT_PAGE_PARAM = "PageNo"
# Páginas API Order/List por cliente (ETL y Outbound). Sin entrada → default.
DEFAULT_MAX_PAGES_PER_CLIENT = 3
CLIENT_MAX_PAGES: dict[int, int] = {
    7: 1,
    11: 3,
    15: 1,
    42: 3,
    45: 10,
    49: 1,
    52: 3,
    53: 1,
    54: 1,
    56: 1,
    57: 6,
    59: 3,
}
# Compatibilidad con imports y docs anteriores.
MAX_PAGES_PER_CLIENT = DEFAULT_MAX_PAGES_PER_CLIENT
MAX_PAGES_ETL = DEFAULT_MAX_PAGES_PER_CLIENT
# Parar paginación si la página trae menos filas (evita páginas vacías repetidas).
ETL_PAGE_SHORT_LIMIT = 50
# Ventana por defecto del ETL (``SinceDespatchDate`` / ``ToDespatchDate`` en Mintsoft).
ETL_MONTHS_BACK_DEFAULT = 3
# Operational Overview: ``SinceDate`` / ``ToDate`` por ``OrderDate``.
OPERATIONAL_OVERVIEW_DAYS_BACK_DEFAULT = 15
# Fallback if ``mintsoft_client`` cannot be read. The live set is every active id.
OPERATIONAL_OVERVIEW_CLIENT_IDS = [42, 45, 49, 52, 57, 63]

CLIENT_IDS = [42, 52]

_thread_local = threading.local()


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


def _api_for_current_thread() -> BaseApiService:
    """``requests.Session`` por hilo (seguro con ThreadPoolExecutor)."""
    api = getattr(_thread_local, "api", None)
    if api is None:
        session = requests.Session()
        base_url, api_key = require_mintsoft_config()
        api = BaseApiService(
            base_url=base_url,
            api_key=api_key,
            timeout=int(os.environ.get("ETL_ORDERS_API_TIMEOUT", "90")),
            session=session,
        )
        _thread_local.api = api
    return api


def orders_despatch_date_range_params(
    *,
    months_back: int | None = None,
    since_date: datetime | None = None,
    to_date: datetime | None = None,
) -> Dict[str, str]:
    """
    Parámetros Mintsoft ``/api/Order/List`` por ``DespatchDate``.

    - ``SinceDespatchDate``: DespatchDate >= since
    - ``ToDespatchDate``: DespatchDate <= to
    """
    months = months_back
    if months is None:
        months = int(os.environ.get("ETL_ORDERS_MONTHS_BACK", str(ETL_MONTHS_BACK_DEFAULT)))

    to_dt = to_date or datetime.now(timezone.utc)
    if since_date is not None:
        since_dt = since_date
    else:
        since_dt = (to_dt - timedelta(days=max(1, months) * 30)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    return {
        "SinceDespatchDate": since_dt.strftime("%Y-%m-%dT00:00:00"),
        "ToDespatchDate": to_dt.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def orders_date_range_params(
    *,
    months_back: int | None = None,
    since_date: datetime | None = None,
    to_date: datetime | None = None,
) -> Dict[str, str]:
    """
    Parámetros Mintsoft ``/api/Order/List`` por ``OrderDate``.

    - ``SinceDate``: OrderDate >= since
    - ``ToDate``: OrderDate <= to

    Ver: Mintsoft Help — parámetros opcionales en Order/List (v2026.1.4+).
    """
    months = months_back
    if months is None:
        months = int(os.environ.get("ETL_ORDERS_MONTHS_BACK", str(ETL_MONTHS_BACK_DEFAULT)))

    to_dt = to_date or datetime.now(timezone.utc)
    if since_date is not None:
        since_dt = since_date
    else:
        since_dt = (to_dt - timedelta(days=max(1, months) * 30)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    return {
        "SinceDate": since_dt.strftime("%Y-%m-%dT00:00:00"),
        "ToDate": to_dt.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def orders_yesterday_to_today_params() -> Dict[str, str]:
    """``DespatchDate`` desde inicio de ayer UTC hasta ahora (UTC)."""
    now = datetime.now(timezone.utc)
    yesterday = (now - timedelta(days=1)).date()
    since = datetime(yesterday.year, yesterday.month, yesterday.day, tzinfo=timezone.utc)
    return orders_despatch_date_range_params(since_date=since, to_date=now)


def orders_operational_overview_date_params(
    *,
    days_back: int | None = None,
    since_date: datetime | None = None,
    to_date: datetime | None = None,
) -> Dict[str, str]:
    """
    Parámetros Mintsoft ``/api/Order/List`` para Operational Overview.

    - ``SinceDate``: OrderDate >= since (últimos N días por defecto)
    - ``ToDate``: OrderDate <= to
    """
    days = days_back
    if days is None:
        days = int(
            os.environ.get(
                "ETL_ORDERS_NEW_DAYS_BACK",
                str(OPERATIONAL_OVERVIEW_DAYS_BACK_DEFAULT),
            )
        )

    to_dt = to_date or datetime.now(timezone.utc)
    if since_date is not None:
        since_dt = since_date
    else:
        since_dt = (to_dt - timedelta(days=max(1, days))).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    return {
        "SinceDate": since_dt.strftime("%Y-%m-%dT00:00:00"),
        "ToDate": to_dt.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def describe_operational_overview_date_range(api_params: Dict[str, str]) -> str:
    """Mensaje legible para logs del ETL Operational Overview."""
    return (
        "Filtro OrderDate (Operational Overview) — "
        f"SinceDate={api_params['SinceDate']} ToDate={api_params['ToDate']}"
    )


def _api_params_include_date_filter(params: Dict[str, Any]) -> bool:
    keys = {str(k).strip().lower() for k in params}
    return bool(
        keys
        & {
            "sincedate",
            "sincedespatchdate",
            "todate",
            "todespatchdate",
        }
    )


def resolve_etl_orders_date_range(
    *,
    date_range_mode: str | None = None,
    months_back: int | None = None,
) -> tuple[Dict[str, str] | None, bool, int, str]:
    """
    Config de fechas del ETL Orders (misma semántica que ``sync_mintsoft_orders``).

    Returns:
        ``api_params`` — ``SinceDespatchDate``/``ToDespatchDate`` explícitos, o ``None``.
        ``use_date_filter`` — ``True`` para ventana en meses vía ``etl_orders_list_params``.
        ``months_back`` — meses si ``use_date_filter``.
        ``mode`` — valor normalizado de ``ETL_ORDERS_DATE_RANGE``.
    """
    mode = (
        date_range_mode
        if date_range_mode is not None
        else os.environ.get("ETL_ORDERS_DATE_RANGE", "yesterday_today")
    ).strip().lower()
    months = months_back
    if months is None:
        months = int(os.environ.get("ETL_ORDERS_MONTHS_BACK", str(ETL_MONTHS_BACK_DEFAULT)))

    if mode == "yesterday_today":
        return orders_yesterday_to_today_params(), False, months, mode
    if mode == "months":
        return None, True, months, mode
    return None, False, months, mode


def describe_etl_orders_date_range(
    api_params: Dict[str, str] | None,
    *,
    use_date_filter: bool,
    months_back: int,
    mode: str,
) -> str:
    """Mensaje legible para logs del ETL / validación."""
    if mode == "yesterday_today" and api_params:
        return (
            "Filtro despacho: ayer → hoy (UTC) — "
            f"SinceDespatchDate={api_params['SinceDespatchDate']} "
            f"ToDespatchDate={api_params['ToDespatchDate']}"
        )
    if mode == "months" and use_date_filter:
        return (
            f"Filtro despacho: últimos {months_back} mes(es) "
            "(ETL_ORDERS_DATE_RANGE=months)"
        )
    if mode == "none":
        return "Sin filtro SinceDespatchDate/ToDespatchDate (ETL_ORDERS_DATE_RANGE=none)"
    return (
        f"ETL_ORDERS_DATE_RANGE={mode!r} desconocido; "
        "sin filtro SinceDespatchDate/ToDespatchDate"
    )


def etl_orders_list_params(
    *,
    months_back: int | None = None,
    extra_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Params base del ETL: rango por despacho + opcionales (p. ej. desde env)."""
    params = orders_despatch_date_range_params(months_back=months_back)
    if extra_params:
        params.update(extra_params)
    return params


def get_order_client_ids_from_db() -> List[int]:
    """``mintsoft_id`` con ``active = 'Y'`` en ``mintsoft_client``."""
    try:
        from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

        return get_active_client_ids_from_db()
    except Exception:
        return list(_LEGACY_CLIENT_IDS)


def get_max_pages_for_client(client_id: int) -> int:
    """
    Páginas máximas de ``/api/Order/List`` para un ``client_id``.

    ``ETL_ORDERS_MAX_PAGES`` (si está definido) fuerza el mismo valor para todos.
    """
    raw_override = os.environ.get("ETL_ORDERS_MAX_PAGES", "").strip()
    if raw_override:
        return int(raw_override)
    return CLIENT_MAX_PAGES.get(int(client_id), DEFAULT_MAX_PAGES_PER_CLIENT)


def format_client_pages_plan(client_ids: List[int]) -> str:
    """Resumen legible ``client_id:paginas`` para logs."""
    return ", ".join(f"{cid}:{get_max_pages_for_client(cid)}" for cid in client_ids)


def get_etl_order_client_ids() -> List[int]:
    """
    Clientes del ETL — por defecto ``mintsoft_client`` con ``active = 'Y'``.

    - ``ETL_ORDERS_CLIENT_IDS=42,52`` — lista explícita (pruebas)
    - ``ETL_ORDERS_USE_OUTBOUND_CLIENTS=true`` — solo ``CLIENT_IDS`` de la página KPI
    """
    raw = os.environ.get("ETL_ORDERS_CLIENT_IDS", "").strip()
    if raw:
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    if os.environ.get("ETL_ORDERS_USE_OUTBOUND_CLIENTS", "").lower() in (
        "1",
        "true",
        "yes",
        "y",
    ):
        return list(CLIENT_IDS)
    return get_order_client_ids_from_db()


def get_operational_overview_client_ids() -> List[int]:
    """
    Clientes del ETL Operational Overview (``mintsoft_orders_new``).

    Por defecto: ``mintsoft_id`` con ``active = 'Y'`` en ``mintsoft_client``,
    el catálogo que actualiza ``sync_mintsoft_clients`` cada lunes 03:00 UTC.
    Override: ``ETL_ORDERS_NEW_CLIENT_IDS=42,45`` (pruebas).
    Si el catálogo no responde, usa ``OPERATIONAL_OVERVIEW_CLIENT_IDS``.
    """
    raw = os.environ.get("ETL_ORDERS_NEW_CLIENT_IDS", "").strip()
    if raw:
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    try:
        from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

        ids = get_active_client_ids_from_db()
    except Exception:
        ids = []
    return ids or list(OPERATIONAL_OVERVIEW_CLIENT_IDS)


def _build_params_with_client_id(
    base_params: Optional[Dict[str, Any]],
    client_id: int,
) -> Dict[str, Any]:
    params = dict(base_params or {})
    params["ClientId"] = client_id
    params["IncludeOrderItems"] = True
    return params


def _resolve_page_param_name(base_params: Optional[Dict[str, Any]]) -> str:
    if not base_params:
        return DEFAULT_PAGE_PARAM
    for key in base_params.keys():
        normalized = str(key).strip().lower()
        if normalized in {"pageno", "page", "page_no"}:
            return key
    return DEFAULT_PAGE_PARAM


def fetch_orders_list_for_client(
    client_id: int,
    *,
    endpoint: str = ORDERS_LIST_ENDPOINT,
    params: Optional[Dict[str, Any]] = None,
    max_pages: int | None = None,
    api: Optional[BaseApiService] = None,
    use_date_filter: bool | None = None,
    months_back: int | None = None,
    annotate_page: bool = False,
) -> List[Dict[str, Any]]:
    """``GET /api/Order/List`` paginado para un ``ClientId``."""
    if max_pages is None:
        max_pages = get_max_pages_for_client(client_id)
    http = api or _api_for_current_thread()
    base_params = dict(params or {})
    if use_date_filter is None:
        # Igual que Outbound: sin rango de fechas salvo que se pida explícitamente (ETL env).
        use_date_filter = os.environ.get("ETL_ORDERS_USE_DATE_FILTER", "false").lower() in (
            "1",
            "true",
            "yes",
            "y",
        )
    if use_date_filter and not _api_params_include_date_filter(base_params):
        base_params.update(orders_despatch_date_range_params(months_back=months_back))

    page_param_name = _resolve_page_param_name(base_params)
    rows: List[Dict[str, Any]] = []
    short_limit = int(os.environ.get("ETL_ORDERS_PAGE_SHORT_LIMIT", str(ETL_PAGE_SHORT_LIMIT)))

    max_retries = int(os.environ.get("ETL_ORDERS_API_RETRIES", "2"))

    for page_number in range(1, max_pages + 1):
        current_params = _build_params_with_client_id(base_params, client_id)
        current_params[page_param_name] = page_number

        response = None
        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                response = http.get(endpoint=endpoint, params=current_params)
                last_error = None
                break
            except Exception as error:
                last_error = error
                retryable = "Connection" in str(error) or "Timeout" in str(error)
                if attempt < max_retries and retryable:
                    time_module.sleep(1.5 * (attempt + 1))
                    continue
                print(
                    f"Error loading Orders for client {client_id} page {page_number}: {error}",
                    flush=True,
                )
                break
        if last_error is not None:
            break

        if response is None:
            break

        if not isinstance(response, list):
            print(
                f"Unexpected Orders response type for client {client_id} "
                f"page {page_number}: {type(response)}",
                flush=True,
            )
            break

        page_len = len(response)
        if page_len == 0:
            break

        for row in response:
            if isinstance(row, dict):
                row_copy = dict(row)
                row_copy["_requested_client_id"] = client_id
                if annotate_page:
                    row_copy["_api_page"] = page_number
                rows.append(row_copy)

        if page_len < short_limit:
            break

    return rows


def build_orders_detail_records(
    orders: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Filas detalle (cabecera + ITEM_*) sin pandas — ruta rápida para ETL.
    """
    detail_rows: List[Dict[str, Any]] = []

    for order in orders:
        if not isinstance(order, dict):
            continue

        order_copy = dict(order)
        order_items = order_copy.pop("OrderItems", None) or []
        order_copy.pop("OrderNameValues", None)

        flat_header = flatten_dict(order_copy)
        flat_header["_requested_client_id"] = flat_header.get(
            "_requested_client_id"
        ) or order.get("_requested_client_id")
        if order.get("_api_page") is not None:
            flat_header["_api_page"] = order.get("_api_page")

        if not order_items:
            detail_rows.append(_normalize_record_keys(flat_header))
            continue

        for item in order_items:
            if not isinstance(item, dict):
                continue
            item_copy = dict(item)
            item_copy.pop("OrderItemNameValues", None)
            flat_item = flatten_dict(item_copy)
            merged = {
                **flat_header,
                **{f"ITEM_{k}": v for k, v in flat_item.items()},
            }
            if order.get("_api_page") is not None:
                merged["_api_page"] = order.get("_api_page")
            detail_rows.append(_normalize_record_keys(merged))

    return detail_rows


def _fetch_orders_by_clients(
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    client_ids: Optional[List[int]] = None,
    *,
    max_pages_per_client: int | None = None,
    use_date_filter: bool = False,
    months_back: int | None = None,
    annotate_page: bool = False,
) -> List[Dict[str, Any]]:
    """Llama la API una vez por cliente y consolida filas (misma secuencia que Outbound)."""
    all_rows: List[Dict[str, Any]] = []
    client_ids = client_ids or CLIENT_IDS

    for client_id in client_ids:
        pages = (
            max_pages_per_client
            if max_pages_per_client is not None
            else get_max_pages_for_client(client_id)
        )
        all_rows.extend(
            fetch_orders_list_for_client(
                client_id,
                endpoint=endpoint,
                params=params,
                max_pages=pages,
                use_date_filter=use_date_filter,
                months_back=months_back,
                annotate_page=annotate_page,
            )
        )

    return all_rows


def fetch_orders_for_client_ids(
    client_ids: List[int],
    *,
    endpoint: str = ORDERS_LIST_ENDPOINT,
    max_pages_per_client: int | None = None,
    use_date_filter: bool = False,
    months_back: int | None = None,
    annotate_page: bool = False,
    params: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Misma carga que ``get_orders_dataframes`` / Outbound, con la lista de clientes indicada.
    ETL: ``client_ids`` = ``mintsoft_client`` con ``active='Y'``.
    """
    api_params = params
    if api_params is None and use_date_filter:
        api_params = etl_orders_list_params(months_back=months_back)
    return _fetch_orders_by_clients(
        endpoint=endpoint,
        params=api_params,
        client_ids=client_ids,
        max_pages_per_client=max_pages_per_client,
        use_date_filter=use_date_filter if api_params is None else False,
        months_back=months_back,
        annotate_page=annotate_page,
    )


def build_orders_dataframes_from_order_list(
    orders: List[Dict[str, Any]],
) -> Dict[str, pd.DataFrame]:
    """
    Cabecera aplanada + ``ITEM_*`` por línea (misma forma que Outbound / ETL).
    Órdenes sin ítems generan una fila de cabecera (``ITEM_ID`` ausente).
    """
    header_rows: List[Dict[str, Any]] = []
    detail_rows: List[Dict[str, Any]] = []
    order_namevalue_rows: List[Dict[str, Any]] = []
    order_item_namevalue_rows: List[Dict[str, Any]] = []

    for order in orders:
        if not isinstance(order, dict):
            continue

        order_copy = dict(order)
        order_items = order_copy.pop("OrderItems", None) or []
        order_name_values = order_copy.pop("OrderNameValues", None) or []

        flat_header = flatten_dict(order_copy)

        order_id = flat_header.get("ID")
        order_number = flat_header.get("OrderNumber")
        client_code = flat_header.get("CLIENT_CODE")
        requested_client_id = flat_header.get("_requested_client_id")

        header_rows.append(flat_header)

        for nv in order_name_values:
            if not isinstance(nv, dict):
                continue
            flat_nv = flatten_dict(nv)
            order_namevalue_rows.append(
                {
                    "ORDER_ID": order_id,
                    "ORDER_NUMBER": order_number,
                    "CLIENT_CODE": client_code,
                    "REQUESTED_CLIENT_ID": requested_client_id,
                    **flat_nv,
                }
            )

        if not order_items:
            detail_rows.append(dict(flat_header))
            continue

        for item in order_items:
            if not isinstance(item, dict):
                continue

            item_copy = dict(item)
            item_name_values = item_copy.pop("OrderItemNameValues", None) or []

            flat_item = flatten_dict(item_copy)
            item_id = flat_item.get("ID")
            item_sku = flat_item.get("SKU")

            detail_rows.append(
                {
                    **flat_header,
                    **{f"ITEM_{k}": v for k, v in flat_item.items()},
                }
            )

            for item_nv in item_name_values:
                if not isinstance(item_nv, dict):
                    continue
                flat_item_nv = flatten_dict(item_nv)
                order_item_namevalue_rows.append(
                    {
                        "ORDER_ID": order_id,
                        "ORDER_NUMBER": order_number,
                        "CLIENT_CODE": client_code,
                        "REQUESTED_CLIENT_ID": requested_client_id,
                        "ORDER_ITEM_ID": item_id,
                        "ITEM_SKU": item_sku,
                        **flat_item_nv,
                    }
                )

    df_orders_header = normalize_columns(pd.DataFrame(header_rows))
    df_orders_detail = normalize_columns(pd.DataFrame(detail_rows))
    df_order_namevalues = normalize_columns(pd.DataFrame(order_namevalue_rows))
    df_order_item_namevalues = normalize_columns(
        pd.DataFrame(order_item_namevalue_rows)
    )

    return {
        "orders_header": df_orders_header,
        "orders_detail": df_orders_detail,
        "order_namevalues": df_order_namevalues,
        "order_item_namevalues": df_order_item_namevalues,
    }


def get_orders_dataframes(
    endpoint: str,
    params: Dict[str, Any] | None = None,
    client_ids: List[int] | None = None,
    *,
    max_pages_per_client: int | None = None,
) -> Dict[str, pd.DataFrame]:
    response = _fetch_orders_by_clients(
        endpoint=endpoint,
        params=params,
        client_ids=client_ids,
        max_pages_per_client=max_pages_per_client,
        use_date_filter=False,
    )
    return build_orders_dataframes_from_order_list(response)
