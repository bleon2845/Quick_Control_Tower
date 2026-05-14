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
| `analysis.py` | Script local de ejemplo (Excel) | Manual |
| `core/config.py` | Rutas `BASE_DIR`, `ASSETS_DIR`, `LOGO_PATH` | `utils.ui` (indirecto) |
| `generate_refresh_token.py` | OAuth authorization_code → tokens | Manual / CI |
| `pages/Commercial_KPIs.py` | UI deals Bigin | Streamlit |
| `pages/Inbound_Client_KPIs.py` | Dashboard inbound ASN | Streamlit |
| `pages/Outbound_Client_KPIs.py` | Dashboard outbound órdenes | Streamlit |
| `pages/Rates_EasyPost.py` | Tarifas EasyPost | Streamlit |
| `scripts/check_database.py` | Test conexión PostgreSQL | CLI |
| `services/asn_analysis.py` | KPIs y resúmenes ASN | `Inbound_Client_KPIs` |
| `services/bigin_config.py` | Constantes OAuth Bigin | `bigin_*` API y ETL |
| `services/columns.py` | Transformaciones de columnas DataFrame | Páginas KPI, análisis |
| `services/config.py` | `BASE_URL`, `API_KEY` WMS (.env) | `orders_list`, `asn_list` |
| `services/database.py` | `engine` SQLAlchemy | ETL sync Bigin |
| `services/filters.py` | Filtros por fecha/cliente/periodo | Páginas KPI |
| `services/loader.py` | CSV/Excel upload pipeline | Páginas KPI |
| `services/out_analysis.py` | KPIs outbound, gráficos Plotly | `Outbound_Client_KPIs` |
| `services/secrets_env.py` | Resolución secrets/env | Casi todos los servicios |
| `services/transform.py` | Separa dict API en DataFrames | Páginas KPI |
| `services/api/asn_list.py` | Cliente ASN multi-cliente | Inbound |
| `services/api/base_api.py` | Cliente HTTP genérico | `asn_list`, `orders_list` |
| `services/api/bigin_activities.py` | Extract/transform actividades Bigin | ETL activities |
| `services/api/bigin_auth.py` | Token OAuth cacheado | `bigin_*` |
| `services/api/bigin_deals.py` | Extract deals Bigin | ETL deals, Commercial KPIs |
| `services/api/bigin_fields.py` | Metadata campos Pipelines | Utilidad / debug |
| `services/api/orders_list.py` | Cliente órdenes multi-cliente/página | Outbound |
| `services/api/utils.py` | `flatten_dict`, `normalize_columns` | `asn_list`, `orders_list` |
| `services/constants/asn_constants.py` | Mapas renombrado ASN | Inbound |
| `services/etl/__init__.py` | Paquete ETL (vacío) | — |
| `services/etl/schema_bootstrap.py` | DDL desde `scripts/` | Sync deals y activities |
| `services/etl/sync_bigin_deals.py` | Job ETL deals | CLI |
| `services/etl/sync_bigin_activities.py` | Job ETL activities | CLI |
| `services/tests/test_asn_api.py` | Tests ASN | pytest |
| `services/tests/test_orders_api.py` | Tests órdenes | pytest |

---

## Raíz del proyecto

### `Home.py`

- **Propósito:** Página principal Streamlit: branding, visión, enlaces conceptuales.
- **Funciones:** uso directo de `st.*` y helpers `utils.ui`.
- **Parámetros / retornos:** N/A (script Streamlit).
- **Dependencias:** `streamlit`, `utils.ui`.
- **Quién lo llama:** `streamlit run Home.py`.
- **Riesgos:** Cambios de rutas en `core/config` si se referencian assets.
- **Ejemplo:** `streamlit run Home.py`

### `analysis.py`

- **Propósito:** Script de exploración local (`read_excel`); **no** conectado al flujo de la app.
- **Riesgos:** Rutas hardcodeadas; no usar como referencia de producción.

### `generate_refresh_token.py`

- **Propósito:** Intercambiar `BIGIN_OAUTH_CODE` por tokens en endpoint Zoho Accounts.
- **Parámetros:** variables de entorno `BIGIN_CLIENT_ID`, `BIGIN_CLIENT_SECRET`, `BIGIN_OAUTH_CODE`, opcional `ZOHO_ACCOUNTS_BASE`.
- **Retornos:** imprime JSON; `SystemExit` si error.
- **Dependencias:** `requests`.
- **Riesgos:** Código de autorización de un solo uso; no commitear salida con tokens.

---

## `core/`

### `core/config.py`

- **Propósito:** `BASE_DIR`, `ASSETS_DIR`, `LOGO_PATH` basados en `Path`.
- **Retornos:** constantes de ruta.
- **Dependencias:** `pathlib`.
- **Quién lo llama:** típicamente UI que cargue logo.
- **Riesgos:** Cambiar `parent.parent` rompe rutas si se mueve el archivo.

---

## `pages/`

### `pages/Commercial_KPIs.py`

- **Propósito:** Botón “Consultar Deals”, tabla, descarga CSV/Excel.
- **Funciones:** flujo lineal en `st.button` callback implícito.
- **Dependencias:** `streamlit`, `pandas`, `services.api.bigin_deals.deals_to_dataframe`.
- **Riesgos:** Misma limitación de paginación que `get_bigin_deals`; no usa PostgreSQL.

### `pages/Inbound_Client_KPIs.py`

- **Propósito:** Dashboard inbound: carga de archivo, API ASN, filtros, métricas Plotly.
- **Funciones:** `load_tabular_file` local; orquesta llamadas a `get_asn_dataframes`, `extract_asn_dataframes`, funciones de `columns`, `filters`, `asn_analysis`.
- **Dependencias:** APIs, `loader`, `transform`, `plotly`, `utils.ui`, `formatters`.
- **Riesgos:** Archivo muy grande; imports requieren `.env` válido si se usa API.

### `pages/Outbound_Client_KPIs.py`

- **Propósito:** Análogo a inbound para órdenes salientes.
- **Funciones:** `load_tabular_file`, `build_orders_detail_export_view`, orquestación de KPIs.
- **Dependencias:** `orders_list`, `out_analysis`, `columns`, `filters`, `loader`, `utils`.
- **Riesgos:** `MAX_PAGES_PER_CLIENT` en `orders_list` limita datos en pruebas.

### `pages/Rates_EasyPost.py`

- **Propósito:** Flujos de cotización con EasyPost (formularios, tablas).
- **Dependencias:** `streamlit`, `pandas`, openpyxl donde aplique.
- **Riesgos:** Revisar claves en secrets al rotar API key.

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
- **Riesgos:** **`raise` al importar** si falta `DATABASE_URL` — no importar en páginas ligeras.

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

- **Propósito:** Resúmenes de puntualidad y cantidades esperadas vs recibidas por periodo / tipo.
- **Dependencias:** `pandas`, `numpy`.
- **Quién lo llama:** `Inbound_Client_KPIs`.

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

### `services/api/bigin_fields.py`

- **Propósito:** Utilidad para inspeccionar metadata de campos (`settings/fields`).
- **Quién lo llama:** principalmente ejecución manual `__main__`.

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

- **Función:** `ensure_bigin_schema(engine: Engine)`.
- **Propósito:** Ejecuta DDL desde `scripts/001…007` en transacciones por archivo.
- **Riesgos:** `_sql_statements` quita líneas que son solo comentarios `--` y luego divide por `;`. Evitar `;` dentro de strings literales en DDL; comentarios de línea con `;` ya no rompen el parseo.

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

## `services/tests/`

### `test_orders_api.py` / `test_asn_api.py`

- **Propósito:** Tests de integración/smoke contra API real o mocks según implementación.
- **Riesgos:** Requieren credenciales o stubs; no ejecutar en CI sin configuración.

---

## `utils/`

### `utils/ui.py`

- **Propósito:** HTML/CSS de marca, sidebar, banners, componentes de página usados por `Home` y páginas KPI.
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
    end
    subgraph api [services.api]
        BD[bigin_deals]
        BA[bigin_activities]
        OL[orders_list]
        AL[asn_list]
    end
    subgraph etl [services.etl]
        SD[sync_bigin_deals]
        SA[sync_bigin_activities]
    end
    CK --> BD
    IK --> AL
    OK --> OL
    SD --> BD
    SA --> BA
```

Para más relaciones tabla ↔ proceso, ver [11-relaciones-internas.md](11-relaciones-internas.md) y [03-base-de-datos.md](03-base-de-datos.md).
