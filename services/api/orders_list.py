import pandas as pd
from typing import Any, Dict, List, Optional

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import BASE_URL, API_KEY

# List of clients
CLIENT_IDS = [42, 52] # This list is on Mintsoft, list of clients to production: [7, 11, 12, 42, 45, 51, 52, 54, 57, 56]
DEFAULT_PAGE_PARAM = "PageNo"
MAX_PAGES_PER_CLIENT = 10 # This is for testing purposes, change to 1000 for production


def _build_params_with_client_id(
    base_params: Optional[Dict[str, Any]],
    client_id: int,
) -> Dict[str, Any]:
    """
    Build request params for each client call.
    Always includes:
    - ClientId
    - IncludeOrderItems = True
    """
    params = dict(base_params or {})
    params["ClientId"] = client_id
    params["IncludeOrderItems"] = True
    return params


def _fetch_orders_by_clients(
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    client_ids: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    """
    Calls Orders API once per client and consolidates rows.
    """
    api = BaseApiService(base_url=BASE_URL, api_key=API_KEY, timeout=90)
    all_rows: List[Dict[str, Any]] = []
    client_ids = client_ids or CLIENT_IDS

    def resolve_page_param_name(base_params: Optional[Dict[str, Any]]) -> str:
        if not base_params:
            return DEFAULT_PAGE_PARAM

        for key in base_params.keys():
            normalized = str(key).strip().lower()
            if normalized in {"pageno", "page", "page_no"}:
                return key

        return DEFAULT_PAGE_PARAM

    for client_id in client_ids:
        page_param_name = resolve_page_param_name(params)

        for page_number in range(1, MAX_PAGES_PER_CLIENT + 1):
            current_params = _build_params_with_client_id(params, client_id)
            current_params[page_param_name] = page_number

            try:
                response = api.get(endpoint=endpoint, params=current_params)
            except Exception as error:
                print(f"Error loading Orders for client {client_id} page {page_number}: {error}")
                break

            if response is None:
                break

            if not isinstance(response, list):
                print(
                    f"Unexpected Orders response type for client {client_id} "
                    f"page {page_number}: {type(response)}"
                )
                break

            # Stop paging when API returns no more rows.
            if len(response) == 0:
                break

            for row in response:
                if isinstance(row, dict):
                    row_copy = dict(row)
                    row_copy["_requested_client_id"] = client_id
                    all_rows.append(row_copy)

    return all_rows


def get_orders_dataframes(
    endpoint: str,
    params: Dict[str, Any] | None = None,
    client_ids: List[int] | None = None,
) -> Dict[str, pd.DataFrame]:
    response = _fetch_orders_by_clients(
        endpoint=endpoint,
        params=params,
        client_ids=client_ids,
    )

    header_rows: List[Dict[str, Any]] = []
    detail_rows: List[Dict[str, Any]] = []
    order_namevalue_rows: List[Dict[str, Any]] = []
    order_item_namevalue_rows: List[Dict[str, Any]] = []

    for order in response:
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
            order_namevalue_rows.append({
                "ORDER_ID": order_id,
                "ORDER_NUMBER": order_number,
                "CLIENT_CODE": client_code,
                "REQUESTED_CLIENT_ID": requested_client_id,
                **flat_nv,
            })

        for item in order_items:
            if not isinstance(item, dict):
                continue

            item_copy = dict(item)
            item_name_values = item_copy.pop("OrderItemNameValues", None) or []

            flat_item = flatten_dict(item_copy)
            item_id = flat_item.get("ID")
            item_sku = flat_item.get("SKU")

            detail_rows.append({
                **flat_header,
                **{f"ITEM_{k}": v for k, v in flat_item.items()},
            })

            for item_nv in item_name_values:
                if not isinstance(item_nv, dict):
                    continue

                flat_item_nv = flatten_dict(item_nv)
                order_item_namevalue_rows.append({
                    "ORDER_ID": order_id,
                    "ORDER_NUMBER": order_number,
                    "CLIENT_CODE": client_code,
                    "REQUESTED_CLIENT_ID": requested_client_id,
                    "ORDER_ITEM_ID": item_id,
                    "ITEM_SKU": item_sku,
                    **flat_item_nv,
                })

    df_orders_header = normalize_columns(pd.DataFrame(header_rows))
    df_orders_detail = normalize_columns(pd.DataFrame(detail_rows))
    df_order_namevalues = normalize_columns(pd.DataFrame(order_namevalue_rows))
    df_order_item_namevalues = normalize_columns(pd.DataFrame(order_item_namevalue_rows))

    return {
        "orders_header": df_orders_header,
        "orders_detail": df_orders_detail,
        "order_namevalues": df_order_namevalues,
        "order_item_namevalues": df_order_item_namevalues,
    }