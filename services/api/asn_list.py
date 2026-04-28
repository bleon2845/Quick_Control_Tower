import pandas as pd
from typing import Any, Dict, List, Optional

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import BASE_URL, API_KEY

# List of clients
CLIENT_IDS = [7, 11, 12, 42, 45, 51, 52, 54, 57, 56]# This list is on Mintsoft, search clients

def _build_params_with_client_id(
    base_params: Optional[Dict[str, Any]],
    client_id: int,
) -> Dict[str, Any]:
    """
    Construye los parámetros para cada llamada por cliente.
    Incluye:
    - ClientId
    - IncludeASNItems = True (para traer los items)
    """
    params = dict(base_params or {})

    params["ClientId"] = client_id #Parameter with list of clients
    params["IncludeASNItems"] = True  #Parameter to include items for each ASN

    return params


def _fetch_asn_by_clients(
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    client_ids: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    """
    Consulta la API una vez por cada cliente y consolida la respuesta.
    """
    api = BaseApiService(base_url=BASE_URL, api_key=API_KEY, timeout=90)

    all_rows: List[Dict[str, Any]] = []
    client_ids = client_ids or CLIENT_IDS

    for client_id in client_ids:
        current_params = _build_params_with_client_id(params, client_id)

        try:
            response = api.get(endpoint=endpoint, params=current_params)
        except Exception as error:
            print(f"Error loading ASN for client {client_id}: {error}")
            continue

        if response is None:
            continue

        if not isinstance(response, list):
            print(f"Unexpected response type for client {client_id}: {type(response)}")
            continue

        for row in response:
            if isinstance(row, dict):
                row_copy = dict(row)
                row_copy["_requested_client_id"] = client_id
                all_rows.append(row_copy)

    return all_rows


def get_asn_dataframes(
    endpoint: str,
    params: Dict[str, Any] | None = None,
    client_ids: List[int] | None = None,
) -> Dict[str, pd.DataFrame]:
    response = _fetch_asn_by_clients(
        endpoint=endpoint,
        params=params,
        client_ids=client_ids,
    )

    header_rows: List[Dict[str, Any]] = []
    detail_rows: List[Dict[str, Any]] = []
    allocation_rows: List[Dict[str, Any]] = []
    item_namevalue_rows: List[Dict[str, Any]] = []

    for asn in response:
        if not isinstance(asn, dict):
            continue

        asn_copy = dict(asn)
        items = asn_copy.pop("Items", None) or []

        flat_header = flatten_dict(asn_copy)

        asn_id = flat_header.get("ID")
        client_shortname = flat_header.get("CLIENTSHORTNAME")
        po_reference = flat_header.get("POReference")
        requested_client_id = flat_header.get("_requested_client_id")

        header_rows.append(flat_header)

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

    df_asn_header = normalize_columns(pd.DataFrame(header_rows))
    df_asn_detail = normalize_columns(pd.DataFrame(detail_rows))
    df_asn_item_allocations = normalize_columns(pd.DataFrame(allocation_rows))
    df_asn_item_namevalues = normalize_columns(pd.DataFrame(item_namevalue_rows))

    return {
        "asn_detail": df_asn_detail,
        "asn_item_allocations": df_asn_item_allocations,
        "asn_item_namevalues": df_asn_item_namevalues,
    }