"""
Prueba ``GET /api/Order/List`` con ``SinceDespatchDate`` / ``ToDespatchDate`` = día anterior (UTC).

Solo consulta la API y muestra resumen en consola; no escribe en PostgreSQL.

Uso (desde la raíz del repo):
  python -m services.etl.sync_mintsoft_orders_yesterday_test

Clientes: mismos que ``sync_mintsoft_orders`` (``mintsoft_client`` con ``active='Y'``).

Variables opcionales (misma semántica que el ETL):
  ETL_ORDERS_CLIENT_IDS=42,52   — lista explícita (pruebas)
  ETL_ORDERS_USE_OUTBOUND_CLIENTS=true — solo clientes KPI outbound
  ETL_ORDERS_MAX_PAGES=3        — páginas máximas por cliente
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from services.api.orders_list import (
    ORDERS_LIST_ENDPOINT,
    build_orders_dataframes_from_order_list,
    fetch_orders_list_for_client,
    format_client_pages_plan,
    get_etl_order_client_ids,
    get_max_pages_for_client,
    orders_despatch_date_range_params,
)


def _yesterday_range_utc() -> dict[str, str]:
    """``DespatchDate`` >= inicio de ayer UTC y <= fin de ayer UTC."""
    today = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)
    since = datetime(yesterday.year, yesterday.month, yesterday.day, tzinfo=timezone.utc)
    to = since.replace(hour=23, minute=59, second=59)
    return orders_despatch_date_range_params(since_date=since, to_date=to)


def run_test() -> None:
    client_ids = get_etl_order_client_ids()
    if not client_ids:
        print(
            "No hay clientes activos (active='Y') en mintsoft_client. "
            "Ejecute: python -m services.etl.sync_mintsoft_clients"
        )
        return

    date_params = _yesterday_range_utc()
    pages_override = os.environ.get("ETL_ORDERS_MAX_PAGES", "").strip()

    print(f"\n{ORDERS_LIST_ENDPOINT}")
    print(f"SinceDespatchDate={date_params['SinceDespatchDate']}  ToDespatchDate={date_params['ToDespatchDate']}")
    print(f"Clientes active='Y': {client_ids}")
    if pages_override:
        print(f"Páginas por cliente (override): {pages_override}")
    else:
        print(f"Plan páginas: {format_client_pages_plan(client_ids)}")
    print()

    all_orders: list[dict] = []
    for idx, client_id in enumerate(client_ids, start=1):
        max_pages = int(pages_override) if pages_override else get_max_pages_for_client(client_id)
        rows = fetch_orders_list_for_client(
            client_id,
            params=date_params,
            max_pages=max_pages,
            use_date_filter=False,
            annotate_page=True,
        )
        print(f"  [{idx}/{len(client_ids)}] Cliente {client_id}: {len(rows)} órdenes")
        all_orders.extend(rows)

    frames = build_orders_dataframes_from_order_list(all_orders)
    df_detail = frames["orders_detail"]

    print(f"\nTotal órdenes API (cabeceras): {len(all_orders):,}")
    print(f"Total líneas detalle: {len(df_detail):,}")

    if not df_detail.empty:
        page_col = "API_PAGE" if "API_PAGE" in df_detail.columns else "_API_PAGE"
        if page_col in df_detail.columns:
            by_page = df_detail.groupby(page_col).size()
            print("\nLíneas por api_page:")
            for page, count in sorted(by_page.items(), key=lambda x: int(x[0])):
                print(f"  página {page}: {count:,}")

        date_col = next(
            (c for c in ("ORDERDATE", "ORDER_DATE") if c in df_detail.columns),
            None,
        )
        if date_col:
            print(f"\nRango {date_col} en respuesta:")
            print(f"  min: {df_detail[date_col].min()}")
            print(f"  max: {df_detail[date_col].max()}")


if __name__ == "__main__":
    run_test()
