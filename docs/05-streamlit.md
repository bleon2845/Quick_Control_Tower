# Streamlit: páginas y flujo UI

## Configuración multipágina

- **Entrada:** `Home.py` en la raíz del repo.
- **Rutas adicionales:** `pages/*.py` (el nombre del archivo define orden y etiqueta en el menú lateral).
- **Ejecución:** `streamlit run Home.py` desde la raíz del proyecto.

## Estilos y utilidades compartidas

| Módulo | Uso |
|--------|-----|
| `utils/ui.py` | `apply_global_styles`, `render_sidebar_brand`, `page_header`, tarjetas KPI, ranking productos inbound |
| `utils/formatters.py` | Formato numérico regional (miles con punto) |
| `services/kpi_measurement_help.py` | Textos de ayuda on-time, tablas late ASN, ranking top productos |

## Autenticación

Por defecto **sin login de aplicación** (`QCT_AUTH_DISABLED=true`): quien tenga la URL accede a las páginas. Login opcional vía `utils/auth.py` si IT define `QCT_AUTH_DISABLED=false` y `QCT_AUTH_*`. Ver [DEPLOY.md](../DEPLOY.md).

Los secretos (`secrets.toml` / variables de entorno) autentican hacia APIs externas y PostgreSQL.

---

## Resumen de páginas

| Archivo | Propósito | Fuente de datos principal |
|---------|-----------|---------------------------|
| `Home.py` | Landing corporativa | Ninguna |
| `pages/Commercial_KPIs.py` | Consulta deals Bigin | API Bigin (live) |
| `pages/Inbound_Client_KPIs.py` | KPIs inbound ASN | **PostgreSQL** `mintsoft_asn_analytics` (default) o API |
| `pages/Outbound_Client_KPIs.py` | KPIs outbound órdenes | **PostgreSQL** `mintsoft_orders_analytics` (default) o API |
| `pages/Rates_EasyPost.py` | Maestra y cotizaciones EasyPost | PostgreSQL + API EasyPost |
| `pages/Inventory.py` | Pistoleo ubicación → SKU | Archivo en sesión; opcional PostgreSQL |

---

## Flujo detallado por página

### `Home.py`

1. `st.set_page_config` + `ui.apply_global_styles()` + sidebar.
2. Hero y tarjetas informativas (`feature_card`).
3. Sin llamadas a `database.py` ni APIs.

---

### `pages/Commercial_KPIs.py`

```mermaid
sequenceDiagram
    participant U as Usuario
    participant P as Commercial_KPIs
    participant API as bigin_deals
    U->>P: Consultar Deals
    P->>API: deals_to_dataframe()
    API-->>P: DataFrame
    P->>U: Tabla + descarga CSV/Excel
```

- **No usa PostgreSQL** en la UI (aunque `sync_bigin_deals` llene `bigin_deal` en batch).
- **Servicios:** `services.api.bigin_deals.deals_to_dataframe` → OAuth vía `bigin_auth`.

---

### `pages/Inbound_Client_KPIs.py`

#### Fuente de datos (sidebar → Data connection)

| Modo | Carga | Servicios |
|------|-------|-----------|
| **PostgreSQL** (default) | `load_analytics_dataframe()` | `services/etl/mintsoft_asn_analytics_transform` |
| **API Mintsoft** | `get_asn_dataframes()` | `services/api/asn_list.py` |

Tras obtener datos:

1. `transform_asn_detail_for_analytics` (`services/inbound_asn_pipeline.py`) si viene de API o ya aplicado en analytics.
2. `_finalize_inbound_views` → `filters.apply_analysis_filters` (año, mes, Q, cliente).
3. `asn_analysis.calculate_poreference_on_time_summary` (+ por tipo NORMAL/RETURN).
4. Tarjetas KPI + `render_inbound_measurement_panels`.
5. Pestañas **TOTAL / NORMAL / RETURN** con gráficos históricos (`render_type_historical_charts`).
6. Bajo gráfico on-time: tabla **Late ASNs** y **Top 3 productos** (si cliente tiene `ITEM_PRODUCTIMAGEURL`).
7. Tabla detalle ASN (opcional según checkbox “Apply sidebar filters”).

```mermaid
flowchart TB
    subgraph load [Carga]
        PG[(mintsoft_asn_analytics)]
        API[ASN API]
        PG --> DF[DataFrame analytics]
        API --> TR[inbound_asn_pipeline]
        TR --> DF
    end
    subgraph kpi [KPIs]
        DF --> FIL[filters]
        FIL --> ASN_A[asn_analysis]
        ASN_A --> UI[Plotly + tablas]
    end
```

**Prerequisito PostgreSQL:** ejecutar `python -m services.etl.sync_mintsoft_asn` (pobla `mintsoft_asn_list` y refresca analytics).

**Servicios clave:** `services/columns.py`, `services/filters.py`, `services/asn_analysis.py`, `services/transform.py`.

---

### `pages/Outbound_Client_KPIs.py`

Misma estructura que Inbound, orientada a órdenes:

| Modo | Carga |
|------|-------|
| **PostgreSQL** (default) | `mintsoft_orders_analytics_transform.load_analytics_dataframe` |
| **API** | `get_orders_dataframes` → `extract_orders_dataframes` |

**Análisis:** `services/out_analysis.py` (on-time, cutoff Landers, VSM, gráficos Plotly).

**Prerequisito PostgreSQL:** `python -m services.etl.sync_mintsoft_orders`.

---

### `pages/Rates_EasyPost.py`

Flujos principales:

1. **Plantilla** — descarga Excel/CSV con columnas FROM/TO, dimensiones, peso.
2. **Actualizar base maestra** — carga archivo → `easypost_rates_service` → `DELETE` + insert en `easypost_rates`.
3. **Cotización inmediata** — filas → API EasyPost → `easypost_rate_quote_run` + `easypost_rate_quotes`.
4. **Cotización semanal** — job `sync_easypost_weekly_rates` (scheduler domingo 00:00 si está activo).

**Servicio central:** `services/easypost_rates_service.py`  
**Constantes:** `services/constants/easypost_constants.py`

---

### `pages/Inventory.py`

#### Modo de trabajo (inicio de página)

| Modo | Comportamiento |
|------|----------------|
| **Offline (archivo local)** | Inventario y capturas solo en `st.session_state` |
| **Online (PostgreSQL)** | Snapshot del archivo + validaciones en BD |

#### Flujo de pistoleo

```mermaid
stateDiagram-v2
    [*] --> Location: Cargar archivo
    Location --> SKU: Ubicación válida
    SKU --> Captura: SKU válido + match maestro
    Captura --> Location: Reiniciar o nueva captura
    SKU --> Location: Error validación
```

1. **Carga archivo** (CSV/Excel): columnas `LOCATION`, `SKU`, `CASES`, `UNITS`, `PALLET QTY`.
2. `load_inventory_file` → `prepare_inventory_dataframe` → `build_scan_catalog_from_inventory`.
3. **Online:** `inventory_db.save_inventory_snapshot` → `inventory_upload_run` + `inventory_upload_row`.
4. Usuario pistolea **Location** → `validate_scanned_location` → paso SKU.
5. Usuario pistolea **SKU** → `validate_scanned_sku` → `lookup_inventory_row_by_location_sku`.
6. Registro en `inventory_scanned_rows`; **Online:** `inventory_db.insert_scan_validation`.
7. Tabla **Capturas** con `st.data_editor` (Cases/Units/Pallet QTY editables).
8. Descarga CSV; auto-export a Documents al llegar a 20 filas.

**Servicios:** `services/inventory_lookup.py`, `services/inventory_db.py`.

**Si modo online sin archivo en sesión:** intenta `load_latest_inventory_snapshot()` desde el último run en BD.

---

## Patrón común páginas KPI (Inbound/Outbound)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant P as pages KPI
    participant L as load analytics o API
    participant C as columns filters
    participant A as asn/out_analysis
    U->>P: Filtros sidebar
    P->>L: DataFrame base
    L-->>P: df raw
    P->>C: transform + filter
    C-->>P: df filtered
    P->>A: resúmenes + series temporales
    A-->>P: dicts + DataFrames
    P->>U: Plotly st.dataframe download
```

---

## Caché Streamlit

Las páginas KPI usan `@st.cache_data` para:

- Carga PostgreSQL (`refresh_token` invalida tras ETL).
- Llamadas API (clave por token de refresh o `"api"`).
- Listas de clientes en analytics.

Botón **Refresh PostgreSQL data** limpia caché y hace `st.rerun()`.

---

## Riesgos al modificar páginas

| Riesgo | Mitigación |
|--------|------------|
| `services.config` / `database` fallan al importar | Modo API no requiere PG; Inventory online importa `inventory_db` solo al guardar |
| Imports pesados al inicio | Cold start lento; considerar lazy import |
| Cambios en `columns.py` | Probar Inbound y Outbound; reglas on-time compartidas |
| `analytics_row` desactualizado | Re-ejecutar ETL analytics tras cambios de transform |

---

## Relación con documentación

- Tablas: [03-base-de-datos.md](03-base-de-datos.md)
- Cadenas de llamadas: [11-relaciones-internas.md](11-relaciones-internas.md)
- Módulos Python: [07-referencia-modulos-python.md](07-referencia-modulos-python.md)
- APIs y env: [06-apis-externas-y-config.md](06-apis-externas-y-config.md)
