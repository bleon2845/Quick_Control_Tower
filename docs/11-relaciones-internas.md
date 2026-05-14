# Relaciones internas

## Páginas Streamlit → servicios / APIs

| Página | Importa principalmente |
|--------|-------------------------|
| `Home.py` | `utils.ui` |
| `pages/Commercial_KPIs.py` | `services.api.bigin_deals` |
| `pages/Inbound_Client_KPIs.py` | `asn_list`, `transform`, `columns`, `filters`, `asn_analysis`, `loader`, `constants.asn_constants`, `utils` |
| `pages/Outbound_Client_KPIs.py` | `orders_list`, `transform`, `columns`, `filters`, `out_analysis`, `loader`, `utils` |
| `pages/Rates_EasyPost.py` | pandas, streamlit, secrets (EasyPost) |

## ETL → API → tablas PostgreSQL

| Script | Función extract | Función transform | Upsert / DDL | Tablas |
|--------|-----------------|-------------------|--------------|--------|
| `sync_bigin_deals.py` | `deals_to_dataframe` | `transform_deals` | `_upsert_statement` + `register_sync` | `bigin_deal`, `bigin_sync_deals_run` |
| `sync_bigin_activities.py` | `activities_to_dataframe` | `transform_activities` | `ensure_promoted_activity_columns` + upsert + `register_sync` | `bigin_activity`, `bigin_sync_activities_run` |

## Cadena Bigin (API)

```
sync_bigin_deals / Commercial_KPIs
  → deals_to_dataframe → get_bigin_deals / get_all_fields
    → get_bigin_access_token → bigin_config

sync_bigin_activities
  → activities_to_dataframe → fetch_all_activity_records
    → get_module_field_api_names → get_bigin_access_token
    → _get_records_page → get_bigin_access_token
  → transform_activities → get_promoted_activity_field_mapping
```

## Cadena WMS (órdenes / ASN)

```
Outbound_Client_KPIs
  → get_orders_dataframes(orders_list)
    → BaseApiService.get → services.config BASE_URL API_KEY

Inbound_Client_KPIs
  → get_asn_dataframes(asn_list)
    → BaseApiService.get → services.config
```

## `schema_bootstrap` → scripts SQL

`ensure_bigin_schema(engine)` ejecuta en orden:

1. `scripts/001_bigin_deals.sql`
2. `scripts/002_bigin_sync_deals_run.sql`
3. `scripts/003_bigin_activity.sql`
4. `scripts/004_bigin_sync_activities_run.sql`

## Quién llama a `loader_csv`

- `pages/Inbound_Client_KPIs.py` (`load_tabular_file`)
- `pages/Outbound_Client_KPIs.py` (`load_tabular_file`)

## Quién llama a `transform.extract_*`

- `Inbound_Client_KPIs` → `extract_asn_dataframes`
- `Outbound_Client_KPIs` → `extract_orders_dataframes`
