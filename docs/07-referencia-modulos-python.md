# Referencia de módulos Python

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
| `Home.py` | Landing Streamlit | `streamlit run` |
| `generate_refresh_token.py` | OAuth authorization_code → tokens | Manual / CI |
| `pages/Commercial_KPIs.py` | UI deals Bigin | Streamlit |
| `pages/Inbound_Client_KPIs.py` | Dashboard inbound ASN (PG/API) | Streamlit |
| `pages/Outbound_Client_KPIs.py` | Dashboard outbound (PG/API) | Streamlit |
| `pages/Rates_EasyPost.py` | Maestra + cotizaciones EasyPost | Streamlit |
| `pages/Inventory.py` | Pistoleo inventario offline/online | Streamlit |
| `scripts/check_database.py` | Test conexión PostgreSQL | CLI |
| `services/asn_analysis.py` | KPIs ASN, late ASN, top productos | `Inbound_Client_KPIs`, `kpi_measurement_help` |
| `services/inbound_asn_pipeline.py` | Normalización detail ASN para analytics | Inbound, ETL ASN |
| `services/outbound_orders_pipeline.py` | Normalización detail órdenes | Outbound, ETL orders |
| `services/inventory_lookup.py` | Catálogo escaneo, match fila inventario | `Inventory.py` |
| `services/inventory_db.py` | Snapshot y validaciones en PostgreSQL | `Inventory.py` (online) |
| `services/easypost_rates_service.py` | Maestra, cotización API, persistencia PG | `Rates_EasyPost`, ETL semanal |
| `services/kpi_measurement_help.py` | Ayudas UI on-time, tablas late/top | Inbound/Outbound |
| `services/bigin_config.py` | Constantes OAuth Bigin | `bigin_*` API y ETL |
| `services/columns.py` | Transformaciones de columnas DataFrame | Páginas KPI, pipelines |
| `services/config.py` | `BASE_URL`, `API_KEY` WMS (.env) | `orders_list`, `asn_list` |
| `services/database.py` | `engine` SQLAlchemy | ETL, PG en páginas/servicios |
| `services/filters.py` | Filtros por fecha/cliente/periodo | Páginas KPI |
| `services/loader.py` | CSV/Excel upload pipeline | Páginas KPI |
| `services/out_analysis.py` | KPIs outbound, gráficos Plotly | `Outbound_Client_KPIs` |
| `services/secrets_env.py` | Resolución secrets/env | Casi todos los servicios |
| `services/transform.py` | Separa dict API en DataFrames | Páginas KPI (modo API) |
| `services/api/asn_list.py` | Cliente ASN multi-cliente | Inbound (API) |
| `services/api/orders_list.py` | Cliente órdenes multi-cliente | Outbound (API) |
| `services/api/client_list.py` | Lista clientes Mintsoft | ETL clients |
| `services/api/base_api.py` | Cliente HTTP genérico | APIs WMS |
| `services/api/bigin_*.py` | Bigin deals/activities/auth | Commercial, ETL |
| `services/api/utils.py` | `flatten_dict`, `normalize_columns` | APIs WMS |
| `services/constants/*.py` | Mapas renombrado y columnas EasyPost | Páginas y ETL |
| `services/etl/schema_bootstrap.py` | DDL `scripts/001–023` | Todos los sync |
| `services/etl/sync_mintsoft_*.py` | ETL Mintsoft list + analytics | CLI, scheduler |
| `services/etl/mintsoft_*_analytics_transform.py` | Refresh tablas analytics | Sync + Inbound/Outbound PG |
| `services/etl/sync_easypost_weekly_rates.py` | Job domingo cotizaciones | CLI, scheduler |
| `services/etl/sync_run_log.py` | `etl_sync_run` | ETL Mintsoft/EasyPost |
| `services/etl/scheduler/scheduler.py` | APScheduler jobs ETL | Proceso largo / ops |
| `utils/ui.py` | Estilos, KPI cards, ranking productos | Todas las páginas |
| `utils/formatters.py` | Formato numérico UI | Inbound principalmente |

---

## Raíz del proyecto

### `Home.py`

- **Propósito:** Página principal Streamlit: branding, visión, enlaces conceptuales.
- **Funciones:** uso directo de `st.*` y helpers `utils.ui`.
- **Parámetros / retornos:** N/A (script Streamlit).
- **Dependencias:** `streamlit`, `utils.ui`.
- **Quién lo llama:** `streamlit run Home.py`.
- **Ejemplo:** `streamlit run Home.py`

### `generate_refresh_token.py`

- **Propósito:** Intercambiar `BIGIN_OAUTH_CODE` por tokens en endpoint Zoho Accounts.
- **Parámetros:** variables de entorno `BIGIN_CLIENT_ID`, `BIGIN_CLIENT_SECRET`, `BIGIN_OAUTH_CODE`, opcional `ZOHO_ACCOUNTS_BASE`.
- **Retornos:** imprime JSON; `SystemExit` si error.
- **Dependencias:** `requests`.
- **Riesgos:** Código de autorización de un solo uso; no commitear salida con tokens.

---

## `pages/`

### `pages/Commercial_KPIs.py`

- **Propósito:** Botón “Consultar Deals”, tabla, descarga CSV/Excel.
- **Funciones:** flujo lineal en `st.button` callback implícito.
- **Dependencias:** `streamlit`, `pandas`, `services.api.bigin_deals.deals_to_dataframe`.
- **Riesgos:** Misma limitación de paginación que `get_bigin_deals`; no usa PostgreSQL.

### `pages/Inbound_Client_KPIs.py`

- **Propósito:** KPIs inbound ASN con pestañas TOTAL / NORMAL / RETURN; fuente **PostgreSQL** (`load_analytics_dataframe`) o **API** (`get_asn_dataframes`).
- **Flujo:** `transform_asn_detail_for_analytics` → filtros sidebar → `asn_analysis` (on-time, expected vs received) → gráficos → **Late ASN table** + **Top 3 productos** (si cliente ≠ All y hay URLs de imagen).
- **Dependencias:** `inbound_asn_pipeline`, `mintsoft_asn_analytics_transform`, `asn_analysis`, `kpi_measurement_help`, `columns`, `filters`, `utils.ui` (`render_product_ranking_cards`).
- **Riesgos:** Sin ETL previo el modo PG está vacío; caché Streamlit — botón refresh PG.

### `pages/Outbound_Client_KPIs.py`

- **Propósito:** KPIs outbound; default **`mintsoft_orders_analytics`** vía `load_orders_analytics_dataframe` o API `get_orders_dataframes`.
- **Dependencias:** `mintsoft_orders_analytics_transform`, `out_analysis`, `outbound_orders_pipeline`, `columns`, `filters`, `kpi_measurement_help`.
- **Riesgos:** `MAX_PAGES_PER_CLIENT` en API; analytics no recalcula pedidos DESPATCHED/CANCELLED salvo `ETL_ORDERS_ANALYTICS_REFRESH_ALL`.

### `pages/Rates_EasyPost.py`

- **Propósito:** Subir/reemplazar maestra `easypost_rates`, cotización ad-hoc, historial de corridas (`easypost_rate_quote_run`).
- **Dependencias:** `easypost_rates_service` (`replace_master_rates`, `quote_dataframe`, `persist_quote_run`, `load_quotes_for_run`), `easypost_constants`, `database.engine`.
- **Riesgos:** Requiere `DATABASE_URL` y DDL EasyPost; API key en secrets.

### `pages/Inventory.py`

- **Propósito:** Validación por pistoleo **ubicación → SKU** contra archivo maestro (Excel/CSV).
- **Modos:** `inventory_mode` en session — **Offline** (solo `inventory_scanned_rows` en sesión) u **Online** (snapshot + `insert_scan_validation` en PG).
- **Flujo:** subir archivo → `inventory_lookup.load_inventory_file` / `build_scan_catalog` → escaneos → `lookup_inventory_row_by_location_sku` → fila en `st.data_editor` → `_sync_captures_from_dataframe`.
- **Online:** `save_inventory_snapshot` al cargar archivo; `load_latest_inventory_snapshot` si no hay archivo en sesión; `ensure_online_inventory_schema` al elegir modo.
- **Dependencias:** `inventory_lookup`, `inventory_db` (import diferido), `utils.ui`.
- **Riesgos:** `database.py` falla al importar sin `DATABASE_URL` — modo online solo si está configurada.

---

## `scripts/`

### `scripts/check_database.py`

- **Propósito:** Verificar `DATABASE_URL` y `SELECT 1`.
- **Funciones:** `main() -> int` (códigos salida 0/1).
- **Dependencias:** `sqlalchemy`, `services.secrets_env`.
- **Quién lo llama:** `python scripts/check_database.py` (ajusta `sys.path` al repo).

---

## `services/` (raíz)

### `services/secrets_env.py`

- **Propósito:** Unificar lectura de env y `.streamlit/secrets.toml` (Streamlit singleton cuando existe).
- **Funciones:** `get_config_value`, `require_config`, `get_database_url`.
- **Parámetros:** claves string; `toml_section_key` opcional `(section, key)`.
- **Retornos:** `str | None` o `str` garantizado con `require_config`.
- **Riesgos:** Comportamiento distinto fuera de Streamlit si no existe TOML (solo env).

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
- **Quién lo llama:** `Inbound_Client_KPIs`, `kpi_measurement_help`.

### `services/inbound_asn_pipeline.py` / `services/outbound_orders_pipeline.py`

- **Propósito:** Alinear columnas y reglas de negocio del detail antes de analytics/KPIs (`transform_asn_detail_for_analytics`, equivalente orders).
- **Quién lo llama:** Páginas KPI (API) y ETL `mintsoft_*_analytics_transform`.

### `services/inventory_lookup.py`

- **Propósito:** Validación de columnas del archivo, catálogo de ubicaciones/SKU/pallets, match de fila al escanear.
- **Funciones clave:** `load_inventory_file`, `build_scan_catalog`, `validate_scanned_location` / `validate_scanned_sku`, `lookup_inventory_row_by_location_sku`, `export_scanned_rows_to_documents`.
- **Constantes:** `INVENTORY_FILE_COLUMNS`, formatos pallet.
- **Quién lo llama:** `pages/Inventory.py`.

### `services/inventory_db.py`

- **Propósito:** Persistencia modo online: snapshots de carga y validaciones OK por pistoleo.
- **Funciones:** `ensure_online_inventory_schema`, `save_inventory_snapshot`, `load_latest_inventory_snapshot`, `insert_scan_validation`.
- **Tablas:** `inventory_upload_run`, `inventory_upload_row`, `inventory_scan_validation` (script `023`).
- **Riesgos:** Llama `ensure_inventory_schema` vía bootstrap; requiere `DATABASE_URL`.

### `services/easypost_rates_service.py`

- **Propósito:** Maestra de lanes, cotización EasyPost API, export Excel, upsert PG y corridas semanales.
- **Funciones clave:** `replace_master_rates`, `load_master_rates_dataframe`, `quote_dataframe`, `persist_quote_run`, `run_weekly_master_quotes`, `get_rates_from_easypost`.
- **Tablas:** `easypost_rates`, `easypost_rate_quote_run`, `easypost_rate_quotes`.
- **Quién lo llama:** `Rates_EasyPost.py`, `sync_easypost_weekly_rates`.

### `services/kpi_measurement_help.py`

- **Propósito:** Textos de ayuda y secciones Streamlit reutilizables (on-time, late ASN, top productos).
- **Quién lo llama:** Inbound y Outbound KPI pages.

### `services/out_analysis.py`

- **Propósito:** Resúmenes outbound (despachos on-time, tiempos de proceso, métricas VSM, gráficos Plotly).
- **Dependencias:** `pandas`, `numpy`, `plotly`.
- **Quién lo llama:** `Outbound_Client_KPIs`.
- **Riesgos:** Archivo grande; cambios impactan muchas visualizaciones.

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
- **Riesgos:** Caché no compartida entre procesos múltiples; cada worker Streamlit tiene su propia caché.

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

- **Propósito:** `register_etl_sync`, constantes `PIPELINE_*` para `etl_sync_run`.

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
- **Quién lo llama:** principalmente Inbound.

---

## Grafo simplificado de imports (lectura rápida)

```mermaid
flowchart TD
    subgraph pages [pages]
        CK[Commercial_KPIs]
        IK[Inbound_Client_KPIs]
        OK[Outbound_Client_KPIs]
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

Para más relaciones tabla ↔ proceso, ver [11-relaciones-internas.md](11-relaciones-internas.md) y [03-base-de-datos.md](03-base-de-datos.md).
