# Relaciones internas

Mapa de **quién llama a quién**: páginas Streamlit → servicios → ETL → PostgreSQL.

---

## Páginas Streamlit → servicios

| Página | Importa / usa principalmente |
|--------|------------------------------|
| `Home.py` | `utils.ui` |
| `pages/Commercial_KPIs.py` | `services.api.bigin_deals` |
| `pages/Inbound_Client_KPIs.py` | `asn_list`, `inbound_asn_pipeline`, `mintsoft_asn_analytics_transform`, `transform`, `columns`, `filters`, `asn_analysis`, `kpi_measurement_help`, `loader`, `constants.asn_constants`, `utils` |
| `pages/Outbound_Client_KPIs.py` | `orders_list`, `mintsoft_orders_analytics_transform`, `transform`, `columns`, `filters`, `out_analysis`, `kpi_measurement_help`, `loader`, `utils` |
| `pages/Rates_EasyPost.py` | `services.easypost_rates_service`, `constants.easypost_constants`, `database` (vía servicio) |
| `pages/Inventory.py` | `inventory_lookup`, `inventory_db` (modo online), `utils.ui` |

---

## ETL → API → tablas PostgreSQL

| Módulo ETL | Extract | Transform / refresh | Tablas escritas |
|------------|---------|---------------------|-----------------|
| `sync_bigin_deals.py` | `deals_to_dataframe` | `transform_deals` | `bigin_deal`, `bigin_sync_deals_run` |
| `sync_bigin_activities.py` | `activities_to_dataframe` | `transform_activities`, columnas promovidas | `bigin_activity`, `bigin_sync_activities_run` |
| `sync_mintsoft_clients.py` | Mintsoft `/api/Client` | — | `mintsoft_client`, `etl_sync_run` |
| `sync_mintsoft_asn.py` | `fetch_asn_list_for_client`, `build_asn_dataframes_from_asn_list` | `refresh_mintsoft_asn_analytics` | `mintsoft_asn_list`, `mintsoft_asn_analytics`, `etl_sync_run` |
| `sync_mintsoft_orders.py` | `fetch_orders_list_for_client`, `build_orders_dataframes_from_order_list` | `refresh_mintsoft_orders_analytics` | `mintsoft_orders_list`, `mintsoft_orders_analytics`, `etl_sync_run` |
| `sync_easypost_weekly_rates.py` | `easypost_rates` + API | cotización por fila | `easypost_rate_quote_run`, `easypost_rate_quotes`, `etl_sync_run` |

**Log unificado:** `services/etl/sync_run_log.py` (`register_etl_sync`, `PIPELINE_*`).

---

## Cadena Bigin

```
Commercial_KPIs
  → deals_to_dataframe()
    → get_bigin_deals / get_all_fields
      → get_bigin_access_token() → bigin_config / secrets_env

sync_bigin_deals
  → deals_to_dataframe → transform_deals → upsert → bigin_deal
  → register_sync → bigin_sync_deals_run

sync_bigin_activities
  → activities_to_dataframe → fetch_all_activity_records
    → get_module_field_api_names → get_bigin_access_token
  → transform_activities → upsert → bigin_activity
```

---

## Cadena Mintsoft ASN (Inbound)

### Modo PostgreSQL (UI default)

```
Inbound_Client_KPIs
  → load_analytics_dataframe()                    [mintsoft_asn_analytics_transform]
    → SELECT mintsoft_asn_analytics
    → _merge_sql_into_analytics_row → prepare_analytics_dataframe_for_inbound
  → filters.apply_analysis_filters
  → asn_analysis.* (KPIs, gráficos, late ASN, top productos)
```

### Modo API (UI)

```
Inbound_Client_KPIs
  → get_asn_dataframes()                          [asn_list]
    → get_asn_client_ids_from_db() → mintsoft_client active='Y'
    → BaseApiService.get → config.BASE_URL / API_KEY
  → extract_asn_dataframes()                        [transform]
  → transform_asn_detail_for_analytics()            [inbound_asn_pipeline]
  → (misma cadena filters + asn_analysis)
```

### ETL batch

```
sync_mintsoft_asn
  → ensure_mintsoft_asn_schema
  → por client_id: fetch_asn_list_for_client
  → build_asn_dataframes_from_asn_list → upsert mintsoft_asn_list
  → refresh_mintsoft_asn_analytics
      → lee mintsoft_asn_list (payload)
      → transform_asn_detail_for_analytics
      → upsert mintsoft_asn_analytics
```

---

## Cadena Mintsoft Orders (Outbound)

### Modo PostgreSQL (UI default)

```
Outbound_Client_KPIs
  → load_analytics_dataframe()                    [mintsoft_orders_analytics_transform]
  → filters + out_analysis
```

### Modo API

```
Outbound_Client_KPIs
  → get_orders_dataframes()                         [orders_list]
  → extract_orders_dataframes()                     [transform]
  → columnas / filtros / out_analysis
```

### ETL batch

```
sync_mintsoft_orders
  → ensure_mintsoft_orders_schema
  → upsert mintsoft_orders_list
  → refresh_mintsoft_orders_analytics
```

---

## Cadena EasyPost

```
Rates_EasyPost
  → easypost_rates_service.*
    → ensure_easypost_schema (primera escritura)
    → replace_master_rates → easypost_rates
    → quote_rates → API EasyPost → easypost_rate_quotes + easypost_rate_quote_run

sync_easypost_weekly_rates
  → lee easypost_rates
  → easypost_rates_service (cotización masiva)
  → easypost_rate_quote_run / easypost_rate_quotes
```

---

## Cadena Inventory

### Offline

```
Inventory.py
  → load_inventory_file → prepare_inventory_dataframe
  → build_scan_catalog_from_inventory
  → validate_scanned_location / validate_scanned_sku
  → lookup_inventory_row_by_location_sku
  → session_state inventory_scanned_rows
  → st.data_editor
```

### Online (PostgreSQL)

```
Inventory.py (modo Online)
  → ensure_online_inventory_schema → ensure_inventory_schema → 023_*.sql
  → save_inventory_snapshot
      → INSERT inventory_upload_run
      → INSERT inventory_upload_row (bulk)
  → insert_scan_validation (cada captura OK)
      → INSERT inventory_scan_validation
  → load_latest_inventory_snapshot (si no hay archivo en sesión)
      → SELECT último inventory_upload_run + rows
```

---

## `schema_bootstrap` → scripts SQL

| Función | Scripts (orden) |
|---------|-------------------|
| `ensure_bigin_schema` | `001`–`008` (ver código) |
| `ensure_mintsoft_schema` | `009` |
| `ensure_mintsoft_asn_schema` | `012`, `013`, `014`, `015` |
| `ensure_mintsoft_orders_schema` | `016`, `017`, `018`, `019` |
| `ensure_easypost_schema` | `020`, `021`, `022` |
| `ensure_inventory_schema` | `023` |
| `ensure_etl_log_schema` | `011` (invocado por las demás) |

---

## Transformaciones compartidas

| Módulo | Consumidores |
|--------|--------------|
| `services/columns.py` | Inbound, Outbound, pipelines inbound/outbound ETL analytics |
| `services/filters.py` | Inbound, Outbound |
| `services/transform.py` | Inbound, Outbound (rama API) |
| `services/loader.py` | Inbound, Outbound (upload tabular legacy) |

---

## Quién llama a `loader` / upload

- `pages/Inbound_Client_KPIs.py` — funciones locales de carga tabular (si aplica en página).
- `pages/Outbound_Client_KPIs.py` — idem.
- `pages/Inventory.py` — `load_inventory_file` en `inventory_lookup` (no `loader.py`).

---

## Diagrama global simplificado

```mermaid
flowchart LR
    subgraph UI [Streamlit]
        IK[Inbound]
        OK[Outbound]
        INV[Inventory]
        EP[Rates_EasyPost]
    end
    subgraph SVC [services]
        AAPI[api/*]
        ANA[asn_analysis / out_analysis]
        IDB[inventory_db]
        EPS[easypost_rates_service]
    end
    subgraph ETL [etl]
        SA[sync_mintsoft_asn]
        SO[sync_mintsoft_orders]
    end
    PG[(PostgreSQL)]
    IK --> PG
    IK --> AAPI
    OK --> PG
    OK --> AAPI
    INV --> IDB
    IDB --> PG
    EP --> EPS
    EPS --> PG
    SA --> PG
    SO --> PG
```

---

## Ver también

- [03-base-de-datos.md](03-base-de-datos.md) — diccionario de tablas
- [05-streamlit.md](05-streamlit.md) — flujo UX por página
- [07-referencia-modulos-python.md](07-referencia-modulos-python.md) — fichas por archivo `.py`
