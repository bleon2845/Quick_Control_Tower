import pandas as pd
from typing import Any, Dict, List

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import BASE_URL, API_KEY


def get_orders_dataframes(
    endpoint: str,
    params: Dict[str, Any] | None = None,
) -> Dict[str, pd.DataFrame]:
    api = BaseApiService(base_url=BASE_URL, api_key=API_KEY)
    response = api.get(endpoint=endpoint, params=params)

    if not isinstance(response, list):
        raise ValueError("La API de Orders debe devolver una lista.")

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

        header_rows.append(flat_header)

        for nv in order_name_values:
            if not isinstance(nv, dict):
                continue

            flat_nv = flatten_dict(nv)
            order_namevalue_rows.append({
                "ORDER_ID": order_id,
                "ORDER_NUMBER": order_number,
                "CLIENT_CODE": client_code,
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