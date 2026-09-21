# Referencia de módulos Python — Backend

Convención de ficha (por archivo):

- **Propósito:** rol en una frase.
- **Funciones / clases:** las más importantes (no exhaustivo si el archivo es muy largo).
- **Dependencias:** imports externos o internos críticos.
- **Quién lo llama:** entrada al módulo.
- **Riesgos:** al modificar.
- **Ejemplo:** invocación típica.

---

## Tabla inventario (todos los `.py` del repo)

| Ruta | Propósito (resumen) | Llamado desde |
|------|---------------------|---------------|
| `web/src/app/platform/**` | Rutas Next.js (UI) | Navegador |
| `api/app/routers/*` | Endpoints REST | Next.js |
| `api/app/services/rates/*` | Rates EasyPost API | `routers/rates.py` |
| `generate_refresh_token.py` | OAuth authorization_code → tokens | Manual / CI |
| `api/app/services/kpi/inbound_service.py` | Dashboard inbound ASN (API) | FastAPI / Next.js |
| `api/app/services/kpi/outbound_service.py` | Dashboard outbound (API) | FastAPI / Next.js |
| `api/app/routers/kpi_in_full.py` | Settings IN FULL (upload/form/list/edit; delete admin; listado Outbound) | FastAPI / Next.js |
| `services/kpi_in_full.py` | Parse Excel + upsert/patch/delete ORDER+SKU; filtro CUSTOMER; join keys Approved | `kpi_in_full` router, outbound |
| `services/kpi_in_full_analysis.py` | Cards Faltantes/Sobrantes, pie por Type y combo mensual IN FULL | `outbound_service` |
| `api/app/services/finance/*` | Dashboard y settings Finances | FastAPI / Next.js |
| `api/app/services/commercial/*` | Commercial KPIs | FastAPI / Next.js |
| `scripts/check_database.py` | Test conexión PostgreSQL | CLI |
| `services/asn_analysis.py` | KPIs ASN, late ASN, top productos | `inbound_service`, `kpi_chart_data` |
| `services/inbound_asn_pipeline.py` | Normalización detail ASN para analytics | Inbound API, ETL ASN |
| `services/outbound_orders_pipeline.py` | Normalización detail órdenes | Outbound API, ETL orders |
| `services/easypost_rates_service.py` | Maestra, cotización API, persistencia PG | `api/app/services/rates`, ETL semanal |
| `services/bigin_config.py` | Constantes OAuth Bigin | `bigin_*` API y ETL |
| `services/columns.py` | Transformaciones de columnas DataFrame | Páginas KPI, pipelines |
| `services/config.py` | `BASE_URL`, `API_KEY` WMS (.env) | `orders_list`, `asn_list` |
| `services/database.py` | `engine` SQLAlchemy | ETL, PG en páginas/servicios |
| `services/filters.py` | Filtros por fecha/cliente/periodo | API KPI inbound/outbound |
| `services/loader.py` | CSV/Excel upload pipeline | Legacy (sin UI activa) |
| `services/out_analysis.py` | KPIs outbound, agregados y tablas | `outbound_service`, `kpi_chart_data` |
| `services/secrets_env.py` | Resolución secrets/env | Casi todos los servicios |
| `services/transform.py` | Separa dict API en DataFrames | API KPI (modo live) |
| `services/api/asn_list.py` | Cliente ASN multi-cliente | Inbound API / ETL |
| `services/api/orders_list.py` | Cliente órdenes multi-cliente | Outbound API / ETL |
| `services/api/client_list.py` | Lista clientes Mintsoft | ETL clients |
| `services/api/base_api.py` | Cliente HTTP genérico | APIs WMS |
| `services/api/bigin_*.py` | Bigin deals/activities/auth | Commercial, ETL |
| `services/api/utils.py` | `flatten_dict`, `normalize_columns` | APIs WMS |
| `services/constants/*.py` | Mapas renombrado y columnas EasyPost | Páginas y ETL |
| `services/etl/schema_bootstrap.py` | DDL `scripts/001–023` | Todos los sync |
| `services/etl/sync_mintsoft_*.py` | ETL Mintsoft list + analytics | CLI, scheduler |
| `services/etl/mintsoft_*_analytics_transform.py` | Refresh tablas analytics | Sync + API KPI PG |
| `services/etl/sync_easypost_weekly_rates.py` | Job domingo cotizaciones | CLI, scheduler |
| `services/etl/sync_run_log.py` | `etl_sync_run` | ETL Mintsoft/EasyPost |
| `services/etl/scheduler/scheduler.py` | APScheduler jobs ETL | Proceso largo / ops |
| `utils/formatters.py` | Formato numérico | Servicios compartidos |

---

## Plataforma web (`web/` + `api/`)

Ver [platform-web-ui.md](platform-web-ui.md) para rutas y módulos. La UI no usa Python en runtime de presentación.

---

## Raíz del proyecto

- **Propósito:** Intercambiar `BIGIN_OAUTH_CODE` por tokens en endpoint Zoho Accounts.
- **Parámetros:** variables de entorno `BIGIN_CLIENT_ID`, `BIGIN_CLIENT_SECRET`, `BIGIN_OAUTH_CODE`, opcional `ZOHO_ACCOUNTS_BASE`.
- **Retornos:** imprime JSON; `SystemExit` si error.
- **Dependencias:** `requests`.
- **Riesgos:** Código de autorización de un solo uso; no commitear salida con tokens.

## `scripts/`

### `scripts/check_database.py`

- **Propósito:** Verificar `DATABASE_URL` y `SELECT 1`.
- **Funciones:** `main() -> int` (códigos salida 0/1).
- **Dependencias:** `sqlalchemy`, `services.secrets_env`.
- **Quién lo llama:** `python scripts/check_database.py` (ajusta `sys.path` al repo).

---

## `services/` (raíz)

### `services/secrets_env.py`

- **Propósito:** Unificar lectura de variables de entorno y `config/secrets.toml` opcional.
- **Funciones:** `get_config_value`, `require_config`, `get_database_url`.
- **Parámetros:** claves string; `toml_section_key` opcional `(section, key)`.
- **Retornos:** `str | None` o `str` garantizado con `require_config`.
- **Riesgos:** Sin `.env` ni TOML, `require_config` falla en runtime.

### `services/database.py`

- **Propósito:** `engine` global SQLAlchemy.
- **Quién lo llama:** ETL, `easypost_rates_service`, `inventory_db`, transforms analytics, Inbound/Outbound/Rates en modo PG.
- **Riesgos:** **`raise` al importar** si falta `DATABASE_URL` — en Inventory importar `inventory_db` solo en rama online.

### `services/config.py`

- **Propósito:** `BASE_URL`, `API_KEY` desde `.env`.
- **Riesgos:** **`ValueError` al importar** si faltan variables.

### `services/bigin_config.py`

- **Propósito:** Resolver credenciales Bigin con `get_config_value` / `require_config`.
- **Exporta:** `BIGIN_CLIENT_ID`, `BIGIN_CLIENT_SECRET`, `BIGIN_REFRESH_TOKEN`, `BIGIN_BASE_URL`.

### `services/loader.py`

- **Propósito:** `load_csv` con encodings múltiples; `normalize_columns`; `validate_columns`; `loader_csv` pipeline.
- **Parámetros:** `file_bytes: bytes`, `required_columns: list`.
- **Retornos:** `pd.DataFrame` o `ValueError`.
- **Riesgos:** Normalización a MAYÚSCULAS debe alinearse con APIs y validaciones.

### `services/transform.py`

- **Propósito:** `extract_asn_dataframes`, `extract_orders_dataframes` — copian sub-tablas del dict API.
- **Retornos:** tuplas de `DataFrame`.
- **Riesgos:** Asume claves presentes en el dict; KeyError si cambia contrato API.

### `services/filters.py`

- **Propósito:** `apply_analysis_filters` y variantes para recortar DataFrames por año/mes/cliente/trimestre.
- **Parámetros:** nombres de columnas configurables.
- **Riesgos:** `dayfirst=True` en parseo de fechas afecta interpretación regional.

### `services/columns.py`

- **Propósito:** Biblioteca extensa de mutaciones sobre DataFrames (días hábiles, estados on-time, columnas derivadas, renombrados, etc.).
- **Riesgos:** Funciones interdependientes con páginas; probar Inbound/Outbound tras cambios; muchas firmas con valores por defecto sensibles al negocio.

### `services/asn_analysis.py`

- **Propósito:** Agregaciones on-time por PO reference, expected vs received, tablas derivadas para UI.
- **Funciones clave:** `calculate_poreference_on_time_summary`, `calculate_poreference_on_time_summary_by_type`, `calculate_expected_vs_received_by_period`, `build_late_asn_table` (ASN con línea `ON_TIME == LATE`, agrupado por `ID`), `build_top_received_products_table` (default `top_n=3`), `client_has_product_images`.
- **Quién lo llama:** `api/app/services/kpi/inbound_service.py`, `services/kpi_chart_data.py`.

### `services/inbound_asn_pipeline.py` / `services/outbound_orders_pipeline.py`

- **Propósito:** Alinear columnas y reglas de negocio del detail antes de analytics/KPIs (`transform_asn_detail_for_analytics`, equivalente orders).
- **Quién lo llama:** API KPI inbound/outbound y ETL `mintsoft_*_analytics_transform`.

### `services/easypost_rates_service.py`

- **Propósito:** Maestra de lanes, cotización EasyPost API, export Excel, upsert PG y corridas semanales.
- **Funciones clave:** `replace_master_rates`, `load_master_rates_dataframe`, `quote_dataframe`, `persist_quote_run`, `run_weekly_master_quotes`, `get_rates_from_easypost`.
- **Tablas:** `easypost_rates`, `easypost_rate_quote_run`, `easypost_rate_quotes`.
- **Quién lo llama:** `Rates_EasyPost.py`, `sync_easypost_weekly_rates`.

### `services/out_analysis.py`

- **Propósito:** Resúmenes outbound (despachos on-time, tiempos de proceso, tablas late, agregados para charts).
- **Dependencias:** `pandas`, `numpy`.
- **Quién lo llama:** `api/app/services/kpi/outbound_service.py`, `services/kpi_chart_data.py`.
- **Riesgos:** Archivo grande; cambios impactan KPIs y gráficos Next.js.

---

## `services/api/`

### `services/api/base_api.py`

- **Clase:** `BaseApiService.__init__(base_url, api_key, timeout=90)`; método `get(endpoint, params)`.
- **Retornos:** objeto JSON parseado (`list` o `dict` típico).
- **Excepciones:** `TimeoutError`, `ConnectionError`, `ValueError`.
- **Quién lo llama:** `orders_list`, `asn_list`.

### `services/api/utils.py`

- **Funciones:** `flatten_dict`, `normalize_columns` (y otras si existen en el archivo completo).
- **Quién lo llama:** clientes API de WMS.

### `services/api/bigin_auth.py`

- **Funciones:** `get_bigin_access_token() -> str`; `invalidate_bigin_access_token()`.
- **Propósito:** OAuth refresh con caché en memoria por proceso.
- **Riesgos:** Caché no compartida entre procesos múltiples; cada worker API tiene su propia caché en memoria.

### `services/api/bigin_deals.py`

- **Funciones:** `get_all_fields`, `get_bigin_deals(page=1, per_page=200)`, `deals_to_dataframe()`.
- **Retornos:** `deals_to_dataframe` → `pd.DataFrame` (posiblemente vacío).
- **Riesgos:** Solo primera página de deals; campos máx. 50 por request en API (el código une todos los nombres de campo — revisar límites Zoho si hay errores).

### `services/api/bigin_activities.py`

- **Funciones clave:** `get_activity_modules`, `get_module_field_api_names`, `fetch_all_activity_records`, `activities_to_dataframe`, `transform_activities`, `get_promoted_activity_field_mapping`, `api_name_to_sql_column`, `_sanitize_for_json`.
- **Riesgos:** Paginación intensiva; payload debe seguir siendo JSON válido.

### `services/api/orders_list.py`

- **Funciones:** `_build_params_with_client_id`, `_fetch_orders_by_clients`, `get_orders_dataframes(endpoint, params, client_ids)`.
- **Retornos:** `dict` de DataFrames (`orders_header`, `orders_detail`, …).
- **Constantes:** `CLIENT_IDS`, `MAX_PAGES_PER_CLIENT` — **ajustar para producción** (comentario en código).

### `services/api/asn_list.py`

- **Funciones:** análogas a orders; `get_asn_dataframes` → dict con `asn_detail`, etc.
- **Constantes:** `CLIENT_IDS` lista de clientes Mintsoft.

---

## `services/constants/`

### `services/constants/asn_constants.py`

- **Propósito:** Diccionarios como `ASN_DETAIL_RENAME_MAP` para alinear nombres de columnas ASN con el resto del pipeline.
- **Quién lo llama:** `Inbound_Client_KPIs`.

---

## `services/etl/`

### `services/etl/schema_bootstrap.py`

- **Funciones:** `ensure_bigin_schema`, `ensure_mintsoft_schema`, `ensure_mintsoft_asn_schema`, `ensure_mintsoft_orders_schema`, `ensure_easypost_schema`, `ensure_inventory_schema`, variantes `*_analytics_only`.
- **Propósito:** Ejecuta DDL idempotente desde `scripts/` (001–023 según dominio).
- **Riesgos:** Parser SQL por `;` — evitar `;` dentro de literales en DDL.

### `services/etl/mintsoft_asn_analytics_transform.py` / `mintsoft_orders_analytics_transform.py`

- **Propósito:** `refresh_mintsoft_*_analytics`, `load_analytics_dataframe` / `load_orders_analytics_dataframe` para UI.
- **Tablas:** `mintsoft_asn_analytics`, `mintsoft_orders_analytics`.
- **Quién lo llama:** sync Mintsoft, páginas Inbound/Outbound (modo PG).

### `services/etl/sync_mintsoft_clients.py` / `sync_mintsoft_asn.py` / `sync_mintsoft_orders.py`

- **Propósito:** Upsert listas crudas + refresh analytics + log `etl_sync_run`.
- **Ejemplo:** `python -m services.etl.sync_mintsoft_asn`

### `services/etl/sync_easypost_weekly_rates.py`

- **Propósito:** Job que invoca `run_weekly_master_quotes` sobre toda la maestra activa.
- **Programación:** `services/etl/scheduler/scheduler.py` (domingo 00:00, según config del repo).

### `services/etl/sync_run_log.py`

- **Propósito:** `begin_etl_sync` / `finish_etl_sync` / `register_etl_sync`, constantes `PIPELINE_*` para `etl_sync_run`.

### `services/etl/sync_bigin_deals.py`

- **Funciones:** `transform_deals`, `upsert_deals` (historial de `Stage` + upsert), `register_sync`, `run_sync` (incluye `refresh_bigin_deal_analytics`).
- **Tablas:** `bigin_deal`, `bigin_sync_deals_run`.
- **Ejemplo:** `python -m services.etl.sync_bigin_deals`

### `services/etl/bigin_deal_analytics_transform.py`

- **Funciones:** `strip_excluded_from_payload_dict`, `refresh_bigin_deal_analytics` (lee `bigin_deal` + `bigin_deal_stage_history`, escribe `bigin_deal_analytics` con timeline JSON y métricas de días entre etapas).
- **Tablas:** `bigin_deal_analytics` (destino).

### `services/etl/sync_bigin_activities.py`

- **Funciones:** `ensure_promoted_activity_columns`, `_upsert_statement`, `upsert_activities`, `register_sync`, `run_sync`.
- **Tablas:** `bigin_activity`, `bigin_sync_activities_run`.
- **Ejemplo:** `python -m services.etl.sync_bigin_activities`

---

## `utils/`

### `utils/ui.py`

- **Propósito:** HTML/CSS de marca, sidebar, banners, tarjetas KPI, **`render_product_ranking_cards`** (top productos inbound con `st.image`).
- **Riesgos:** `unsafe_allow_html=True` — sanitizar entradas si en el futuro hay contenido dinámico de usuario.

### `utils/formatters.py`

- **Propósito:** Funciones de formato numérico para UI.
- **Quién lo llama:** servicios compartidos y formatters de tablas.

---

## Grafo simplificado de imports (lectura rápida)

```mermaid
flowchart TD
    subgraph pages [screens + API]
        CK[Commercial_KPIs]
        IK[inbound_service]
        OK[outbound_service]
        RE[Rates_EasyPost]
        INV[Inventory]
    end
    subgraph api [services.api]
        BD[bigin_deals]
        OL[orders_list]
        AL[asn_list]
    end
    subgraph pg [PostgreSQL readers]
        AASN[mintsoft_asn_analytics_transform]
        AORD[mintsoft_orders_analytics_transform]
        EP[easypost_rates_service]
        IDB[inventory_db]
    end
    subgraph etl [services.etl]
        SD[sync_bigin_deals]
        SM[sync_mintsoft_*]
        SEP[sync_easypost_weekly_rates]
    end
    CK --> BD
    IK --> AASN
    IK --> AL
    OK --> AORD
    OK --> OL
    RE --> EP
    INV --> IDB
    SM --> pg
    SEP --> EP
    SD --> BD
```

Para más relaciones tabla ↔ proceso, ver [internal-relationships-ui-api-backend.md](internal-relationships-ui-api-backend.md) y [database-backend.md](database-backend.md).
