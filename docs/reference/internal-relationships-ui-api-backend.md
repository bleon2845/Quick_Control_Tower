# Relaciones internas — UI, API y Backend

Mapa de **quién llama a quién**: UI Next.js → API FastAPI → servicios → ETL → PostgreSQL.

---

## Rutas Next.js → API

| Ruta UI | Router API | Servicios principales |
|---------|------------|------------------------|
| `/platform/customer-kpi/inbound` | `/api/kpi/inbound/*` | `asn_analysis`, `filters`, `inbound_asn_pipeline`, `kpi_chart_data` |
| `/platform/customer-kpi/outbound` | `/api/kpi/outbound/*` | `out_analysis`, `filters`, `outbound_orders_pipeline`, `kpi_chart_data` |
| `/platform/finances/*` | `/api/finance/*` | `services/finance_*` |
| `/platform/commercial` | `/api/commercial/*` | `api/app/services/commercial/*` |
| `/platform/rates` | `/api/rates/*` | `easypost_rates_service` |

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

### Modo PostgreSQL (API / Next.js default)

```
inbound_service (FastAPI)
  → load_analytics_dataframe()                    [mintsoft_asn_analytics_transform]
    → SELECT mintsoft_asn_analytics
    → _merge_sql_into_analytics_row → prepare_analytics_dataframe_for_inbound
  → filters.apply_analysis_filters
  → asn_analysis.* (KPIs, gráficos, late ASN, top productos)
```

### Modo API (live Mintsoft)

```
inbound_service / asn_list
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

### Modo PostgreSQL (API / Next.js default)

```
outbound_service (FastAPI)
  → load_analytics_dataframe()                    [mintsoft_orders_analytics_transform]
  → filters + out_analysis
```

### Modo API

```
outbound_service / orders_list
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
| `services/columns.py` | API KPI inbound/outbound, pipelines ETL analytics |
| `services/filters.py` | API KPI inbound/outbound |
| `services/transform.py` | API KPI inbound/outbound (rama API live) |
| `services/loader.py` | Legacy upload tabular (sin UI activa) |

---

## Quién llama a upload

- Finances upload — `api/app/services/finance/upload_service.py` (Next.js settings).
- Rates upload — `api/app/services/rates/upload_service.py` (Next.js `/platform/rates`).

---

## Diagrama global simplificado

```mermaid
flowchart LR
    subgraph UI [Next.js]
        WEB[platform/*]
    end
    subgraph SVC [services]
        AAPI[api/*]
        ANA[asn_analysis / out_analysis]
        EPS[easypost_rates_service]
    end
    subgraph ETL [etl]
        SA[sync_mintsoft_asn]
        SO[sync_mintsoft_orders]
    end
    PG[(PostgreSQL)]
    WEB --> AAPI
    AAPI --> ANA
    AAPI --> EPS
    EPS --> PG
    SA --> PG
    SO --> PG
```

---

## Ver también

- [database-backend.md](database-backend.md) — diccionario de tablas
- [platform-web-ui.md](platform-web-ui.md) — rutas y módulos UI
- [python-modules-backend.md](python-modules-backend.md) — fichas por archivo `.py`
