# Inbound

La interfaz está en `web/src/features/customer-kpi/`. Las rutas `web/src/components/` citadas abajo son el código anterior y ya no existen.

## Índice

1. [Introducción](#1-introducción)
2. [Glosario](#2-glosario)
3. [Arquitectura General](#3-arquitectura-general)
4. [Tecnologías utilizadas](#4-tecnologías-utilizadas)
5. [Estructura de carpetas](#5-estructura-de-carpetas)
6. [Documentación de cada archivo](#6-documentación-de-cada-archivo)
7. [Flujo completo del ETL](#7-flujo-completo-del-etl)
8. [Reglas de negocio](#8-reglas-de-negocio)
9. [Flujos del proceso](#9-flujos-del-proceso)
10. [Documentación de APIs](#10-documentación-de-apis)
11. [Componentes visuales](#11-componentes-visuales)
12. [Relaciones entre componentes](#12-relaciones-entre-componentes)
13. [Dependencias](#13-dependencias)
14. [Posibles puntos críticos](#14-posibles-puntos-críticos)
15. [Verificación ETL y herramientas de diagnóstico](#15-verificación-etl-y-herramientas-de-diagnóstico)
16. [Resumen ejecutivo](#16-resumen-ejecutivo)

---

# 1. Introducción

## ¿Qué es Inbound?

**Inbound** es el módulo de la plataforma Quick Control Tower (QCT) dedicado al seguimiento de **recepciones de mercancía** en el almacén. En Mintsoft, cada recepción se registra como un **ASN** (Advanced Shipping Notice). En términos operativos, Inbound responde a la pregunta: *¿estamos recibiendo la mercancía de nuestros proveedores a tiempo y en las cantidades esperadas?*

## ¿Qué problema resuelve?

Este módulo inbound está implementado en **Next.js** (`/platform/customer-kpi/inbound`). Permite a operadores, supervisores y clientes:

- Medir el **cumplimiento de recepciones a tiempo** (On Time / Late).
- Analizar **cantidades esperadas vs recibidas** y tendencias de volumen por mes.
- Distinguir entre recepciones **Normal** y **Return** (devoluciones).
- Consultar **tablas detalladas** de ASNs tardíos, productos más recibidos y el detalle completo de líneas ASN.

## ¿Qué información procesa?

| Categoría | Ejemplos |
|-----------|----------|
| Identificación ASN | ID de ASN, referencia PO, cliente, tipo (NORMAL/RETURN) |
| Fechas clave | Fecha estimada de entrega, estimada de muelle, fecha de booked-in |
| Estado | BOOKEDIN, BOOKEDIN-PARTIAL, PARTIALLYBOOKED |
| Cumplimiento | On Time / Late según días hábiles de proceso |
| Volumen | Cantidad esperada, cantidad recibida (booked), pendiente, líneas SKU |
| Tiempos de proceso | Días hábiles entre llegada estimada al muelle y booked-in |

**Fuente primaria:** API de Mintsoft (`GET /api/ASN/List`), sincronizada periódicamente hacia PostgreSQL.

## ¿Qué actores utilizan esta página?

| Actor | Uso típico |
|-------|------------|
| **Usuario cliente** | Ve únicamente los KPIs de su `clientShortname` asignado |
| **Usuario empresa (company)** | Puede filtrar por cualquier cliente o ver todos |
| **Operaciones / supervisión** | Monitorea cumplimiento on-time, volúmenes y ASNs tardíos |
| **Administración / ETL** | Ejecuta sincronización y mantiene tablas analíticas |

## Objetivo funcional dentro de la plataforma

Inbound forma parte del módulo **Customer KPI** (`/platform/customer-kpi/inbound`), junto con Outbound. Es la **página de entrada por defecto** para usuarios tipo cliente (login y home de plataforma redirigen aquí). Su objetivo es ofrecer un panel **progresivo, filtrable y exportable** con paridad funcional respecto a la UI anterior, con mejoras de rendimiento (SSE, caché, capas mensuales pre-agregadas).

**Ruta en la aplicación:** `/platform/customer-kpi/inbound`

---

# 2. Glosario

| Término | Definición |
|---------|------------|
| **Inbound** | Operaciones de entrada de mercancía al almacén desde proveedores |
| **ASN (Advanced Shipping Notice)** | Aviso de envío anticipado; unidad operativa de recepción en Mintsoft |
| **ASN ID (`ID`)** | Identificador único de cabecera ASN en Mintsoft; clave de conteo de órdenes en KPIs |
| **PO Reference (`POREFERENCE`)** | Referencia de orden de compra asociada al ASN |
| **Booked In** | Momento en que la mercancía queda registrada en almacén (`BOOKEDINDATE`) |
| **BOOKEDIN / BOOKEDIN-PARTIAL / PARTIALLYBOOKED** | Estados ASN elegibles para análisis KPI |
| **On Time / Late** | Indicador de cumplimiento según días hábiles entre muelle estimado y booked-in |
| **TYPE (NORMAL / RETURN)** | Clasificación del ASN según contenido del PO (recepción normal o devolución) |
| **NORMAL** | Recepción estándar; umbral on-time = **2 días hábiles** |
| **RETURN** | Devolución; umbral on-time = **7 días hábiles** |
| **Quantity Expected** | Unidades esperadas (`QUANTITYEXPECTED`) |
| **Quantity Received / Booked** | Unidades recibidas (`QUANTITYBOOKED`) |
| **Quantity Pending** | Unidades pendientes (`QUANTITYEXPECTEDLEFT`) |
| **Client Shortname** | Identificador corto del cliente (ej. LANDERS, BENECASA) |
| **KPI** | Indicador clave de rendimiento |
| **ETL** | Extract, Transform, Load — sincronización Mintsoft → PostgreSQL |
| **MV (Materialized View)** | Vista materializada legacy (`mv_inbound_monthly_kpi`, `mv_inbound_monthly_ontime`) |
| **Warm Table / Layer** | Tablas incrementales de agregados mensuales (`inbound_monthly_*_archive/recent`) |
| **Analytics Table** | `analytics.asn_line` (antes `public.mintsoft_asn_analytics`; vista de compatibilidad en `public`) |
| **Staging ASN** | `staging.mintsoft_asn_line` (antes `public.mintsoft_asn_list`) |
| **Raw ASN** | `raw.mintsoft_asn` — última versión del payload Mintsoft (JSONB) |
| **SSE (Server-Sent Events)** | Protocolo HTTP de streaming progresivo al frontend |
| **API / Endpoint** | Punto de acceso HTTP del backend FastAPI |
| **Pipeline** | Secuencia de transformaciones (`inbound_asn_pipeline.py`) |
| **Dashboard** | Panel visual con tarjetas, gráficos y tablas |
| **TanStack Query** | Librería de gestión de estado servidor en React |
| **Snapshot** | Respuesta JSON pre-construida en `dashboard_snapshot` para lectura rápida |
| **Mintsoft** | Sistema WMS fuente de ASNs |
| **Business Day** | Día hábil excluyendo fines de semana (sin feriados federales en inbound) |
| **Tab (Total / Normal / Return)** | Pestaña de filtro por tipo de ASN en la UI |
| **Download Validation** | ETL diagnóstico que guarda snapshot plano de la API sin transformaciones de negocio |
| **validation_run_id** | UUID que identifica una ejecución del ETL de validación ASN |

---

# 3. Arquitectura General

## Diagrama de flujo de datos

```mermaid
flowchart TB
    subgraph Origen["Origen externo"]
        MS["Mintsoft API<br/>GET /api/ASN/List"]
    end

    subgraph ETL["ETL (Python)"]
        SYNC["sync_mintsoft_asn.py"]
        TRANS["mintsoft_asn_analytics_transform.py"]
        PIPE["inbound_asn_pipeline.py"]
        LAYERS["inbound_monthly_kpi_layers.py"]
    end

    subgraph DB["PostgreSQL"]
        RAW["raw.mintsoft_asn"]
        LIST["staging.mintsoft_asn_line"]
        ANA["analytics.asn_line"]
        ARCH["inbound_monthly_*_archive"]
        REC["inbound_monthly_*_recent"]
        MV["mv_inbound_monthly_*"]
        SNAP["dashboard_snapshot"]
    end

    subgraph Backend["Backend FastAPI"]
        SVC["inbound_service.py"]
        CACHE["data_cache + response_cache"]
        ANAL["asn_analysis + kpi_chart_data"]
    end

    subgraph Frontend["Frontend Next.js"]
        HOOK["useKpiProgressiveDashboard"]
        DASH["InboundDashboard.tsx"]
        USER["Usuario"]
    end

    MS --> SYNC
    SYNC --> RAW
    SYNC --> LIST
    LIST --> TRANS
    TRANS --> PIPE
    PIPE --> ANA
    SYNC --> LAYERS
    ANA --> LAYERS
    LAYERS --> ARCH
    LAYERS --> REC
    LAYERS -.->|fallback| MV

    ANA --> SVC
    ARCH --> ANAL
    REC --> ANAL
    MV --> ANAL
    SVC --> CACHE
    SVC --> ANAL
    SNAP -.-> SVC

    SVC -->|REST + SSE| HOOK
    HOOK --> DASH
    DASH --> USER
```

## Explicación del flujo

1. **Extracción:** El ETL consulta la API de Mintsoft por cada cliente activo, guarda el payload en `raw.mintsoft_asn` (upsert por ASN) y persiste líneas en `staging.mintsoft_asn_line` (antes `mintsoft_asn_list`).
2. **Transformación:** Filas nuevas con estado elegible se transforman con reglas de negocio (TYPE, ON_TIME, días hábiles, porcentaje recibido) y se insertan en `analytics.asn_line` (antes `mintsoft_asn_analytics`; solo INSERT, sin UPDATE de negocio).
3. **Pre-agregación:** Tras cada ETL, las capas mensuales (`inbound_monthly_*`) congelan meses cerrados y refrescan meses recientes. Si no existen, se refrescan las Materialized Views legacy.
4. **Backend:** FastAPI carga el DataFrame analítico (caché en memoria), aplica filtros del usuario y calcula summary, charts y metadatos de tablas.
5. **Entrega progresiva:** El frontend recibe primero KPIs (SSE `summary`), luego gráficos por tab (`charts`) y metadatos de tablas (`tables_meta`). Las tablas completas se cargan bajo demanda con paginación.
6. **Visualización:** React renderiza tarjetas, gráficos ECharts y tablas lazy con exportación CSV.

---

# 4. Tecnologías utilizadas

| Tecnología | Uso dentro del proyecto | Motivo |
|------------|---------------------------|--------|
| **Next.js 15** | Framework frontend; ruta `/platform/customer-kpi/inbound` | App Router, estándar del proyecto |
| **React 19** | Componentes UI (`InboundDashboard.tsx`, shared `kpi/*`) | Biblioteca UI declarativa |
| **TypeScript** | Tipado estricto (`types/kpi.ts`, hooks, API client) | Seguridad de tipos |
| **TailwindCSS** | Estilos (glass-card, quick-yellow, responsive) | Design system unificado |
| **TanStack Query** | Caché cliente, SWR, keys por filtro + tab | Estado servidor con refetch inteligente |
| **ECharts** | Gráficos combo y barras (`LazyEChart`, `options.ts`) | Rendimiento con datasets medianos |
| **FastAPI** | Router `/api/kpi/inbound/*`, SSE streaming | API async Python, OpenAPI |
| **Python 3.11** | ETL, servicios analíticos, pipeline inbound | Stack backend |
| **Pandas** | Transformaciones, filtros, agregaciones | Análisis tabular eficiente |
| **SQLAlchemy** | Acceso PostgreSQL en ETL y servicios | ORM/query layer estándar |
| **PostgreSQL** | Tablas list, analytics, layers, MVs, snapshots | Base de datos operacional |
| **Redis** | Caché JSON de respuestas KPI (`response_cache.py`) | TTL 300s; fallback a memoria local. La clave y el snapshot llevan `KPI_PAYLOAD_VERSION` (`in-full-received-1`): un despliegue con estados de cumplimiento deja de leer el JSON anterior |
| **SSE** | `GET /api/kpi/inbound/stream` | Entrega progresiva sin bloquear UI |
| **Node.js** | Runtime build/dev Next.js | Toolchain frontend |
| **Mintsoft REST API** | Fuente de ASNs (`/api/ASN/List`) | Sistema WMS autoritativo |
| **NumPy** | Días hábiles (`np.busday_count`) en pipeline | Cálculo `DAYS_PROCESS` |
| **Lucide React** | Iconos en sidebar | Iconografía consistente |

---

# 5. Estructura de carpetas

```
Quick_Control_Tower/
├── web/src/
│   ├── app/platform/customer-kpi/inbound/
│   │   └── page.tsx                    # Ruta Next.js (shell delgado)
│   ├── components/kpi/
│   │   ├── InboundDashboard.tsx        # Dashboard principal Inbound
│   │   ├── KpiFiltersPanel.tsx         # Barra de filtros compartida
│   │   ├── KpiCard.tsx                 # Tarjetas KPI
│   │   ├── KpiSectionTitle.tsx         # Refresh por zona
│   │   ├── KpiRefreshIndicator.tsx     # Barra de progreso SSE
│   │   ├── LazyLateTable.tsx           # Tabla paginada (Late ASNs, Top Products)
│   │   ├── LazyDetailTable.tsx         # Tabla paginada detalle ASN
│   │   └── charts/
│   │       ├── options.ts              # Builders ECharts (inbound + outbound)
│   │       ├── ChartCard.tsx           # Contenedor + export PNG
│   │       └── LazyEChart.tsx          # Carga diferida ECharts
│   ├── hooks/
│   │   └── useKpiProgressiveDashboard.ts  # Hook SSE + TanStack Query
│   ├── lib/
│   │   ├── api.ts                      # Cliente REST inbound
│   │   ├── kpiStream.ts                # Parser SSE + URL builder
│   │   ├── fetchKpiStream.ts           # Orquestador stream progresivo
│   │   └── kpiQueryKeys.ts             # Cache keys TanStack
│   └── types/
│       └── kpi.ts                      # DTOs InboundDashboard, KpiSummary
│
├── api/app/
│   ├── routers/kpi.py                  # Endpoints /api/kpi/inbound/*
│   └── services/kpi/
│       ├── inbound_service.py          # Orquestación backend Inbound
│       ├── inbound_snapshot_service.py # Lectura snapshots PostgreSQL
│       ├── data_cache.py               # Caché DataFrame in-memory
│       ├── response_cache.py           # Caché JSON Redis/memoria
│       └── warm_cache.py               # Precalentamiento post-ETL
│
├── services/
│   ├── inbound_asn_pipeline.py         # Transformaciones de negocio ASN
│   ├── inbound_monthly_kpi_layers.py   # Capas mensuales archive/recent
│   ├── inbound_summary_deltas.py       # Deltas % periodo anterior
│   ├── asn_analysis.py                 # Summary, tablas late, charts fallback
│   ├── kpi_chart_data.py               # Series gráficos (prefiere layers/MV)
│   ├── kpi_mv.py                       # Refresh MV + query capas/MV inbound
│   ├── filters.py                      # Filtros year/month/period/client
│   ├── constants/asn_constants.py      # Estados ASN elegibles
│   ├── api/asn_list.py                 # Cliente API Mintsoft ASN
│   └── etl/
│       ├── sync_mintsoft_asn.py        # ETL principal
│       ├── sync_mintsoft_asn_download_validation.py  # Snapshot API plano
│       ├── mintsoft_asn_analytics_transform.py       # List → analytics
│       └── schema_bootstrap.py         # DDL bootstrap tablas
│
├── scripts/
│   ├── 012_mintsoft_asn_list.sql
│   ├── 015_mintsoft_asn_analytics.sql
│   ├── 045_kpi_analytics_perf.sql      # MVs legacy inbound
│   ├── 052_mintsoft_asn_download_validation.sql
│   └── 053_inbound_monthly_kpi_layers.sql  # Warm tables
│
├── tests/
│   ├── test_inbound_asn_analysis.py
│   ├── test_inbound_summary_deltas.py
│   ├── test_inbound_monthly_kpi_layers.py
│   └── test_mintsoft_asn_download_validation.py
```

## Propósito de cada carpeta

| Carpeta | Propósito |
|---------|-----------|
| `web/src/app/.../inbound/` | Punto de entrada de la ruta; delega al componente dashboard |
| `web/src/components/kpi/` | UI reutilizable KPI; Inbound usa la mayoría de componentes compartidos |
| `web/src/hooks/` | Lógica de carga progresiva compartida inbound/outbound |
| `web/src/lib/` | Cliente API, streaming SSE, utilidades de formato |
| `api/app/routers/` | Definición HTTP de endpoints |
| `api/app/services/kpi/` | Capa de servicio FastAPI |
| `services/` | Lógica analítica reutilizada por API y ETL |
| `services/etl/` | Sincronización Mintsoft → PostgreSQL |
| `scripts/` | Migraciones SQL de esquema e índices |

---

# 6. Documentación de cada archivo

## web/src/app/platform/customer-kpi/inbound/page.tsx

### Propósito
Punto de entrada de la ruta Next.js. Renderiza `InboundDashboardView` como página cliente.

### Responsabilidad
Separar routing de lógica de negocio; mantener el shell mínimo.

### Dependencias
- Importa: `InboundDashboardView` desde `@/components/kpi/InboundDashboard`
- Dependen de él: layout de plataforma (`AppShell`), sidebar navigation

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `InboundKpiPage` (default) | — | JSX | Renderiza `<InboundDashboardView />` |

### Flujo y conexiones
- **Quién llama:** Next.js App Router al navegar a `/platform/customer-kpi/inbound`
- **A quién llama:** `InboundDashboard.tsx`
- **Cuándo:** Cada visita a la ruta
- **Recibe:** Sin parámetros de ruta adicionales
- **Entrega:** Árbol React del dashboard

---

## web/src/components/kpi/InboundDashboard.tsx

### Propósito
Componente principal del dashboard Inbound. Orquesta filtros, pestañas Total/Normal/Return, KPI cards, gráficos tabulados y tablas lazy.

### Responsabilidad
Presentar toda la UI Inbound y conectar datos del hook progresivo con visualizaciones.

### Dependencias
- Importa: `useKpiProgressiveDashboard`, componentes `kpi/*`, `api.ts`, `options.ts`, `useAuth`
- Dependen de él: `page.tsx`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `summaryDelta` | `deltas`, `key` | `SummaryDelta \| undefined` | Extrae delta de una métrica |
| `mergeInboundPayload` | `acc`, `event`, `payload` | `Partial<InboundDashboard>` | Fusiona eventos SSE en estado acumulado |
| `InboundDashboardView` | — | JSX | Componente principal exportado |
| `InboundTabContent` | props tab + charts | JSX | KPI cards y gráficos por pestaña |

### Flujo y conexiones
- **Quién llama:** `page.tsx`
- **A quién llama:** `useKpiProgressiveDashboard`, `apiGetInboundDetail`, `apiGetInboundTable`, builders ECharts
- **Cuándo:** Montaje inicial; re-ejecuta al cambiar filtros (debounce 450ms) o pestaña activa
- **Recibe:** Token auth, filtros, payloads SSE/REST
- **Entrega:** UI completa con KPIs, charts, tablas

---

## api/app/services/kpi/inbound_service.py

### Propósito
Capa de servicio FastAPI que envuelve la lógica analítica en `services/`.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `_load_raw_df` | — | `DataFrame` | Carga analytics con caché in-memory |
| `_apply_filters` | `df`, `params`, `for_historical` | `DataFrame` | Filtros; histórico fuerza month/period = All |
| `_resolve_tab` | `tab` | `(tab_key, type_filter)` | Mapea total/normal/return |
| `_load_frames` | `user`, `params` | frames \| error | Carga + filtra; enforce client auth |
| `build_inbound_summary` | `user`, `params` | `dict` | KPIs, summaryByType, help, detail meta |
| `build_inbound_charts` | `user`, `params`, `tab` | `dict` | Summary/deltas/charts por tab |
| `build_inbound_table` | `user`, `params`, `tab`, `table`, `page` | `dict` | Tabla late_asns o top_products |
| `build_inbound_detail_table` | `user`, `params`, `page` | `dict` | Detalle paginado (sin caché) |

---

## services/inbound_asn_pipeline.py

### Propósito
Pipeline de transformación ASN raw → dataset analítico. Réplica la rama API del dashboard Inbound legacy.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `transform_asn_detail_for_analytics` | `df_asn_detail` | `DataFrame` | Pipeline completo: delete, rename, fechas, TYPE, ON_TIME, RECEIVED_PCT |
| `align_inbound_asn_column_order` | `df`, `column_order` | `DataFrame` | Orden consistente de columnas |
| `parse_inbound_datetime_columns` | `df` | `DataFrame` | Parse sin shift UTC |
| `prepare_analytics_dataframe_for_inbound` | `df`, opciones | `DataFrame` | Normalización al leer desde PostgreSQL |
| `load_asn_detail_from_mintsoft_list` | `eng?` | `DataFrame` | Carga payloads JSONB desde list |

### Constantes
- `HISTORICAL_DATE_COLUMN = "BOOKEDINDATE"`
- `ON_TIME_THRESHOLDS_BY_TYPE = { NORMAL: 2, RETURN: 7 }`

---

## services/asn_analysis.py

### Propósito
Cálculos analíticos de summary, gráficos fallback y tablas operativas.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `calculate_poreference_on_time_summary` | `df`, columnas | `dict` | KPI cards órdenes + cantidades |
| `calculate_poreference_on_time_summary_by_type` | `df` | `dict` | Desglose NORMAL / RETURN |
| `calculate_expected_vs_received_by_period` | `df`, `date_column`, `period` | `DataFrame` | Serie mensual cantidades |
| `calculate_orders_on_time_by_period` | `df`, `date_column`, `period` | `DataFrame` | Serie mensual on-time % |
| `build_late_asn_table` | `df`, `type_filter?` | `DataFrame` | ASNs LATE a nivel cabecera |
| `build_top_received_products_table` | `df`, `top_n=3` | `DataFrame` | Top productos con imagen |
| `add_inbound_asn_key_column` | `df` | `DataFrame` | Clave conteo por `ID` |

### Flujo y conexiones
- **Quién llama:** `inbound_service.py`, `kpi_chart_data.inbound_historical_chart_data`
- **Clave de negocio:** conteo por `ID` (ASN), no `POREFERENCE`

---

## services/etl/sync_mintsoft_asn.py

### Propósito
ETL principal ASN: API → list → analytics → container → layers → warm cache.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `run_sync` | `triggered_by?` | `int` | Orquestador ETL completo |
| `upsert_asn_detail_rows` | `df_detail` | `int` | Upsert chunked a list |

### Fases timing
schema → api → transform → list_upsert → analytics → container → materialized_views → warm_cache

---

## services/etl/mintsoft_asn_analytics_transform.py

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `refresh_mintsoft_asn_analytics` | `eng?` | `dict` | INSERT nuevas + DELETE orphans |
| `load_analytics_dataframe` | `eng?` | `DataFrame` | SELECT completo para API |
| `get_analytics_refresh_token` | `eng?` | `str` | Token invalidación caché |
| `get_analytics_client_options` | `eng?` | `list[str]` | Clientes distintos |

---

## services/inbound_monthly_kpi_layers.py

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `inbound_monthly_layers_exist` | `eng?` | `bool` | Verifica 4 tablas layer |
| `months_to_refresh_recent` | `run_at?` | `list[date]` | Meses en tabla recent |
| `months_to_freeze` | `run_at?` | `list[date]` | Meses a archivar |
| `refresh_inbound_monthly_layers` | `eng?`, `verbose?` | `dict` | Orquestador post-ETL |

---

## services/kpi_mv.py (rama inbound)

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `refresh_kpi_materialized_views` | `inbound_verbose?` | `None` | Layers primero; MV fallback |
| `fetch_inbound_expected_received_mv` | `client`, `year`, `type_filter` | `list[dict] \| None` | Serie Expected vs Received |
| `fetch_inbound_orders_ontime_mv` | `client`, `year`, `type_filter` | `list[dict] \| None` | Serie Orders On Time |

MVs legacy: `mv_inbound_monthly_kpi`, `mv_inbound_monthly_ontime`

---

## services/constants/asn_constants.py

| Función / Constante | Descripción |
|---------------------|-------------|
| `ANALYTICS_ALLOWED_ASN_STATUS_KEYS` | BOOKEDIN, BOOKEDINPARTIAL, PARTIALLYBOOKED |
| `normalize_asn_status_key` | Normaliza estado a clave compacta |
| `is_allowed_inbound_analytics_status` | Valida elegibilidad analytics |

---

## services/api/asn_list.py

| Función | Descripción |
|---------|-------------|
| `fetch_asn_list_for_client` | Una llamada API por cliente |
| `build_asn_dataframes_from_asn_list` | Expande header + líneas ITEM_* |
| `resolve_etl_asn_api_params` | Resuelve ventana BookedIn |
| `get_etl_asn_client_ids` | Clientes activos o override env |

---

## api/app/routers/kpi.py (endpoints inbound)

| Función router | Ruta | Descripción |
|----------------|------|-------------|
| `inbound_meta` | GET `/inbound/meta` | Metadatos |
| `inbound_summary` | GET `/inbound/summary` | KPI cards |
| `inbound_charts` | GET `/inbound/charts` | Charts + deltas por tab |
| `inbound_tables` | GET `/inbound/tables` | Tabla paginada |
| `inbound_tables_meta` | GET `/inbound/tables/meta` | Conteos tablas |
| `inbound_detail` | GET `/inbound/detail` | Detalle paginado |
| `inbound_stream` | GET `/inbound/stream` | SSE progresivo |
| `inbound_snapshot_stream` | GET `/inbound/snapshot/stream` | SSE desde snapshots |

---

## web/src/lib/api.ts (funciones inbound)

| Función | Endpoint |
|---------|----------|
| `apiInvalidateKpiCache(token, "inbound")` | POST `/cache/invalidate?dataset=inbound` |
| `apiGetInboundSummary` | GET `/inbound/summary` |
| `apiGetInboundCharts` | GET `/inbound/charts` (+ tab) |
| `apiGetInboundTablesMeta` | GET `/inbound/tables/meta` |
| `apiGetInboundTable` | GET `/inbound/tables` (+ tab, table, page) |
| `apiGetInboundDetail` | GET `/inbound/detail` |

---

## web/src/lib/kpiStream.ts

| Función | Descripción |
|---------|-------------|
| `kpiStreamUrl("inbound", filters, { tab })` | URL SSE live o snapshot |
| `consumeKpiStream` | Parser eventos SSE |
| `kpiApiMode` | Lee `NEXT_PUBLIC_KPI_API_MODE` |

---

## web/src/types/kpi.ts (tipos inbound)

| Tipo | Campos principales |
|------|-------------------|
| `InboundTabData` | `summary`, `summaryDeltas`, `charts`, tablas opcionales |
| `InboundDashboard` | `meta`, `summaryByType`, `tab`, metadatos tablas, `measurementHelp` |
| `KpiSummary` | Métricas compartidas inbound/outbound |

---

# 7. Flujo completo del ETL

## Extracción

### Origen de datos
- **API:** Mintsoft `GET /api/ASN/List`
- **Cliente HTTP:** `services/api/asn_list.py` → `fetch_asn_list_for_client()`
- **Parámetros API por defecto:** `BookedInStartInterval` / `BookedInEndInterval` — últimos **5 días**, inicio a 00:00 UTC
- **IncludeASNItems:** `True` (requerido para líneas de detalle)

### Clientes sincronizados
- Catálogo `mintsoft_client` con `active = 'Y'`
- Override opcional: variable `ETL_ASN_CLIENT_IDS`

### Consultas y tablas de staging
| Elemento | Descripción |
|----------|-------------|
| `mintsoft_asn_list` | Tabla staging con payload JSONB denormalizado |
| PK | `(client_id, asn_id, asn_item_id)` — `asn_item_id=0` si sin línea |
| Upsert | Solo filas **nuevas** o con cambio de `asn_status_name` |
| Chunk | 250 filas (`ETL_ASN_UPSERT_CHUNK`) |

### Variables de entorno ETL

| Variable | Default | Efecto |
|----------|---------|--------|
| `ETL_ASN_DATE_RANGE` | `booked_in_interval` | Ventana BookedIn; `none` = sin filtro |
| `ETL_ASN_BOOKED_IN_DAYS` | `5` | Días hacia atrás en ventana |
| `ETL_ASN_CLIENT_IDS` | — | Override lista clientes |
| `ETL_ASN_UPSERT_CHUNK` | `250` | Tamaño chunk upsert |
| `ETL_ASN_UPSERT_RETRIES` | `3` | Reintentos por chunk |

---

## Transformación

### Pipeline (`inbound_asn_pipeline.transform_asn_detail_for_analytics`)

| Paso | Acción | Motivo de negocio |
|------|--------|-------------------|
| 1 | Eliminar columnas internas Mintsoft | Limpiar ruido de API |
| 2 | Renombrar `ITEM_*` → columnas de cabecera | Unificar líneas con cabecera ASN |
| 3 | Parse datetimes con **−6h** si hora ≠ medianoche | Alineación zona horaria operativa |
| 4 | Calcular `DAYS_PROCESS` | Días hábiles entre muelle estimado y booked-in |
| 5 | Calcular `TYPE` desde PO | Separar recepciones normales de devoluciones |
| 6 | Calcular `ON_TIME` | Cumplimiento según umbral por TYPE |
| 7 | Calcular `RECEIVED_PCT` | % unidades recibidas vs esperadas |

### Filtro de elegibilidad analytics
Solo estados normalizados:
- `BOOKEDIN`
- `BOOKEDIN-PARTIAL` → `BOOKEDINPARTIAL`
- `PARTIALLYBOOKED`

Implementado en `services/constants/asn_constants.py` y replicado en SQL del transform.

### Política INSERT-only
- Filas existentes en `mintsoft_asn_analytics` **no se actualizan**
- Correcciones históricas requieren intervención manual
- Se eliminan **huérfanos** (analytics sin fila en list)

### Materialized Views y Warm Tables (cambio reciente)

**Antes:** `REFRESH MATERIALIZED VIEW` completo de `mv_inbound_monthly_kpi` y `mv_inbound_monthly_ontime` tras cada ETL.

**Ahora:** Tablas incrementales (`scripts/053_inbound_monthly_kpi_layers.sql`):

| Tabla | Rol |
|-------|-----|
| `inbound_monthly_kpi_archive` | Meses cerrados congelados (cantidades) |
| `inbound_monthly_kpi_recent` | Meses vivos recalculados |
| `inbound_monthly_ontime_archive` | Meses cerrados (on-time) |
| `inbound_monthly_ontime_recent` | Meses vivos (on-time) |

**Calendario** (`kpi_monthly_calendar.py`, día límite default **5**):
- Días 1–5 del mes: refresca mes **anterior + actual** en `recent`
- Día 6+: refresca solo mes **actual**; congela mes anterior en `archive`

**Mejora semántica vs MV legacy:**

| Métrica | MV legacy (045) | Capas nuevas (053) |
|---------|-----------------|---------------------|
| Conteo órdenes | `count(DISTINCT po_reference)` | `count(DISTINCT asn_id)` |
| Cantidad recibida | `sum(quantity_received)` | `sum(quantity_booked)` |

Las capas alinean con la UI, que cuenta por `ID` (ASN) e incluye ASNs sin PO.

---

## Carga

### Tablas actualizadas por ETL

| Tabla | Operación | Consumidor posterior |
|-------|-----------|----------------------|
| `mintsoft_asn_list` | UPSERT incremental | `mintsoft_asn_analytics_transform` |
| `mintsoft_asn_analytics` | INSERT nuevas + DELETE orphans | API inbound, layers, snapshots |
| `inbound_monthly_*` | INSERT archive / DELETE+INSERT recent | `kpi_mv.fetch_inbound_*` |
| `mv_inbound_monthly_*` | REFRESH solo si layers ausentes | Fallback charts |
| `dashboard_snapshot` | Refresh vía `snapshot/builder.py` | `/inbound/snapshot/stream` |
| `data_cache` (memoria) | Warm post-ETL | Primera request API rápida |

### Comando de ejecución

```powershell
python -m services.etl.sync_mintsoft_asn
```

---

# 8. Reglas de negocio

## Clasificación TYPE (NORMAL / RETURN)

| Condición | TYPE resultante | Motivo |
|-----------|-----------------|--------|
| PO contiene RETURN, RETURNS o RETORNOS | RETURN | Devolución explícita en referencia |
| Cliente = LANDERS y PO **no** empieza con dígito | RETURN | Regla comercial LANDERS |
| Cualquier otro caso | NORMAL | Recepción estándar |

Implementación: `services/columns.py` → `add_type_from_poreference_column`.

## Cumplimiento ON_TIME

| TYPE | Umbral días hábiles | Regla |
|------|---------------------|-------|
| NORMAL | 2 | Si `DAYS_PROCESS ≤ 2` → On Time; si no → Late |
| RETURN | 7 | Si `DAYS_PROCESS ≤ 7` → On Time; si no → Late |

`DAYS_PROCESS` = días hábiles entre `ESTIMATEDTIMETODOCK` (o `ESTIMATEDDELIVERY` como fallback) y `BOOKEDINDATE`.

## Resolución de estado a nivel ASN (multi-línea)

| Condición en líneas del mismo ASN | Estado ASN |
|-----------------------------------|------------|
| Al menos una línea LATE | Late |
| Ninguna LATE y al menos una ON TIME | On Time |
| Sin estados válidos | Excluido del conteo |

## Conteo de órdenes

- Clave: **`ID`** (ASN header), **no** `POREFERENCE`
- Motivo: incluir ASNs sin referencia PO en KPIs
- Un ASN multi-línea cuenta como **1 orden**

## Cantidades

| Métrica | Columna fuente | Cálculo |
|---------|----------------|---------|
| Quantity Expected | `QUANTITYEXPECTED` | Suma de todas las líneas filtradas |
| Quantity Received | `QUANTITYBOOKED` | Suma de todas las líneas |
| Quantity Pending | `QUANTITYEXPECTEDLEFT` | Suma pendiente |
| % Quantity Received | derivado | `(received / expected) × 100`, 0 si expected ≤ 0 |
| Total Lines | `SKU` | Conteo de SKU no nulos |

## Estados ASN en analytics

Solo entran ASNs con estado Booked In (total, parcial o parcialmente booked). ASNs en estado NEW, CANCELLED, etc. permanecen en `mintsoft_asn_list` pero **no** alimentan KPIs.

## Tabla Late ASNs

Incluye ASNs donde el estado resuelto a nivel cabecera es **LATE**, con columnas: ID, POREFERENCE, TYPE, BOOKEDINDATE, QUANTITYEXPECTED, QUANTITYBOOKED, ASNSTATUS.

## Tabla Top Products

- Solo visible si el cliente tiene al menos una URL de imagen de producto (`ITEM_PRODUCTIMAGEURL`)
- Top **3** productos por unidades recibidas (parámetro `top_n=3` en backend; API devuelve hasta 20 filas en endpoint tables)
- Orden: `UNITS_RECEIVED` desc, luego `ASN_COUNT` desc

## Filtros de usuario

| Regla | Comportamiento |
|-------|----------------|
| Usuario tipo `client` | Forzado a su `clientShortname`; no puede ver otros clientes |
| Usuario tipo `company` | Puede seleccionar cualquier cliente o All |
| Filtro year/month/period | Aplica sobre `BOOKEDINDATE` |
| Gráficos históricos | month y period forzados a All (serie completa dentro del year) |

## Deltas periodo anterior

| Filtros activos | Comparación |
|-----------------|-------------|
| month ≠ All | vs. mes calendario anterior |
| period ≠ All, month = All | vs. trimestre anterior |
| year ≠ All, resto All | vs. año anterior |
| Todo All | último mes con datos vs mes anterior |

Métricas invertidas: `late_pct`, `quantity_pending` (menor es mejor).

---

# 9. Flujos del proceso

## Flujo general

El usuario abre Inbound, el sistema carga progresivamente KPIs y gráficos desde datos ya sincronizados de Mintsoft, y las tablas detalladas se piden solo al expandirlas.

```mermaid
flowchart LR
    A[Usuario abre Inbound] --> B[Filtros + SSE stream]
    B --> C[KPI cards visibles]
    C --> D[Gráficos por tab]
    D --> E[Metadatos tablas]
    E --> F[Tablas lazy bajo demanda]
```

1. Usuario navega a `/platform/customer-kpi/inbound`
2. Frontend abre stream SSE con filtros y tab activo
3. Backend responde summary → charts → tables_meta
4. UI renderiza tarjetas y gráficos; tablas se cargan al expandir

---

## Flujo del ETL

```mermaid
sequenceDiagram
    participant MS as Mintsoft API
    participant ETL as sync_mintsoft_asn
    participant LIST as mintsoft_asn_list
    participant ANA as mintsoft_asn_analytics
    participant LAY as inbound_monthly_*
    participant CACHE as warm_cache

    ETL->>MS: GET /api/ASN/List (por cliente)
    MS-->>ETL: ASNs + items
    ETL->>LIST: UPSERT incremental
    ETL->>ANA: INSERT nuevas filas elegibles
    ETL->>LAY: Refresh archive/recent
    ETL->>CACHE: warm_kpi_caches inbound
```

| Paso | Acción |
|------|--------|
| 1 | Bootstrap DDL (012–015, 053) |
| 2 | Fetch API por cliente activo |
| 3 | Build DataFrames header + líneas |
| 4 | Upsert `mintsoft_asn_list` |
| 5 | Transform + INSERT `mintsoft_asn_analytics` |
| 6 | Refresh container analytics |
| 7 | Refresh capas mensuales (o MV fallback) |
| 8 | Warm cache DataFrame en memoria |

---

## Flujo Backend

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant RT as kpi.py router
    participant SVC as inbound_service
    participant CACHE as data/response cache
    participant DB as PostgreSQL

    FE->>RT: GET /inbound/stream?filters&tab
    RT->>SVC: build_inbound_summary
    SVC->>CACHE: get_cached_analytics
    CACHE->>DB: load_analytics_dataframe (si miss)
    SVC-->>FE: SSE event summary
    RT->>SVC: build_inbound_charts(tab)
    SVC-->>FE: SSE event charts
    RT->>SVC: build_inbound_tables_meta(tab)
    SVC-->>FE: SSE event tables_meta
    RT-->>FE: SSE event done
```

| Paso | Acción |
|------|--------|
| 1 | Autenticación JWT (`require_auth_context`) |
| 2 | Enforce client para usuarios tipo client |
| 3 | Cargar DataFrame desde caché o PostgreSQL |
| 4 | Aplicar filtros year/month/period/client |
| 5 | Calcular summary / charts / tables_meta |
| 6 | Serializar JSON; cachear respuesta 300s |

---

## Flujo Frontend

| Paso | Acción |
|------|--------|
| 1 | `useAuth` provee token y clientShortname |
| 2 | `defaultKpiFilters` inicializa filtros |
| 3 | Debounce 450ms → `appliedFilters` |
| 4 | TanStack Query ejecuta `fetchKpiStream` |
| 5 | `mergeInboundPayload` acumula fases SSE |
| 6 | `InboundTabContent` renderiza cards + charts |
| 7 | Cambio de tab → nueva query key → nuevo stream |
| 8 | Expandir tabla → `apiGetInboundTable` / `apiGetInboundDetail` |

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: auth ready + filters
    loading --> summary: event summary
    summary --> charts: event charts
    charts --> tables_meta: event tables_meta
    tables_meta --> done: event done
    done --> idle: filter/tab change
```

---

## Flujo Base de Datos

| Paso | Tabla / objeto | Operación lectura/escritura |
|------|----------------|----------------------------|
| 1 | `mintsoft_asn_list` | ETL escribe; transform lee |
| 2 | `mintsoft_asn_analytics` | ETL escribe; API lee completo |
| 3 | `inbound_monthly_kpi_*` | ETL escribe; charts leen UNION archive+recent |
| 4 | `inbound_monthly_ontime_*` | ETL escribe; charts on-time leen |
| 5 | `dashboard_snapshot` | Builder escribe; snapshot stream lee |
| 6 | Índices compuestos (045) | Aceleran filtros por cliente/fecha |

---

## Flujo completo de extremo a extremo

```mermaid
flowchart TB
    subgraph T0["T0: Origen"]
        WMS[Operador registra ASN en Mintsoft]
    end

    subgraph T1["T1: ETL programado"]
        API[GET /api/ASN/List]
        STG[mintsoft_asn_list]
        TR[inbound_asn_pipeline]
        ANA[mintsoft_asn_analytics]
        LAY[inbound_monthly_*]
    end

    subgraph T2["T2: API"]
        DF[DataFrame en caché]
        FIL[filters.apply_analysis_filters]
        CALC[asn_analysis + kpi_chart_data]
    end

    subgraph T3["T3: UI"]
        SSE[SSE stream]
        UI[InboundDashboard]
        USER[Usuario ve KPI]
    end

    WMS --> API
    API --> STG --> TR --> ANA --> LAY
    ANA --> DF --> FIL --> CALC
    LAY -.-> CALC
    CALC --> SSE --> UI --> USER
```

1. **Nace el dato:** ASN booked-in en Mintsoft
2. **ETL:** API extrae ventana reciente; histórico acumula en list
3. **Transform:** Reglas TYPE/ON_TIME; INSERT analytics
4. **Pre-agrega:** Capas mensuales para charts rápidos
5. **API:** Caché + filtros + agregaciones
6. **SSE:** Entrega progresiva al navegador
7. **UI:** Tarjetas, gráficos ECharts, tablas lazy

---

# 10. Documentación de APIs

Base URL: `{NEXT_PUBLIC_API_URL}/api/kpi` (default `http://localhost:8000/api/kpi`)

Autenticación: `Authorization: Bearer {token}` en todos los endpoints.

## GET /inbound/meta

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/meta` |
| Descripción | Metadatos: clientes, refresh token |
| Parámetros | Ninguno |
| Respuesta | `{ refreshToken, clients[], canSelectDataSource: false, defaultDataSource: "postgresql" }` |

---

## GET /inbound/summary

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/summary` |
| Descripción | KPI cards globales + desglose por TYPE + meta detalle |
| Parámetros | `year`, `month`, `period`, `client` (default `"All"`) |
| Respuesta éxito | `{ empty: false, meta, filters, summary, summaryByType: { NORMAL, RETURN }, detailTableMeta, measurementHelp?, cached? }` |
| Respuesta vacía | `{ empty: true, message, meta }` |

**Ejemplo request:**
```
GET /api/kpi/inbound/summary?year=2026&month=January&period=All&client=LANDERS
```

**Ejemplo response (summary):**
```json
{
  "total_orders": 142,
  "on_time_orders": 118,
  "late_orders": 24,
  "on_time_pct": 83.1,
  "late_pct": 16.9,
  "quantity_expected": 45200,
  "quantity_received": 43100,
  "quantity_received_pct": 95.4,
  "quantity_pending": 2100,
  "total_lines": 890
}
```

---

## GET /inbound/charts

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/charts` |
| Descripción | Summary, deltas y series gráficas por tab |
| Parámetros | Filtros + `tab`: `total` \| `normal` \| `return` |
| Respuesta | `{ empty: false, tabKey, tab: { summary, summaryDeltas, charts: { expectedReceived[], ordersOnTime[] } } }` |

---

## GET /inbound/tables

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/tables` |
| Descripción | Tabla paginada late_asns o top_products |
| Parámetros | Filtros + `tab` + `table` (`late_asns` \| `top_products`) + `page` + `pageSize` |
| Respuesta | `{ table, tabKey, rows[], totalRows, page, pageSize, totalPages, cached? }` |
| Errores | `{ error: "Unknown table: ..." }` si table inválido |

---

## GET /inbound/tables/meta

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/tables/meta` |
| Descripción | Conteos de filas para tablas lazy |
| Parámetros | Filtros + `tab` |
| Respuesta | `{ tabKey, lateAsnsMeta: { totalRows }, topProductsMeta: { totalRows } }` |

---

## GET /inbound/detail

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/detail` |
| Descripción | Detalle ASN paginado (todas las columnas filtradas) |
| Parámetros | Filtros + `page` + `pageSize` |
| Caché | **No** usa response cache |
| Respuesta | `{ rows[], totalRows, page, pageSize, totalPages }` |

---

## GET /inbound/stream

| Campo | Valor |
|-------|-------|
| Método | GET |
| Ruta | `/api/kpi/inbound/stream` |
| Content-Type | `text/event-stream` |
| Parámetros | Filtros + `tab` |
| Eventos | `summary` → `charts` → `tables_meta` → `done` |
| Headers | `Cache-Control: no-cache`, `X-Accel-Buffering: no` |

---

## GET /inbound/snapshot/stream

Igual que `/inbound/stream` pero lee secciones de `dashboard_snapshot` primero. Añade `"snapshot": true` cuando sirve desde BD.

---

## POST /cache/invalidate

| Campo | Valor |
|-------|-------|
| Método | POST |
| Ruta | `/api/kpi/cache/invalidate?dataset=inbound` |
| Descripción | Invalida caché DataFrame y JSON inbound |
| Respuesta | `{ ok: true }` |

---

## GET /inbound/dashboard (legacy)

Agregador monolítico summary + charts. **No usado** por el frontend Next.js actual.

---

# 11. Componentes visuales

El chrome vigente es Ledger ([page-ui.md](../platform/page-ui.md), [graphs-ui.md](../platform/graphs-ui.md), [tables-ui.md](../platform/tables-ui.md)). Títulos de sección: `KpiSectionTitle` (serif 20 px, regla superior tinta). Gráficas: tema `qct-ledger`. Los hex amarillos de este capítulo describen el tema anterior.

## KpiSectionTitle y SectionTitle (estándar de títulos de sección)

Patrón reutilizable en **Inbound**, **Outbound**, **Finances** y futuros módulos KPI.

### Cuándo usar cada componente

| Componente | Uso | Refresh por zona |
|------------|-----|------------------|
| `KpiSectionTitle` | Secciones principales del dashboard (Budget Compliance, Monthly Accumulated YTD, Orders Compliance, Analytics Charts) | Sí — `updatedAt`, `onRefresh`, `refreshing` |
| `SectionTitle` | Subsecciones sin refresh propio (ASN Detail, Orders Lines & Quantity, tablas auxiliares) | No |

### Estilo visual (`KpiSectionTitle`)

- Texto: `text-quick-yellow` (`#FDD402`), uppercase, `font-display`, `font-bold`
- Tamaño: `text-base sm:text-lg` (equivalente legacy `qct-section-title` 1.25rem)
- Separador inferior: `border-b border-quick-yellow/20 pb-2`
- Márgenes: `mt-6 mb-4`
- Acciones derecha: "Updated X ago" + botón Refresh (10px, borde sutil)

### Estilo visual (`SectionTitle`)

- Mismo color y tipografía que `KpiSectionTitle`
- Sin fila de refresh; solo `h2` con borde inferior amarillo tenue

### Anti-patrón

- No usar `KpiSectionHeader` (texto blanco `h3`) para títulos de zona principales — queda fuera de paridad con Inbound/Outbound.
- No mezclar títulos blancos (`glass-card h3`) para secciones de primer nivel.

### Referencia de implementación

```
web/src/components/kpi/KpiSectionTitle.tsx
web/src/components/kpi/KpiCard.tsx          → SectionTitle
web/src/components/finance/FinancesDashboard.tsx
```

Estándar visual de tarjetas KPI: [cards-ui.md](../platform/cards-ui.md).  
Estándar visual de gráficos: [graphs-ui.md](../platform/graphs-ui.md).

## KpiModuleFrame

### Descripción visual
Marco de página con título y subtítulo del módulo.

### Objetivo
Identificar el módulo Inbound y mostrar badge de alcance para usuarios cliente.

### Endpoint Backend
Ninguno directo. Usa i18n: `kpi.inbound.title`, `kpi.inbound.subtitle`.

---

## KpiFiltersBar

### Descripción visual
Barra con selectores Year, Month, Period, Client, botón Refresh y texto "Updated X ago".

### Objetivo
Permitir filtrar todos los KPIs y gráficos por periodo y cliente.

### Endpoint Backend
`meta.clients` proviene de `GET /inbound/meta` (incluido en payload summary).

### Origen del dato
`mintsoft_asn_analytics` → `get_analytics_client_options()`

---

## Pestañas Total / Normal / Return

### Descripción visual
Tres botones toggle que cambian el contexto de charts y tablas.

### Objetivo
Separar KPIs de recepciones normales vs devoluciones.

### Endpoint Backend
`GET /inbound/stream?tab=total|normal|return`

### Transformaciones
Backend filtra `TYPE` = NORMAL o RETURN según tab.

---

## Tarjeta Total Orders

### Descripción visual
Tarjeta amarilla con número entero y delta % opcional.

### Objetivo
Mostrar cantidad de ASNs únicos en el periodo filtrado.

### Endpoint Backend
`GET /inbound/charts` → `tab.summary.total_orders` (también en summary global)

### Origen del dato
`mintsoft_asn_analytics` → `asn_analysis.calculate_poreference_on_time_summary` (clave `ID`)

### JSON recibido
```json
{ "total_orders": 142 }
```

### Mapeo Frontend
`formatNumber(s.total_orders)` → valor principal; `summaryDelta(deltas, "total_orders")` → flecha delta.

---

## Tarjeta On Time

### Descripción visual
Tarjeta verde con porcentaje y sublabel "X / Y".

### Objetivo
% de ASNs recibidos dentro del umbral de días hábiles.

### Endpoint Backend
`tab.summary.on_time_pct`, `on_time_orders`, `total_orders`

### Origen del dato
Columna `ON_TIME` calculada en pipeline; agregación en `asn_analysis`

### Mapeo Frontend
- Valor: `formatPct(s.on_time_pct)`
- Sublabel: `{on_time_orders} / {total_orders}`
- Delta: `on_time_pct`

---

## Tarjeta Late

### Descripción visual
Tarjeta roja con porcentaje y sublabel.

### Objetivo
% de ASNs fuera de umbral (delta invertido: bajar es positivo).

### Mapeo Frontend
Igual que On Time con `late_pct` / `late_orders`.

---

## Tarjetas Orders Quantities (5 cards)

| Tarjeta | Campo JSON | Origen columna |
|---------|------------|----------------|
| Quantity Expected | `quantity_expected` | `QUANTITYEXPECTED` sum |
| Quantity Received | `quantity_received` | `QUANTITYBOOKED` sum |
| Quantity Pending | `quantity_pending` | `QUANTITYEXPECTEDLEFT` sum |
| Lines | `total_lines` | count SKU |
| % Quantity Received | `quantity_received_pct` | calculado |

### Endpoint Backend
`GET /inbound/charts` → `tab.summary` + `tab.summaryDeltas`

---

## Gráfico Orders On Time (pestaña Monthly)

### Descripción visual
Gráfico combo ECharts: barras Total Orders + línea On Time %.

### Objetivo
Tendencia mensual de cumplimiento on-time.

### Endpoint Backend
`GET /inbound/charts` → `tab.charts.ordersOnTime[]`

### Origen del dato
1. Preferido: `inbound_monthly_ontime_archive` ∪ `inbound_monthly_ontime_recent`
2. Fallback: `asn_analysis.calculate_orders_on_time_by_period` sobre DataFrame

### JSON recibido
```json
[
  {
    "label": "2026-01",
    "totalOrders": 120,
    "onTimeOrders": 100,
    "lateOrders": 20,
    "onTimePct": 83.3,
    "ordersTrend": 115.0,
    "onTimePctTrend": 81.0
  }
]
```

### Mapeo Frontend (`ordersOnTimeOption`)
- Eje X: `label` (mes)
- Barras: `totalOrders`
- Línea: `onTimePct` (%)
- Colores: paleta Quick (amarillo/marrón/verde según tema)

---

## Gráfico Expected vs Received (pestaña Volume Trends)

### Descripción visual
Barras superpuestas: Expected (marrón) vs Received (amarillo).

### Objetivo
Comparar volumen esperado vs recibido por mes.

### Endpoint Backend
`tab.charts.expectedReceived[]`

### Origen del dato
1. Preferido: `inbound_monthly_kpi_archive` ∪ `inbound_monthly_kpi_recent`
2. Fallback: `asn_analysis.calculate_expected_vs_received_by_period`

### JSON recibido
```json
[
  {
    "label": "2026-01",
    "expected": 22000,
    "received": 20500,
    "expectedTrend": 21500,
    "receivedTrend": 20000
  }
]
```

### Mapeo Frontend (`expectedReceivedOption`)
- Eje X: `label`
- Serie 1 barras: `expected`
- Serie 2 barras: `received`

---

## HelpPanel

### Descripción visual
Panel informativo con título y cuerpo de texto.

### Objetivo
Explicar reglas on-time específicas del cliente seleccionado.

### Endpoint Backend
`GET /inbound/summary` → `measurementHelp` (solo si `client ≠ All`)

### Origen del dato
`services/kpi_help_text.py` → `inbound_ontime_help(client)`

---

## Tabla Late ASNs

### Descripción visual
Tabla colapsable paginada con búsqueda y export CSV.

### Objetivo
Listar ASNs tardíos para acción operativa.

### Endpoint Backend
`GET /inbound/tables?table=late_asns&tab=...&page=...`

### Origen del dato
`asn_analysis.build_late_asn_table`

### Columnas
ID, POREFERENCE, TYPE, BOOKEDINDATE, QUANTITYEXPECTED, QUANTITYBOOKED, ASNSTATUS

### Mapeo Frontend
`LazyLateTable` → `apiGetInboundTable` → `DataTable`

---

## Tabla Top Received Products

### Descripción visual
Tabla con imagen, SKU, nombre, unidades y conteo ASN.

### Objetivo
Identificar productos con mayor volumen recibido.

### Endpoint Backend
`GET /inbound/tables?table=top_products`

### Origen del dato
`asn_analysis.build_top_received_products_table` (máx. 3 filas en lógica; hasta 20 en API)

### Condición de visibilidad
`topProductsMeta.totalRows > 0` y cliente con URLs de imagen

---

## Tabla ASN Detail

### Descripción visual
Tabla completa de todas las líneas ASN filtradas, paginada 100/página.

### Objetivo
Auditoría detallada exportable a CSV.

### Endpoint Backend
`GET /inbound/detail?page=...&pageSize=...`

### Origen del dato
`mintsoft_asn_analytics` filtrado + `col.format_datetime_columns`

### Mapeo Frontend
`LazyDetailTable` → `apiGetInboundDetail`

---

# 12. Relaciones entre componentes

```mermaid
flowchart TB
    subgraph Frontend
        PAGE[page.tsx]
        DASH[InboundDashboard]
        HOOK[useKpiProgressiveDashboard]
        STREAM[fetchKpiStream]
        API_CLIENT[api.ts]
        CHARTS[LazyEChart + options.ts]
        TABLES[LazyLateTable / LazyDetailTable]
    end

    subgraph Backend
        ROUTER[kpi.py]
        SVC[inbound_service]
        SNAP[inbound_snapshot_service]
        DC[data_cache]
        RC[response_cache]
    end

    subgraph Analytics
        AA[asn_analysis]
        KCD[kpi_chart_data]
        ISD[inbound_summary_deltas]
        MV[kpi_mv]
    end

    subgraph Data
        ANA[(mintsoft_asn_analytics)]
        LAY[(inbound_monthly_*)]
        ETL[sync_mintsoft_asn]
    end

    PAGE --> DASH --> HOOK
    HOOK --> STREAM --> ROUTER
    HOOK --> API_CLIENT --> ROUTER
    DASH --> CHARTS
    DASH --> TABLES --> API_CLIENT
    ROUTER --> SVC --> DC --> ANA
    SVC --> RC
    ROUTER --> SNAP
    SVC --> AA
    SVC --> KCD --> MV --> LAY
    SVC --> ISD
    ETL --> ANA --> LAY
```

| Relación | Descripción |
|----------|-------------|
| `InboundDashboard` ↔ `useKpiProgressiveDashboard` | dataset=`inbound`, streamExtra.tab, mergeInboundPayload |
| Hook ↔ `kpiStream.ts` | Construye URL SSE; modo snapshot si `NEXT_PUBLIC_KPI_API_MODE=snapshot` |
| `inbound_service` ↔ `asn_analysis` | Toda agregación de negocio en Python, no en React |
| `kpi_chart_data` ↔ `kpi_mv` | Charts históricos evitan escanear DataFrame completo |
| ETL ↔ `warm_cache` | Primera petición post-sync no paga cold load |
| Snapshots ↔ SSE | Tres variantes tab pre-calculadas tras ETL |

---

# 13. Dependencias

## Mapa principal

```
Mintsoft API (/api/ASN/List)
    ↓
sync_mintsoft_asn.py
    ↓
mintsoft_asn_list
    ↓
mintsoft_asn_analytics_transform.py
    ↓
inbound_asn_pipeline.py (transform)
    ↓
mintsoft_asn_analytics
    ↓
inbound_monthly_kpi_layers.py
    ↓
inbound_monthly_*_archive / *_recent
    ↓
kpi_mv.fetch_inbound_* (charts)
    ↓
inbound_service.py
    ↓
api/app/routers/kpi.py
    ↓
fetchKpiStream / api.ts
    ↓
useKpiProgressiveDashboard
    ↓
InboundDashboard.tsx
    ↓
Usuario
```

## Dependencias por capa

| Elemento | Depende de | Motivo |
|----------|------------|--------|
| `mintsoft_asn_analytics` | `mintsoft_asn_list`, `asn_constants` | Solo estados booked-in |
| `inbound_service` | `data_cache`, `filters`, `asn_analysis` | Servicio API |
| `inbound_historical_chart_data` | `kpi_mv`, `asn_analysis` | Performance charts |
| `build_inbound_charts` | `inbound_summary_deltas` | Deltas en tarjetas |
| `InboundDashboard` | `useKpiProgressiveDashboard` | Separación data/UI |
| `snapshot/builder.py` | `refresh_mintsoft_asn_analytics`, layers | Snapshots post-ETL |
| `warm_kpi_caches(["inbound"])` | `load_analytics_dataframe` | Cache caliente |

---

# 14. Posibles puntos críticos

## Consultas pesadas

| Punto | Riesgo | Mitigación existente |
|-------|--------|----------------------|
| `load_analytics_dataframe()` SELECT completo | Escaneo tabla grande en cache miss | Caché in-memory TTL 300s + refresh token |
| Filtros pandas en memoria | CPU/RAM con datasets muy grandes | Capas mensuales para charts; índices en analytics |
| `build_inbound_detail_table` sin caché | Recalcula en cada página | Paginación server-side; tabla lazy |

## Transformaciones complejas

| Punto | Riesgo |
|-------|--------|
| Regla LANDERS en TYPE | Lógica especial en `columns.py` |
| INSERT-only analytics | Correcciones históricas requieren intervención manual |
| Shift −6h en datetimes | Puede confundir si Mintsoft cambia formato API |
| MV legacy vs layers | Conteo por PO vs ASN puede divergir en despliegues antiguos |

## Cuellos de botella

| Punto | Descripción |
|-------|-------------|
| ETL API Mintsoft | Una llamada por cliente; ventana 5 días pero histórico acumula |
| Upsert chunks 250 | Muchas round-trips DB en sync grandes |
| SSE serial | charts espera summary; tables_meta espera charts |
| Cambio de tab | Dispara stream completo nuevo (query key incluye tab) |
| Single DataFrame cache | No compartido entre workers sin Redis response cache |

## Duplicidad de lógica

| Área | Detalle |
|------|---------|
| UI legacy vs Next.js | UI migrada a Next.js; pipeline compartido vía `api/app/services/kpi/` |
| MV vs Layers | Dos mecanismos; layers preferidas si existen |
| Summary en summary vs charts | Deltas solo en charts (diferente a outbound) |

## Posibles mejoras

| Mejora | Beneficio |
|--------|-----------|
| Filtrado SQL pushdown (year/client) | Reducir tamaño DataFrame en memoria |
| UPDATE selectivo en analytics | Corregir filas sin rebuild manual |
| i18n completo en InboundDashboard | Hoy muchas etiquetas están hardcoded en inglés |
| Unificar top_n API vs asn_analysis | Backend usa top_n=3 pero API permite hasta 20 |

---

# 15. Verificación ETL y herramientas de diagnóstico

Herramientas **independientes del dashboard** para auditar qué devuelve la API Mintsoft. **No alimentan la UI.**

## Cuándo usar cada herramienta

| Situación | Herramienta |
|-----------|---------------|
| ¿Qué ASNs trae la API con estos filtros? | `sync_mintsoft_asn_download_validation` |
| ¿El mapping de columnas es correcto? | Tests + comparar validation vs `mintsoft_asn_list` |
| ¿Los KPIs cuadran? | ETL productivo + `mintsoft_asn_analytics` |

```mermaid
flowchart LR
    subgraph Diagnóstico
        V[sync_mintsoft_asn_download_validation]
        VAL[(mintsoft_asn_download_validation)]
    end
    subgraph Productivo
        S[sync_mintsoft_asn]
        ANA[(mintsoft_asn_analytics)]
        API[Inbound KPI API]
    end
    MS[Mintsoft API] --> V --> VAL
    MS --> S --> ANA --> API
```

## Download Validation ASN

| Aspecto | ETL productivo | ETL validación |
|---------|----------------|----------------|
| Tabla destino | `mintsoft_asn_list` | `mintsoft_asn_download_validation` |
| Transformaciones | Pipeline + analytics + layers | **Ninguna** |
| Política datos | Upsert histórico | **TRUNCATE + INSERT** última corrida |
| Alimenta dashboard | Sí | **No** |
| Trazabilidad | — | `validation_run_id`, `api_client_seq` |

### Archivos

| Archivo | Rol |
|---------|-----|
| `services/etl/sync_mintsoft_asn_download_validation.py` | Lógica ETL validación |
| `scripts/052_mintsoft_asn_download_validation.sql` | DDL tabla |
| `tests/test_mintsoft_asn_download_validation.py` | Tests unitarios |

### Ejecución

```powershell
python -m services.etl.sync_mintsoft_asn_download_validation
```

---

# 16. Resumen ejecutivo

**Inbound** es el panel de control de recepciones del almacén en Quick Control Tower. Permite a clientes y operadores conocer, en tiempo casi real, si las mercancías entrantes llegan **a tiempo** y en las **cantidades correctas**, separando recepciones normales de devoluciones.

## Qué hace

- Muestra KPIs de cumplimiento (On Time / Late), volúmenes y líneas
- Ofrece gráficos mensuales de tendencia y comparación Expected vs Received
- Permite filtrar por año, mes, trimestre y cliente
- Pestañas Total, Normal y Return para análisis por tipo de ASN
- Tablas de ASNs tardíos, top productos y detalle exportable

## Cómo fluye la información

1. Mintsoft registra ASNs booked-in
2. ETL nocturno/periódico extrae vía API y guarda en PostgreSQL
3. Pipeline calcula TYPE, ON_TIME y métricas de cantidad
4. Capas mensuales pre-agregan datos para gráficos rápidos
5. FastAPI sirve JSON por secciones con caché
6. Next.js recibe datos progresivamente (SSE) y renderiza la UI

## Cómo se transforma

- Solo ASNs en estado Booked In entran en analytics
- Días hábiles entre muelle estimado y booked-in determinan On Time / Late
- Umbrales: 2 días (NORMAL), 7 días (RETURN)
- Conteo por ID de ASN, no por PO
- Cantidades: suma de líneas SKU

## Cómo llega al usuario

Ruta `/platform/customer-kpi/inbound` → stream SSE → tarjetas primero → gráficos → tablas bajo demanda. Usuarios cliente ven solo su data; usuarios empresa ven todos los clientes.

## Piezas participantes

| Capa | Componentes clave |
|------|-------------------|
| Origen | Mintsoft WMS API |
| ETL | `sync_mintsoft_asn`, `inbound_asn_pipeline`, layers |
| Base de datos | `mintsoft_asn_list`, `mintsoft_asn_analytics`, `inbound_monthly_*` |
| Backend | FastAPI `inbound_service`, caché, snapshots |
| Frontend | `InboundDashboard`, `useKpiProgressiveDashboard`, ECharts |

Este capítulo documenta el módulo Inbound en **Next.js**. Está diseñado como documento independiente para integrarse en el manual completo del sistema.

---

## Apéndice — Módulos relacionados

| Módulo | Documento | Contenido relevante |
|--------|-----------|---------------------|
| **Finances** | [`Finances.md`](Finances.md) | Dashboard `/platform/finances`, cargue secuencial **Blue Jay Trucking** y **Quick Logistics**, homologación de encabezados QuickBooks (`Account Name` → `Account`, etc.), API `/api/finance/uploads/*` |
| **Outbound** | [`Outbound.md`](Outbound.md) | KPIs de despacho Mintsoft |

Para parámetros de cargue de archivos financieros (Blue Jay, Quick Logistics, aliases de columnas, formatos y flujo Next.js), ver la sección **Carga Blue Jay Trucking y Quick Logistics** en [`Finances.md`](Finances.md).
