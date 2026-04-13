import pandas as pd
from typing import Any, Dict, List

from services.api.base_api import BaseApiService
from services.api.utils import flatten_dict, normalize_columns
from services.config import BASE_URL, API_KEY


def get_asn_dataframes(
    endpoint: str,
    params: Dict[str, Any] | None = None,
) -> Dict[str, pd.DataFrame]:
    api = BaseApiService(base_url=BASE_URL, api_key=API_KEY)
    response = api.get(endpoint=endpoint, params=params)

    if response is None:
        raise ValueError("La API de ASN devolvió None.")

    if not isinstance(response, list):
        raise ValueError("La API de ASN debe devolver una lista.")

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

        header_rows.append(flat_header)

        for item in items or []:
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

            for nv in item_name_values or []:
                if not isinstance(nv, dict):
                    continue

                flat_nv = flatten_dict(nv)
                item_namevalue_rows.append({
                    "ASN_ID": asn_id,
                    "CLIENTSHORTNAME": client_shortname,
                    "POREFERENCE": po_reference,
                    "ASN_ITEM_ID": item_id,
                    "ITEM_SKU": item_sku,
                    **flat_nv,
                })

            for allocation in allocations or []:
                if not isinstance(allocation, dict):
                    continue

                flat_allocation = flatten_dict(allocation)
                allocation_rows.append({
                    "ASN_ID": asn_id,
                    "CLIENTSHORTNAME": client_shortname,
                    "POREFERENCE": po_reference,
                    "ASN_ITEM_ID": item_id,
                    "ITEM_SKU": item_sku,
                    **flat_allocation,
                })

    df_asn_header = normalize_columns(pd.DataFrame(header_rows))
    df_asn_detail = normalize_columns(pd.DataFrame(detail_rows))
    df_asn_item_allocations = normalize_columns(pd.DataFrame(allocation_rows))
    df_asn_item_namevalues = normalize_columns(pd.DataFrame(item_namevalue_rows))

    return {
        "asn_header": df_asn_header,
        "asn_detail": df_asn_detail,
        "asn_item_allocations": df_asn_item_allocations,
        "asn_item_namevalues": df_asn_item_namevalues,
    }