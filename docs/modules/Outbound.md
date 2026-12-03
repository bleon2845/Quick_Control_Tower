# Outbound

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
17. [NUMBEROFPARCELS y Volume Pallets (BENECASA)](#17-numberofparcels-y-volume-pallets-benecasa)

---

# 1. Introducción

## ¿Qué es Outbound?

**Outbound** es el módulo de la plataforma Quick Control Tower (QCT) dedicado al seguimiento de **pedidos de salida** (orders) que el almacén recibe, prepara (picking), empaqueta y despacha hacia el cliente final. En términos operativos, responde a la pregunta: *¿cómo estamos cumpliendo con los despachos de nuestros clientes?*

## ¿Qué problema resuelve?

Este módulo outbound está implementado en **Next.js** (`/platform/customer-kpi/outbound`). Permite a operadores, supervisores y clientes:

- Medir el **cumplimiento de despachos a tiempo** (On Time / Late).
- Analizar **volúmenes, canales y tendencias** por mes, día de la semana y punto de venta.
- Para **BENECASA**, ver **volumen de pallets** (`NUMBEROFPARCELS`) por día o por mes (tab Volume Pallets).
- Revisar **tiempos de proceso** del flujo de salida (creación → picking → staging → despacho).
- Consultar **tablas detalladas** de pedidos tardíos, detalle de órdenes y novedades **IN FULL**.

## ¿Qué información procesa?

| Categoría | Ejemplos |
|-----------|----------|
| Identificación de pedido | Número de orden, cliente, canal, punto de venta |
| Fechas clave | Fecha de creación, picking, despacho requerido, despacho real |
| Estado | DESPATCHED, CANCELLED, etc. |
| Cumplimiento | On Time / Late, Cutoff On Time / Late (cliente LANDERS) |
| Volumen | Líneas por pedido, unidades (quantity), totales; pallets (`NUMBEROFPARCELS`) para BENECASA |
| Tiempos de proceso | Días y horas hábiles entre etapas del flujo |

**Fuente primaria:** API de Mintsoft (`GET /api/Order/List`), sincronizada periódicamente hacia PostgreSQL.

## ¿Qué actores utilizan esta página?

| Actor | Uso típico |
|-------|------------|
| **Usuario cliente** | Ve únicamente los KPIs de su `clientShortname` asignado |
| **Usuario empresa (company)** | Puede filtrar por cualquier cliente o ver todos |
| **Operaciones / supervisión** | Monitorea cumplimiento, tiempos de proceso y pedidos tardíos |
| **Administración / ETL** | Ejecuta sincronización y mantiene tablas analíticas |

## Objetivo funcional dentro de la plataforma

Outbound forma parte del módulo **Customer KPI** (`/platform/customer-kpi/outbound`), junto con Inbound. Su objetivo es ofrecer un panel de control **progresivo, filtrable y exportable** que refleje con paridad funcional la UI anterior, con mejoras de rendimiento (SSE, caché, capas mensuales pre-agregadas).

**Ruta en la aplicación:** `/platform/customer-kpi/outbound`

---

# 2. Glosario

| Término | Definición |
|---------|------------|
| **Outbound** | Operaciones de salida de mercancía del almacén hacia el cliente final |
| **Order (Pedido)** | Orden de despacho registrada en Mintsoft; puede tener múltiples líneas (items) |
| **Despatch / Despacho** | Momento en que el pedido sale del almacén (`DESPATCHDATE`) |
| **DESPATCHED** | Estado terminal que indica que el pedido ya fue despachado |
| **On Time / Late** | Indicador de cumplimiento: el pedido llegó a tiempo o tarde según reglas del cliente |
| **Cutoff** | Regla adicional para LANDERS: pedidos creados entre 11:00 y 18:00 el mismo día del despacho requerido se marcan como Late |
| **Picking** | Proceso de recolección de productos en el almacén |
| **Stage Time** | Tiempo entre fin de picking y despacho |
| **Channel** | Canal de venta (ej. Amazon, Distribuidores USA) |
| **Point of Sale (POS)** | Punto de venta; en el dashboard se representa por `COMPANYNAME` |
| **NUMBEROFPARCELS** | Campo de cabecera Mintsoft: cantidad de pallets/bultos del pedido. En analytics vive en `analytics_row`; **no** es columna SQL propia |
| **Volume Pallets** | Tab de Analytics Charts **solo BENECASA**: barras de pallets despachados, toggle Daily (default) / Monthly |
| **KPI** | Indicador clave de rendimiento (Key Performance Indicator) |
| **ETL** | Extract, Transform, Load — proceso que extrae datos de Mintsoft, los transforma y los carga en PostgreSQL |
| **MV (Materialized View)** | Vista materializada en PostgreSQL con agregados precalculados (`mv_outbound_monthly_*`) |
| **Warm Table / Layer** | Tablas incrementales en `analytics.outbound_monthly_*_{archive,recent}` (script 130; vistas compat en `public`) que reemplazan el refresh completo de MVs; overrides en `warehouse.outbound_ontime_override` |
| **Analytics Table** | Tabla `analytics.order_line` (vista compat `public.mintsoft_orders_analytics`) con datos ya transformados listos para KPIs |
| **Capas Warehouse** | `raw.mintsoft_order` → `staging.mintsoft_order_line` (+ namevalue) → `analytics.order_line` (scripts 127–128; inventario `warehouse-layers-orders.md`) |
| **SSE (Server-Sent Events)** | Protocolo de streaming HTTP que envía datos progresivamente al frontend |
| **API / Endpoint** | Punto de acceso HTTP del backend FastAPI |
| **Pipeline** | Secuencia de transformaciones (`outbound_orders_pipeline.py`) |
| **Dashboard** | Panel visual con tarjetas, gráficos y tablas |
| **TanStack Query** | Librería de gestión de estado servidor en React |
| **Snapshot** | Respuesta JSON pre-construida almacenada en `dashboard_snapshot` para lectura rápida |
| **Mintsoft** | Sistema WMS (Warehouse Management System) fuente de pedidos |
| **NameValues** | Metadatos adicionales por pedido (picking start/finish, usuario, etc.) |
| **Business Day** | Día hábil excluyendo fines de semana y feriados federales de EE.UU. |
| **Value Stream Map** | Visualización de tiempos promedio/medianos por etapa del proceso outbound |
| **Download Validation** | Proceso ETL auxiliar que guarda un snapshot plano de lo que devuelve la API Mintsoft, sin transformaciones de negocio, para inspección SQL |
| **validation_run_id** | UUID que identifica una ejecución concreta del ETL de validación |
| **api_page** | Número de página de la API Mintsoft de la que provino cada fila (trazabilidad de paginación) |

---

# 3. Arquitectura General

## Diagrama de flujo de datos

```mermaid
flowchart TB
    subgraph Origen["Origen externo"]
        MS["Mintsoft API<br/>GET /api/Order/List"]
    end

    subgraph ETL["ETL (Python)"]
        SYNC["sync_mintsoft_orders.py"]
        TRANS["mintsoft_orders_analytics_transform.py"]
        PIPE["outbound_orders_pipeline.py"]
        LAYERS["outbound_monthly_kpi_layers.py"]
    end

    subgraph DB["PostgreSQL"]
        RAW["raw.mintsoft_order"]
        LIST["staging.mintsoft_order_line"]
        NV["staging.mintsoft_order_namevalue"]
        ANA["analytics.order_line"]
        ARCH["outbound_monthly_*_archive"]
        REC["outbound_monthly_*_recent"]
        MV["mv_outbound_monthly_*"]
        SNAP["dashboard_snapshot"]
    end

    subgraph Backend["Backend FastAPI"]
        SVC["outbound_service.py"]
        CACHE["data_cache + response_cache"]
        ANAL["out_analysis + kpi_chart_data"]
    end

    subgraph Frontend["Frontend Next.js"]
        HOOK["useKpiProgressiveDashboard"]
        DASH["OutboundDashboard.tsx"]
        USER["Usuario"]
    end

    MS --> SYNC
    SYNC --> RAW
    SYNC --> LIST
    SYNC --> NV
    LIST --> TRANS
    NV --> TRANS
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

1. **Extracción:** El ETL consulta la API de Mintsoft por cliente activo, guarda el payload en `raw.mintsoft_order` y persiste líneas/NameValues en staging (upsert). Las vistas `public.mintsoft_orders_*` mantienen el contrato de lectura legado (Finance).
2. **Transformación:** Filas nuevas de staging se transforman con reglas de negocio (ontime, cutoff, tiempos hábiles) y se insertan en `analytics.order_line` (solo INSERT, sin UPDATE).
3. **Pre-agregación:** Tras cada ETL, las capas mensuales (`outbound_monthly_*`) congelan meses cerrados y refrescan meses recientes. Si no existen, se refrescan las Materialized Views legacy.
4. **Backend:** FastAPI carga el DataFrame analítico (con caché en memoria), aplica filtros del usuario y calcula summary, charts y metadatos de tablas.
5. **Entrega progresiva:** El frontend recibe primero KPIs (SSE `summary`), luego gráficos (`charts`) y metadatos de tablas (`tables_meta`). Las tablas completas se cargan bajo demanda con paginación.
6. **Visualización:** React renderiza tarjetas, gráficos ECharts y tablas lazy con exportación CSV.

---

# 4. Tecnologías utilizadas

| Tecnología | Uso dentro del proyecto | Motivo |
|------------|---------------------------|--------|
| **Next.js 15** | Framework del frontend; ruta `/platform/customer-kpi/outbound` | App Router, SSR/CSR híbrido, estándar del proyecto |
| **React 19** | Componentes de UI (`OutboundDashboard.tsx`, shared `kpi/*`) | Biblioteca UI declarativa |
| **TypeScript** | Tipado estricto en frontend (`types/kpi.ts`, hooks, API client) | Seguridad de tipos y mantenibilidad |
| **TailwindCSS** | Estilos (glass-card, quick-yellow, responsive) | Design system unificado del proyecto |
| **TanStack Query** | Caché cliente, SWR, keys por filtro (`useKpiProgressiveDashboard`) | Estado servidor con refetch inteligente |
| **ECharts** | Gráficos combo, pie, bar, line (`LazyEChart`, `options.ts`) | Rendimiento con datasets medianos/grandes |
| **Framer Motion** | *(indirecto vía componentes compartidos)* | Animaciones suaves en UI premium |
| **FastAPI** | Router `/api/kpi/outbound/*`, SSE streaming | API async Python, tipado, OpenAPI |
| **Python 3.11** | ETL, servicios analíticos, pipeline outbound | Stack backend del proyecto |
| **Pandas** | Transformaciones, filtros, agregaciones en `out_analysis`, `kpi_chart_data` | Análisis tabular eficiente |
| **SQLAlchemy** | Acceso a PostgreSQL en ETL y servicios | ORM/query layer estándar |
| **PostgreSQL** | Tablas list, analytics, layers, MVs, snapshots | Base de datos operacional |
| **Redis** | Caché JSON de respuestas KPI (`response_cache.py`) | TTL 300s; fallback a memoria local si no disponible |
| **SSE** | `GET /api/kpi/outbound/stream` | Entrega progresiva sin bloquear UI |
| **Node.js** | Runtime de build/dev para Next.js | Toolchain frontend |
| **Mintsoft REST API** | Fuente de pedidos (`/api/Order/List`) | Sistema WMS autoritativo |
| **Lucide React** | Iconos en Value Stream Map y sidebar | Iconografía consistente |
| **NumPy** | Tendencia lineal en gráfico mensual on-time % | Cálculo de `onTimePctTrend` |

---

# 5. Estructura de carpetas

```
Quick_Control_Tower/
├── web/src/
│   ├── app/platform/customer-kpi/outbound/
│   │   └── page.tsx                    # Ruta Next.js (shell delgado)
│   ├── components/kpi/
│   │   ├── OutboundDashboard.tsx       # Dashboard principal Outbound
│   │   ├── ValueStreamMap.tsx          # Mapa de flujo de valor (solo Outbound)
│   │   ├── KpiFiltersPanel.tsx         # Barra de filtros compartida
│   │   ├── KpiCard.tsx                 # Tarjetas KPI
│   │   ├── KpiSectionHeader.tsx        # Refresh por zona
│   │   ├── KpiRefreshIndicator.tsx     # Barra de progreso SSE
│   │   ├── LazyLateTable.tsx           # Tabla paginada pedidos tardíos
│   │   ├── LazyDetailTable.tsx         # Tabla paginada detalle
│   │   └── charts/
│   │       ├── options.ts              # Builders ECharts (inbound + outbound)
│   │       ├── ChartCard.tsx           # Contenedor + export PNG
│   │       ├── LazyEChart.tsx          # Carga diferida ECharts
│   │       └── echartsCore.ts          # Tree-shaking ECharts
│   ├── hooks/
│   │   └── useKpiProgressiveDashboard.ts  # Hook SSE + TanStack Query
│   ├── lib/
│   │   ├── api.ts                      # Cliente REST outbound
│   │   ├── kpiStream.ts                # Parser SSE + URL builder
│   │   ├── fetchKpiStream.ts           # Orquestador stream progresivo
│   │   ├── kpiQueryKeys.ts             # Cache keys TanStack
│   │   └── kpiFormat.ts                # Formato números/porcentajes
│   └── types/
│       └── kpi.ts                      # DTOs OutboundDashboard, KpiSummary
│
├── api/app/
│   ├── routers/kpi.py                  # Endpoints /api/kpi/outbound/*
│   └── services/kpi/
│       ├── outbound_service.py         # Orquestación backend Outbound
│       ├── outbound_snapshot_service.py # Lectura snapshots PostgreSQL
│       ├── data_cache.py               # Caché DataFrame in-memory
│       ├── response_cache.py           # Caché JSON Redis/memoria
│       ├── warm_cache.py               # Precalentamiento post-ETL
│       └── common.py                   # KpiFilterParams, auth cliente
│
├── services/
│   ├── outbound_orders_pipeline.py     # Transformaciones de negocio
│   ├── outbound_monthly_kpi_layers.py  # Capas mensuales archive/recent
│   ├── out_analysis.py                 # Summary, tablas late, process time
│   ├── outbound_summary_deltas.py      # Deltas % periodo anterior (sin ETL extra)
│   ├── kpi_chart_data.py               # Series para gráficos (sin Plotly)
│   ├── kpi_mv.py                       # Refresh MV + query capas/MV
│   ├── filters.py                      # Filtros year/month/period/client
│   ├── constants/outbound_constants.py # Reglas ontime, holidays, remap
│   ├── api/orders_list.py              # Cliente API Mintsoft
│   └── etl/
│       ├── sync_mintsoft_orders.py     # ETL principal
│       ├── sync_mintsoft_orders_download_validation.py  # Snapshot API plano (diagnóstico)
│       ├── sync_mintsoft_orders_yesterday_test.py       # Prueba API sin escribir en BD
│       ├── mintsoft_orders_analytics_transform.py  # List → analytics
│       ├── mintsoft_client_shortname_lookup.py
│       └── schema_bootstrap.py         # DDL bootstrap tablas
│
├── scripts/
│   ├── 016_mintsoft_orders_list.sql
│   ├── 017_mintsoft_orders_list_indexes.sql
│   ├── 018_mintsoft_orders_namevalues_list.sql
│   ├── 019_mintsoft_orders_analytics.sql
│   ├── 045_kpi_analytics_perf.sql      # MVs legacy (manual)
│   ├── 050_mintsoft_orders_download_validation.sql  # Tabla snapshot validación
│   ├── 051_outbound_monthly_kpi_layers.sql  # Warm tables
│   ├── 070_mintsoft_orders_analytics_numberofparcels.sql  # Backfill NUMBEROFPARCELS
│   └── sync_mintsoft_orders_download_validation.py # CLI validación
│
├── tests/
│   ├── test_mintsoft_orders_analytics_refresh_mode.py
│   ├── test_outbound_volume_pallets.py
│   └── test_mintsoft_orders_download_validation.py
```

## Propósito de cada carpeta

| Carpeta | Propósito |
|---------|-----------|
| `web/src/app/.../outbound/` | Punto de entrada de la ruta; delega al componente dashboard |
| `web/src/components/kpi/` | UI reutilizable KPI; Outbound usa la mayoría de componentes |
| `web/src/hooks/` | Lógica de carga progresiva compartida inbound/outbound |
| `web/src/lib/` | Cliente API, streaming SSE, utilidades de formato |
| `api/app/routers/` | Definición HTTP de endpoints |
| `api/app/services/kpi/` | Capa de servicio FastAPI; sin pandas en React |
| `services/` | Lógica analítica reutilizada por API y ETL |
| `services/etl/` | Sincronización Mintsoft → PostgreSQL |
| `scripts/` | Migraciones SQL de esquema e índices |

---

# 6. Documentación de cada archivo

## web/src/app/platform/customer-kpi/outbound/page.tsx

### Propósito
Punto de entrada de la ruta Next.js. Renderiza el componente `OutboundDashboardView` como página cliente.

### Responsabilidad
Separar routing de lógica de negocio; mantener el shell mínimo.

### Dependencias
- Importa: `OutboundDashboardView` desde `@/components/kpi/OutboundDashboard`
- Dependen de él: layout de plataforma (`AppShell`), sidebar navigation

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `default export (Page)` | — | JSX | Renderiza `<OutboundDashboardView />` |

### Flujo y conexiones
- **Quién llama:** Next.js App Router al navegar a `/platform/customer-kpi/outbound`
- **A quién llama:** `OutboundDashboard.tsx`
- **Cuándo:** Cada visita a la ruta
- **Recibe:** Parámetros de ruta (ninguno adicional)
- **Entrega:** Árbol React del dashboard

---

## web/src/components/kpi/OutboundDashboard.tsx

### Propósito
Componente principal del dashboard Outbound. Orquesta filtros, KPI cards, gráficos tabulados, Value Stream Map y tablas lazy.

### Responsabilidad
Presentar toda la UI Outbound y conectar datos del hook progresivo con visualizaciones.

### Dependencias
- Importa: `useKpiProgressiveDashboard`, componentes `kpi/*`, `api.ts`, `options.ts`, `ValueStreamMap`, `useAuth`
- Dependen de él: `page.tsx`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `mergeOutboundPayload` | `acc`, `event`, `payload` | `Partial<OutboundDashboard>` | Fusiona eventos SSE en estado acumulado |
| `OutboundDashboardView` | — | JSX | Componente principal exportado por defecto |

### Flujo y conexiones
- **Quién llama:** `page.tsx`
- **A quién llama:** `useKpiProgressiveDashboard`, APIs de tablas lazy, builders ECharts
- **Cuándo:** Montaje inicial y cada cambio de filtro (debounced 450ms)
- **Recibe:** Token auth, filtros, payloads SSE/REST
- **Entrega:** UI completa con KPIs, charts, tablas

---

## web/src/components/kpi/ValueStreamMap.tsx

### Propósito
Visualiza cuatro etapas del proceso outbound con promedios y medianas de días/horas hábiles.

### Responsabilidad
Traducir `processMetrics` del backend en tarjetas expandibles con descripción de negocio. Las tarjetas expanden en overlay absoluto para no desplazar el layout; los conectores verde/rojo permanecen anclados con offset fijo desde la parte superior.

### Dependencias
- Importa: `ProcessMetric` type, `formatDecimal`, Lucide icons
- Dependen de él: `OutboundDashboard.tsx`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `ValueStreamMap` | `{ metrics: Record<string, ProcessMetric> }` | JSX | Renderiza 4 pasos expandibles |

### Flujo y conexiones
- **Quién llama:** `OutboundDashboard` cuando `data.processMetrics` existe
- **Cuándo:** Tras evento SSE `summary`
- **Recibe:** Métricas `time_start_operation`, `time_picking`, `time_stage`, `time_process_complete`
- **Entrega:** Visualización interactiva de tiempos de proceso

---

## web/src/hooks/useKpiProgressiveDashboard.ts

### Propósito
Hook compartido inbound/outbound para carga progresiva vía SSE y refresh por zona.

### Responsabilidad
Gestionar filtros debounced, TanStack Query, fases SSE y refresh granular de summary/charts.

### Dependencias
- Importa: `fetchKpiStream`, `kpiQueryKeys`, `apiGetOutboundSummary/Charts/TablesMeta`
- Dependen de él: `OutboundDashboard.tsx`, `InboundDashboard.tsx`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `defaultKpiFilters` | `clientShortname?` | `KpiFilterState` | Filtros iniciales Inbound (year/month = All) |
| `defaultOutboundKpiFilters` | `clientShortname?` | `KpiFilterState` | Outbound: año y mes actuales; cliente del usuario |
| `useKpiProgressiveDashboard` | `{ token, dataset, mergePayload, ... }` | Hook state + actions | Orquesta query, SSE, refresh, zone refresh |

### Flujo y conexiones
- **Quién llama:** Dashboard components
- **A quién llama:** `fetchKpiStream` → `/api/kpi/outbound/stream`; REST para zone refresh
- **Cuándo:** Auth ready + token disponible; re-ejecuta al cambiar `appliedFilters`
- **Recibe:** Token JWT, filtros, callbacks merge
- **Entrega:** `data`, `phase`, `refresh`, `refreshZone`, timestamps por zona

---

## web/src/lib/api.ts (sección Outbound)

### Propósito
Cliente HTTP tipado para todos los endpoints Outbound.

### Tabla de funciones (Outbound)

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `apiInvalidateKpiCache` | `token`, `"outbound"` | `Promise<void>` | POST invalidación caché |
| `apiGetOutboundSummary` | `token`, filters, signal | `Promise<OutboundDashboard>` | GET summary |
| `apiGetOutboundCharts` | `token`, filters, signal | `Promise<Partial<OutboundDashboard>>` | GET charts |
| `apiGetOutboundTablesMeta` | `token`, filters, signal | `Promise<...>` | GET metadatos tablas |
| `apiGetOutboundTable` | `token`, filters, table, page, pageSize, signal | `Promise<KpiDetailPage>` | GET tabla paginada |
| `apiGetOutboundDetail` | `token`, filters, page, pageSize, signal | `Promise<KpiDetailPage>` | GET detalle paginado |
| `apiGetOutboundDashboard` | `token`, filters | `Promise<OutboundDashboard>` | Legacy; **no usado en frontend** |

---

## api/app/services/kpi/outbound_service.py

### Propósito
Capa de servicio FastAPI que envuelve la lógica analítica existente en `services/`.

### Responsabilidad
Cargar DataFrame analítico, aplicar filtros, construir DTOs JSON cacheables por sección.

### Dependencias
- Importa: `get_cached_analytics`, `with_response_cache`, `out_analysis`, `kpi_chart_data`, `load_analytics_dataframe`
- Dependen de él: `api/app/routers/kpi.py`, `outbound_snapshot_service.py`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `_format_detail_view` | `df: DataFrame` | `DataFrame` | Formatea columnas datetime para tabla detalle |
| `_load_raw_df` | — | `DataFrame` | Carga analytics con caché in-memory |
| `_finalize_views` | `df`, `params` | 4 DataFrames | Aplica filtros: complete, monthly, volume, detail view |
| `_params_hash` | `params`, `**extra` | `str` | Hash para clave de caché |
| `_load_frames` | `user`, `params` | frames \| error dict | Carga + filtra; enforce client auth |
| `build_outbound_meta` | `user` | `dict` | Clientes, refresh token |
| `build_outbound_summary` | `user`, `params` | `dict` | KPIs, summaryDeltas, process metrics, help, detail meta |
| `build_outbound_charts` | `user`, `params` | `dict` | Series para todos los gráficos |
| `build_outbound_table` | `user`, `params`, table, page, page_size | `dict` | Tabla late_ontime o late_cutoff paginada |
| `build_outbound_tables_meta` | `user`, `params` | `dict` | Conteos totalRows por tabla |
| `build_outbound_dashboard` | `user`, `params` | `dict` | Agregador legacy summary+charts |
| `build_outbound_detail_table` | `user`, `params`, page, page_size | `dict` | Detalle paginado (**sin caché response**) |

### Flujo y conexiones
- **Quién llama:** Router KPI, snapshot builder
- **A quién llama:** PostgreSQL vía `load_analytics_dataframe`, pandas en `out_analysis`/`kpi_chart_data`
- **Cuándo:** Cada request HTTP o evento SSE
- **Recibe:** Filtros year/month/period/client, usuario autenticado
- **Entrega:** JSON serializable por sección

---

## services/outbound_orders_pipeline.py

### Propósito
Pipeline de transformación de pedidos raw → dataset analítico. Réplica la rama API del dashboard Outbound.

### Responsabilidad
Aplicar reglas de negocio: fechas, tiempos hábiles, ontime, cutoff, observaciones.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `normalize_landers_channel_names` | `df` | `DataFrame` | Remap API/MANUAL INPUT → Distribuidores USA |
| `apply_outbound_ontime_rules` | `df` | `DataFrame` | Calcula ONTIME por cliente; solo DESPATCHED |
| `transform_orders_detail_for_analytics` | `df_orders_detail`, `df_order_namevalues?` | `DataFrame` | Pipeline completo ETL transform |
| `parse_outbound_datetime_columns` | `df` | `DataFrame` | Parse fechas sin shift UTC |
| `prepare_analytics_dataframe_for_outbound` | `df`, `normalize_dates?` | `DataFrame` | Re-normalización al leer desde PostgreSQL |

### Flujo y conexiones
- **Quién llama:** `mintsoft_orders_analytics_transform.py` (ETL), `load_analytics_dataframe` (API read)
- **Cuándo:** Insert analytics (ETL) y cada carga DataFrame (API)
- **Recibe:** Payload JSON de Mintsoft + namevalues
- **Entrega:** DataFrame con columnas KPI calculadas

---

## services/outbound_monthly_kpi_layers.py

### Propósito
Mantenimiento incremental de agregados mensuales outbound (archive + recent).

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `_boundary_day` | — | `int` | Día límite del mes (env `ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY`, default 5) |
| `_month_start` | `d: date` | `date` | Primer día del mes |
| `_previous_month` | `month_start` | `date` | Mes anterior |
| `months_to_refresh_recent` | `run_at?` | `list[date]` | Meses a recalcular en `recent` |
| `archive_cutoff_exclusive` | `run_at?` | `date` | Corte para congelar meses |
| `months_to_freeze` | `run_at?` | `list[date]` | Meses a mover a archive |
| `outbound_monthly_layers_exist` | `eng?` | `bool` | Verifica existencia de 4 tablas |
| `_freeze_month_to_archive` | `conn`, `month_start` | `int` | INSERT archive + DELETE recent |
| `_refresh_recent_month` | `conn`, `month_start` | `int` | DELETE + INSERT recent |
| `_backfill_missing_archive_months` | `conn`, `cutoff` | `list[date]` | Rellena huecos en archive |
| `refresh_outbound_monthly_layers` | `eng?`, `verbose?` | `dict` | Orquestador principal post-ETL |

---

## services/out_analysis.py (funciones Outbound)

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `calculate_despatched_ontime_summary` | `df`, columnas configurables | `dict` | Total orders, on-time %, lines, quantity, cutoff |
| `_normalize_compliance_series` | `series` | `Series` | Uppercase/strip compliance |
| `_despatched_orders_subset` | `df`, status_column | `DataFrame` | Filtra DESPATCHED |
| `_late_orders_at_order_level` | `despatched_df`, order_column, compliance_column | `DataFrame` | Pedidos LATE a nivel orden |
| `build_late_ontime_orders_table` | `df` | `DataFrame` | Tabla pedidos late on-time |
| `build_late_cutoff_orders_table` | `df` | `DataFrame` | Tabla pedidos late cutoff |
| `calculate_outbound_process_time_summary` | `df`, columnas tiempo | `dict` | Avg/median por etapa (1 fila/orden) |
| `_get_despatched_compliant_orders` | `df`, ... | `DataFrame` | Subset despatched con ontime válido |
| `build_monthly_despatched_ontime_bar_chart` | `df`, ... | `go.Figure` | Plotly (legacy, no usado en API) |
| `build_outbound_volume_trend_charts` | `df`, ... | `tuple` | Plotly volume (legacy) |
| `build_outbound_weekday_charts` | `df`, ... | `tuple` | Plotly weekday (legacy) |
| `build_top10_*` | `df`, ... | `go.Figure` | Plotly rankings (legacy) |
| `build_despatched_channel_share_pie` | `df`, ... | `go.Figure` | Plotly pie (legacy) |

> **Nota:** Las funciones Plotly en `out_analysis.py` son legacy. La API Next.js consume equivalentes en `kpi_chart_data.py`.

---

## services/outbound_summary_deltas.py

### Propósito
Calcular variación porcentual periodo-a-periodo para tarjetas KPI outbound **en tiempo de lectura** (sin cambios ETL).

### Funciones

| Función | Descripción |
|---------|-------------|
| `resolve_comparison_context` | Resuelve periodo anterior y label según filtros activos |
| `build_summary_deltas` | Compara dos dicts summary → `summaryDeltas` por métrica |
| `build_outbound_summary_deltas` | Orquestador usado por `build_outbound_summary` |

### Reglas de periodo comparativo (Option A)

| Filtros | Label (inglés) | Periodo comparado |
|---------|----------------|-------------------|
| `month` ≠ All | `vs. prior month` | Mes calendario anterior |
| `period` ≠ All, `month` = All | `vs. prior quarter` | Trimestre anterior |
| `year` ≠ All, resto All | `vs. prior year` | Año anterior |
| Todo All | `vs. prior month` | Último mes con datos vs mes anterior (valor tarjeta = histórico completo) |

### Semántica delta

- Umbral flat: `|pctChange| < 1.0` → `direction: flat`, `sentiment: neutral`
- Métricas invertidas (`late_pct`, `cutoff_late_pct`): subida = `sentiment: negative`
- Respuesta incluida en SSE `summary` como `summaryDeltas`; **no** calcular en React

---

## services/kpi_chart_data.py (funciones Outbound)

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `outbound_monthly_despatched_series` | `df`, client_filter, year_filter | `list[dict]` | Serie mensual; prefiere capas/MV SQL |
| `outbound_volume_series` | `df` | `{units, orders, lines}` | Tendencias volumen por mes |
| `outbound_volume_pallets_series` | `df_daily`, `df_monthly?` | `{monthly, daily}` | Pallets (`NUMBEROFPARCELS`) por orden; solo BENECASA |
| `outbound_channel_pie` | `df` | `list[dict]` | Distribución por canal |
| `outbound_weekday_series` | `df` | `{created, despatched}` | Pedidos por día semana |
| `outbound_top10_pos` | `df` | `list[dict]` | Top 10 COMPANYNAME |
| `outbound_top10_clients_landers` | `df` | `list[dict]` | Top 10 FIRSTNAME (LANDERS) |

---

## services/kpi_mv.py (funciones Outbound)

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `refresh_kpi_materialized_views` | `eng?`, `outbound_verbose?` | `None` | Refresca layers; fallback MV legacy |
| `fetch_outbound_monthly_despatch_mv` | `client`, `year`, `eng?` | `list[dict] \| None` | Query capas union o MV |

---

## services/etl/sync_mintsoft_orders.py

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `run_sync` | `triggered_by?` | `int` | ETL completo: API → list → analytics → layers → warm cache; imprime **desglose tiempos** por fase |
| `upsert_order_detail_rows` | `df_detail` | `int` | Upsert chunks a `mintsoft_orders_list` |
| `upsert_order_namevalue_rows` | `df_namevalues` | `int` | Upsert namevalues |
| `_execute_upsert_chunks` | `conn`, rows, sql | — | Batches con reintentos |
| `_detail_row_to_params` | row, lookup | `dict` | Mapeo fila → parámetros SQL |

---

## services/etl/sync_mintsoft_orders_download_validation.py

### Propósito
ETL **auxiliar de diagnóstico**. Descarga pedidos de la misma API que `sync_mintsoft_orders` y los guarda en una tabla plana tipada para inspección SQL, **sin** pipeline de transformación ni escritura en `mintsoft_orders_analytics`.

### Responsabilidad
Permitir verificar qué trae la API (paginación, fechas, estados, clientes) cuando hay discrepancias entre Mintsoft y el dashboard Outbound.

### Dependencias
- Importa: `services/api/orders_list.py` (misma extracción que ETL principal)
- Importa: `mintsoft_client_shortname_lookup` (resolución de shortname)
- Dependen de él: `scripts/sync_mintsoft_orders_download_validation.py` (CLI), tests unitarios

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `run_sync` | `triggered_by?` | `int` | Orquestador: API → TRUNCATE + INSERT snapshot; **desglose tiempos** al finalizar |
| `insert_validation_rows` | `params_list`, `eng?`, chunk opts | `int` | Reemplaza tabla; TRUNCATE en mismo tx que primer chunk |
| `build_validation_params` | `detail_rows`, `validation_run_id`, lookup | `list[dict]` | Convierte filas API a parámetros INSERT |
| `detail_row_to_validation_params` | `row`, `validation_run_id`, lookup | `dict \| None` | Mapeo columna a columna; requiere `_API_PAGE` |
| `summarize_rows_by_page` | `params` | `dict[int,int]` | Conteo filas por `api_page` |
| `PartialValidationInsertError` | — | Exception | Fallo a mitad de insert; expone `rows_committed` |

### Flujo y conexiones
- **Quién llama:** CLI manual o `python -m services.etl.sync_mintsoft_orders_download_validation`
- **A quién llama:** Mintsoft API vía `fetch_orders_for_client_ids`, PostgreSQL `mintsoft_orders_download_validation`
- **Cuándo:** Manual, ante investigación de datos; **no** forma parte del cron productivo del dashboard
- **Recibe:** Mismas env vars de ventana/clientes que ETL principal (`ETL_ORDERS_DATE_RANGE`, etc.)
- **Entrega:** Snapshot reemplazado por corrida (`validation_run_id` único)

---

## services/etl/mintsoft_orders_analytics_transform.py

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `refresh_mintsoft_orders_analytics` | `engine`, flags | `int` | Insert filas nuevas según refresh mode |
| `load_analytics_dataframe` | `engine?` | `DataFrame` | SELECT completo + merge analytics_row JSONB |
| `get_analytics_refresh_token` | `engine?` | `str` | `MAX(refreshed_at)|COUNT(*)` para invalidación caché |
| `get_analytics_client_options` | `engine?` | `list[str]` | DISTINCT client_shortname |
| `despatch_window_start_utc` | days_back? | `datetime` | Inicio ventana despatch_recent |
| `_resolve_refresh_mode` | — | `RefreshMode` | Lee env `ETL_ORDERS_ANALYTICS_REFRESH_MODE` |
| `_insert_new_records` | `engine`, records | `int` | INSERT ON CONFLICT DO NOTHING |
| `backfill_numberofparcels_from_list` | `engine` | `int` | Copia `NUMBEROFPARCELS` de list → analytics_row (histórico) |

---

## services/constants/outbound_constants.py

### Propósito
Constantes compartidas: reglas ontime, feriados US, remap canales LANDERS, columnas a eliminar.

### Contenido clave (no funciones)
- `ONTIME_RULES_BY_CLIENT`, `DEFAULT_ONTIME_RULE`
- `US_HOLIDAYS` (2026–2030)
- `LANDERS_CHANNEL_REMAP`
- `HISTORICAL_DATE_COLUMN = "DESPATCHDATE"`
- `NAMEVALUE_TARGET_NAMES`, `COLUMNS_DELETE_API`, `DATETIME_COLUMNS_API`

---

## api/app/routers/kpi.py (handlers Outbound)

| Handler | Ruta | Método |
|---------|------|--------|
| `outbound_meta` | `/outbound/meta` | GET |
| `outbound_summary` | `/outbound/summary` | GET |
| `outbound_charts` | `/outbound/charts` | GET |
| `outbound_tables` | `/outbound/tables` | GET |
| `outbound_tables_meta` | `/outbound/tables/meta` | GET |
| `outbound_dashboard` | `/outbound/dashboard` | GET |
| `outbound_detail` | `/outbound/detail` | GET |
| `outbound_stream` | `/outbound/stream` | GET (SSE) |
| `outbound_snapshot_stream` | `/outbound/snapshot/stream` | GET (SSE) |
| `invalidate_kpi_cache` | `/cache/invalidate?dataset=outbound` | POST |

---

## Componentes compartidos reutilizados (resumen)

| Archivo | Rol en Outbound |
|---------|-----------------|
| `KpiFiltersPanel.tsx` | Year, Month, Period, Client + Refresh |
| `KpiCard.tsx` | Tarjetas métricas con acentos, deltas % e iconos de tendencia |
| `KpiSectionTitle.tsx` | Título amarillo de sección + Updated / Refresh |
| `ChartCard.tsx` | Wrapper chart + empty state + PNG export |
| `LazyEChart.tsx` | Render ECharts con skeleton |
| `LazyLateTable.tsx` | Tabla colapsable server-paginated |
| `LazyDetailTable.tsx` | Detalle colapsable server-paginated |
| `data_cache.py` | TTL 300s DataFrame keyed by refresh token |
| `response_cache.py` | TTL 300s JSON en Redis o memoria |
| `warm_cache.py` | Precalienta outbound post-ETL |
| `filters.py` | `apply_analysis_filters` por year/month/period/client |

---

# 7. Flujo completo del ETL

## Extracción

### Origen
- **API:** Mintsoft `GET /api/Order/List`
- **Cliente:** `services/api/orders_list.py`
- **Parámetros típicos:** `IncludeOrderItems=True`, `SinceDespatchDate` / `ToDespatchDate`, paginación por cliente

### Configuración de ventana temporal

| Variable de entorno | Default | Efecto |
|---------------------|---------|--------|
| `ETL_ORDERS_DATE_RANGE` | `yesterday_today` | Ayer 00:00 UTC → ahora |
| `ETL_ORDERS_DATE_RANGE=months` | — | Últimos N meses (`ETL_ORDERS_MONTHS_BACK`, default 3) |
| `ETL_ORDERS_DATE_RANGE=none` | — | Sin filtro de fecha (historial completo) |

### Tablas destino (extracción)

| Tabla | Operación | Descripción |
|-------|-----------|-------------|
| `mintsoft_orders_list` | UPSERT | Una fila por línea de pedido (PK: client_id, order_id, order_item_id) |
| `mintsoft_orders_namevalues_list` | UPSERT | Metadatos por pedido (PK: client_id, order_id) |

### Consultas clave
- Clientes activos desde `mintsoft_client` WHERE `active='Y'`
- Override opcional: `ETL_ORDERS_CLIENT_IDS`, `ETL_ORDERS_USE_OUTBOUND_CLIENTS`

---

## Transformación

### Etapa 1: Selección de candidatos (`mintsoft_orders_analytics_transform.py`)

Modo controlado por `ETL_ORDERS_ANALYTICS_REFRESH_MODE`:

| Modo | Candidatas |
|------|------------|
| `despatched_recent` (default) | DESPATCHED con `despatch_date >= hoy UTC - N días` (default 5), no presentes en analytics |
| `open` | No terminales (≠ DESPATCHED, CANCELLED), no en analytics |
| `all` | Todo el list no presente en analytics |

Filtros SQL adicionales:
- Excluye filas sin `client_shortname` resoluble
- Excluye PKs ya existentes en analytics (`NOT EXISTS`)

### Etapa 2: Pipeline de negocio (`outbound_orders_pipeline.py`)

Secuencia de transformación:

1. Eliminar columnas innecesarias (`COLUMNS_DELETE_API`). **Se conserva `NUMBEROFPARCELS`** en `analytics_row` (cabecera de orden, repetido por línea). Filas históricas se rellenan desde `mintsoft_orders_list.row_payload` (`scripts/070_mintsoft_orders_analytics_numberofparcels.sql` y backfill en el refresh).
2. Join namevalues (PickingStartTime, PickingFinishTime, etc.)
3. Mapear `ORDERSTATUSID` → `ORDER_STATUS_NAME`
4. Renombrar CHANNEL → CHANNEL_NAME
5. Remap canales LANDERS
6. Convertir datetimes API a formato MDY
7. Calcular `START_REFERENCE_DATE` = ORDERDATE
8. Calcular duraciones en **días/horas hábiles** (excluye fines de semana + `US_HOLIDAYS`):
   - PROCESSCOMPLETE: ORDERDATE → DESPATCHDATE
   - TIMESTARTPICKING: ORDERDATE → PICKINGSTARTTIME
   - TOTALTIMEPICKING: PICKINGSTARTTIME → PICKINGFINISHTIME_EFFECTIVE
   - TIMECREATIONUNTILPACKED: ORDERDATE → PICKINGFINISHTIME_EFFECTIVE
   - TIMESTAGE: PICKINGFINISHTIME_EFFECTIVE → DESPATCHDATE
9. `PICKINGFINISHTIME_EFFECTIVE` = PICKINGFINISHTIME; fallback DESPATCHDATE
10. Calcular `CUTOFFTIMECOMPLIANCE` (regla 11:00–18:00)
11. Aplicar reglas ONTIME por cliente
12. Generar `OBSERVATION` por fechas faltantes
13. Validaciones FIRSTNAME/COMPANYNAME (LANDERS/AMAZON)

### Etapa 3: Capas mensuales (`outbound_monthly_kpi_layers.py`)

**Motivo:** Evitar `REFRESH MATERIALIZED VIEW` completo en cada ETL; solo recalcular meses recientes.

| Regla de boundary (`ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY=5`) | Comportamiento |
|-------------------------------------------------------------|----------------|
| Días 1–5 del mes | `recent` = mes anterior + mes actual |
| Día 6 en adelante | `recent` = solo mes actual; mes anterior → `archive` |

Agregaciones desde `mintsoft_orders_analytics`:
- **KPI:** despatched_orders (DISTINCT order_number DESPATCHED), despatched_units (SUM item_quantity)
- **Ontime:** total/on_time/late orders por mes

### Materialized Views (legacy fallback)

Definidas en `scripts/045_kpi_analytics_perf.sql`:
- `mv_outbound_monthly_kpi` — volumen despachado
- `mv_outbound_monthly_ontime` — cumplimiento mensual

**Se usan solo si las tablas `051` no existen.**

---

## Carga

### Tablas actualizadas

| Tabla | Política | Consumidor posterior |
|-------|----------|----------------------|
| `mintsoft_orders_list` | UPSERT | ETL analytics |
| `mintsoft_orders_namevalues_list` | UPSERT | ETL analytics |
| `mintsoft_orders_analytics` | INSERT only (`ON CONFLICT DO NOTHING`) | API Outbound |
| `outbound_monthly_kpi_archive` | INSERT frozen (`ON CONFLICT DO NOTHING`) | Gráfico mensual vía SQL |
| `outbound_monthly_kpi_recent` | DELETE + INSERT por mes | Gráfico mensual vía SQL |
| `outbound_monthly_ontime_archive` | INSERT frozen | Gráfico mensual on-time |
| `outbound_monthly_ontime_recent` | DELETE + INSERT | Gráfico mensual on-time |
| `dashboard_snapshot` | UPSERT JSONB (opcional) | `/outbound/snapshot/stream` |

### Post-ETL automático
Tras `run_sync()` de orders:
1. `refresh_kpi_materialized_views(outbound_verbose=True)`
2. El scheduler lanza `sync_outbound_dashboard_snapshots` a **:05 UTC** (06:05 Colombia) **solo si ya hubo un orders OK ese día** (JSON All + BENECASA / LANDERS / SALONIN). No se encadena al proceso de orders (OOM del contenedor 1G). Ya no hay `warm_kpi_caches(["outbound"])` en cada hora.

### Herramienta de verificación (paralela al ETL productivo)

El ETL principal **no** alimenta el dashboard directamente desde la API en tiempo real: persiste, transforma y agrega. Cuando hay que **comprobar qué datos está devolviendo Mintsoft** antes o aparte del pipeline productivo, existe un ETL auxiliar documentado en la [sección 15](#15-verificación-etl-y-herramientas-de-diagnóstico):

- **`sync_mintsoft_orders_download_validation`** — snapshot plano en `mintsoft_orders_download_validation`
- **`sync_mintsoft_orders_yesterday_test`** — consulta API y resume en consola, sin escribir en BD

> **Importante:** La tabla de validación y el dashboard Outbound **no están conectados**. La validación es solo para diagnóstico operativo.

---

# 8. Reglas de negocio

## Cumplimiento On Time (ONTIME)

| Condición | Resultado | Motivo |
|-----------|-----------|--------|
| `ORDER_STATUS_NAME ≠ DESPATCHED` | `ONTIME = null` | Solo pedidos despachados tienen cumplimiento |
| Cliente **LANDERS** con `REQUIREDDESPATCHDATE` | On Time si eval < required, o mismo día con hora < 18:00 | SLA contractual con fecha requerida y cutoff 18:00 |
| Cliente **LANDERS** sin `REQUIREDDESPATCHDATE` | On Time si hora eval < 18:00 | Regla cutoff horaria |
| Cliente **BENECASA** | On Time si `TIMECREATIONUNTILPACKED_DAYS ≤ 2` | Máximo 2 días hábiles hasta fin picking |
| **Resto de clientes** (default) | On Time si `TIMECREATIONUNTILPACKED_DAYS ≤ 2` | SLA estándar 2 días hábiles |
| Evaluación LANDERS usa | `PICKINGFINISHTIME_EFFECTIVE` | Momento efectivo de fin de preparación |

## Cutoff Time Compliance (LANDERS)

| Condición | Resultado |
|-----------|-----------|
| ORDERDATE entre 11:00 y 18:00 **Y** mismo día calendario que REQUIREDDESPATCHDATE | **Late** |
| Cualquier otro caso con ORDERDATE válido | **On Time** |
| Sin ORDERDATE válido | Sin valor |

**Motivo:** Penalizar pedidos de última hora que debían despacharse el mismo día.

## Picking Finish Fallback

| Condición | Acción |
|-----------|--------|
| `PICKINGFINISHTIME` ausente pero `DESPATCHDATE` presente | Usar DESPATCHDATE como `PICKINGFINISHTIME_EFFECTIVE` |
| — | Registrar observación en campo `OBSERVATION` |

## Remap de canales (LANDERS)

| Canal origen | Canal destino |
|--------------|---------------|
| API | Distribuidores USA |
| MANUAL INPUT | Distribuidores USA |

**Motivo:** Unificar canales equivalentes para reporting.

## Días hábiles

- Excluye sábados, domingos y feriados federales US (`US_HOLIDAYS`, 2026–2030)
- Aplica a todas las métricas de tiempo de proceso

## Filtros de dashboard

| Filtro | Columna base | Comportamiento |
|--------|--------------|----------------|
| Year | `DESPATCHDATE` | Filtra por año de despacho. **Default Outbound: año actual** (`defaultOutboundKpiFilters`) |
| Month | `DESPATCHDATE` | Filtra por mes. **Default Outbound: mes actual** (nombre en inglés, ej. `August`) |
| Period | `DESPATCHDATE` | Rangos predefinidos (Q1, etc.). Default `All` (no se muestra en la barra actual) |
| Client | `CLIENTSHORTNAME` | Usuario cliente forzado a su shortname |

Inbound sigue con Year/Month = `All`. El vacío de un gráfico puede usar “Reset filters” para ampliar a All/All.

## Volumen de pallets (BENECASA)

| Regla | Detalle |
|-------|---------|
| Campo | `NUMBEROFPARCELS` (cabecera de orden Mintsoft) |
| Persistencia | `mintsoft_orders_list.row_payload` siempre; `mintsoft_orders_analytics.analytics_row` (ya no se borra en `COLUMNS_DELETE_API`) |
| Grain | Analytics es por **línea**. Para no duplicar: `MAX(NUMBEROFPARCELS)` por `ORDERNUMBER`, luego `SUM` por día o mes |
| Pedidos incluidos | DESPATCHED con ONTIME On Time o Late (misma base que Volume Trends) |
| UI | Tab **Volume Pallets** solo si `client === BENECASA` |

## Agregación mensual (capas/MV)

| Regla | Detalle |
|-------|---------|
| Bucket mensual | `date_trunc('month', despatch_date AT TIME ZONE 'UTC')` |
| Requiere | `despatch_date IS NOT NULL` |
| Ontime counts | Solo `order_status_name = 'DESPATCHED'` |
| Match ontime | Case-insensitive `'ON TIME'` / `'LATE'` |

## Autorización

| Tipo usuario | Acceso client filter |
|--------------|---------------------|
| Client user | Forzado a su `clientShortname` |
| Company user | Puede seleccionar All o cualquier cliente |

## Visibilidad UI condicional (LANDERS)

| Elemento | Condición |
|----------|-----------|
| KPIs Cutoff On Time / Late | `client === 'LANDERS'` |
| Tabla Late Cutoff Orders | LANDERS + totalRows > 0 |
| Top 10 Clients | LANDERS + tab rankings **Top 10** |

---

# 9. Flujos del proceso

## Flujo general

El usuario abre Outbound, el sistema carga progresivamente KPIs y gráficos desde PostgreSQL (datos previamente sincronizados de Mintsoft), aplicando filtros y reglas de negocio en el backend.

```mermaid
flowchart LR
    A[Usuario abre Outbound] --> B[Filtros + SSE stream]
    B --> C[KPI Cards visibles]
    C --> D[Gráficos cargan]
    D --> E[Tablas lazy bajo demanda]
```

1. Usuario navega a `/platform/customer-kpi/outbound`
2. Se aplican filtros default (cliente del usuario)
3. SSE entrega summary → charts → tables_meta
4. Usuario explora gráficos por tabs y expande tablas

---

## Flujo del ETL

```mermaid
sequenceDiagram
    participant Cron as Scheduler/Manual
    participant ETL as sync_mintsoft_orders
    participant API as Mintsoft API
    participant DB as PostgreSQL
    participant Layers as outbound_monthly_kpi_layers

    Cron->>ETL: run_sync()
    ETL->>DB: ensure_mintsoft_orders_schema()
    ETL->>API: fetch_orders per client
    API-->>ETL: orders + items + namevalues
    ETL->>DB: UPSERT mintsoft_orders_list
    ETL->>DB: UPSERT namevalues
    ETL->>DB: refresh_mintsoft_orders_analytics()
    Note over ETL,DB: transform_orders_detail_for_analytics
    ETL->>Layers: refresh_outbound_monthly_layers()
    Note over ETL: primer orders OK del día → snapshots Outbound a :05 UTC (subprocess)
```

1. Resolver clientes activos y ventana de fechas
2. Paginar API Mintsoft por cliente
3. Construir DataFrames detail + namevalues
4. Upsert en chunks de 250 filas con reintentos
5. Backfill `client_short_name` desde catálogo
6. Seleccionar filas candidatas según refresh mode
7. Transformar con pipeline outbound
8. INSERT en analytics (solo nuevas PKs)
9. Congelar/refrescar capas mensuales
10. Precalentar caché API

---

## Flujo Backend

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant RT as kpi.py router
    participant SVC as outbound_service
    participant DC as data_cache
    participant RC as response_cache
    participant AN as out_analysis

    FE->>RT: GET /outbound/stream?filters
    RT->>SVC: build_outbound_summary()
    SVC->>RC: with_response_cache?
    RC->>SVC: miss → _build()
    SVC->>DC: get_cached_analytics("outbound")
    DC->>DB: load_analytics_dataframe()
    SVC->>AN: calculate_despatched_ontime_summary()
    RT-->>FE: SSE event: summary
    RT->>SVC: build_outbound_charts()
    RT-->>FE: SSE event: charts
    RT->>SVC: build_outbound_tables_meta()
    RT-->>FE: SSE event: tables_meta
    RT-->>FE: SSE event: done
```

1. Autenticar JWT (`require_auth_context`)
2. Parsear filtros Query → `KpiFilterParams`
3. Enforce client según rol usuario
4. Cargar DataFrame (caché in-memory TTL 300s)
5. Aplicar filtros pandas (`apply_analysis_filters`)
6. Calcular sección solicitada
7. Cachear JSON en Redis/memoria
8. Retornar DTO serializable

---

## Flujo Frontend

```mermaid
sequenceDiagram
    participant User as Usuario
    participant Dash as OutboundDashboard
    participant Hook as useKpiProgressiveDashboard
    participant TQ as TanStack Query
    participant SSE as fetchKpiStream

    User->>Dash: Cambia filtro Year
    Dash->>Hook: handleFilterChange()
    Note over Hook: debounce 450ms
    Hook->>TQ: invalidate queryKey
    TQ->>SSE: GET /outbound/stream
    SSE-->>Hook: event summary (partial)
    Hook-->>Dash: data.summary visible
    SSE-->>Hook: event charts
    Hook-->>Dash: charts render (tabs)
    SSE-->>Hook: event tables_meta
    SSE-->>Hook: event done
    User->>Dash: Expande Late Orders table
    Dash->>API: GET /outbound/tables?page=1
```

1. Auth context provee token y clientShortname
2. Filtros debounced actualizan `appliedFilters`
3. TanStack Query ejecuta `fetchKpiStream`
4. Cada evento SSE actualiza cache parcial (SWR — datos previos visibles)
5. `KpiRefreshIndicator` muestra fase actual
6. Charts montados solo en tab activo (max 1–2 visibles)
7. Tablas cargan páginas de 100 filas al expandir

---

## Flujo Base de Datos

```mermaid
flowchart TD
    A[mintsoft_orders_list<br/>raw JSONB + columnas] --> B{PK en analytics?}
    B -->|No| C[transform pipeline]
    B -->|Sí| Z[Skip]
    C --> D[mintsoft_orders_analytics<br/>INSERT only]
    D --> E{ETL post-step}
    E --> F[outbound_monthly_ontime_recent]
    E --> G[outbound_monthly_ontime_archive]
    D --> H[API: SELECT * ORDER BY keys]
    F --> I[kpi_mv fetch SQL]
    G --> I
    I --> J[monthlyDespatched chart data]
```

1. List table acumula historial vía upsert
2. Analytics table crece solo con INSERT
3. Layers agregan por (client, month_start)
4. API lee analytics completo a pandas (filtrado en memoria)
5. Chart mensual preferentemente lee layers/MV (SQL directo)

---

## Flujo completo de extremo a extremo

```mermaid
flowchart TB
    subgraph T0["T0: Origen"]
        M[Pedido creado en Mintsoft]
    end
    subgraph T1["T1: ETL periódico"]
        E[sync_mintsoft_orders]
    end
    subgraph T2["T2: Almacenamiento"]
        L[mintsoft_orders_list]
        A[mintsoft_orders_analytics]
        Y[outbound_monthly layers]
    end
    subgraph T3["T3: API"]
        P[outbound_service + caches]
    end
    subgraph T4["T4: UI"]
        U[Usuario ve KPI On Time 94.2%]
    end

    M --> E
    E --> L
    L --> A
    A --> Y
    A --> P
    Y --> P
    P --> U
```

1. **Nace el dato:** Operador crea/despacha pedido en Mintsoft WMS
2. **Extracción:** ETL trae pedidos en ventana configurada
3. **Persistencia raw:** Upsert en list preserva payload JSONB
4. **Transformación:** Pipeline calcula ontime, tiempos, cutoff
5. **Persistencia analítica:** INSERT en analytics (inmutable por PK)
6. **Pre-agregación:** Capas mensuales actualizadas
7. **Servicio API:** DataFrame cacheado + filtros + agregaciones
8. **Streaming:** SSE entrega summary primero
9. **Render:** Tarjetas, gráficos ECharts, tablas lazy
10. **Acción usuario:** Filtra, exporta CSV, refresca zona

---

# 10. Documentación de APIs

Base URL: `/api/kpi`  
Autenticación: Bearer JWT (`require_auth_context`) en todos los endpoints.

Parámetros de filtro comunes (Query):

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `year` | `All` | Año de despacho |
| `month` | `All` | Mes (nombre o número según backend) |
| `period` | `All` | Periodo predefinido |
| `client` | `All` | Client shortname |

---

## GET /api/kpi/outbound/meta

| Campo | Valor |
|-------|-------|
| **Método** | GET |
| **Ruta** | `/api/kpi/outbound/meta` |
| **Descripción** | Metadatos: clientes disponibles, refresh token |
| **Parámetros** | Ninguno |
| **Respuesta** | `{ refreshToken, clients[], canSelectDataSource, defaultDataSource }` |
| **Errores** | 401 Unauthorized |

**Nota:** El frontend obtiene meta embebido en el evento SSE `summary`; este endpoint existe pero no se llama directamente desde la UI migrada.

---

## GET /api/kpi/outbound/summary

| Campo | Valor |
|-------|-------|
| **Método** | GET |
| **Descripción** | KPIs de cumplimiento, líneas, cantidad, process metrics, help panels, **summaryDeltas** |
| **Parámetros** | year, month, period, client |
| **Respuesta** | Ver ejemplo abajo |
| **Errores** | 401; `{ empty: true, message }` si analytics vacío |

**Ejemplo Request:**
```
GET /api/kpi/outbound/summary?year=2026&month=All&period=All&client=LANDERS
Authorization: Bearer <token>
```

**Ejemplo Response (fragmento):**
```json
{
  "empty": false,
  "summary": {
    "total_orders": 1250,
    "on_time_orders": 1180,
    "late_orders": 70,
    "on_time_pct": 94.4,
    "late_pct": 5.6,
    "cutoff_on_time_orders": 1200,
    "cutoff_late_orders": 50,
    "total_lines": 3400,
    "avg_lines_per_order": 2.72,
    "total_quantity": 8500,
    "avg_quantity_per_order": 6.8
  },
  "summaryDeltas": {
    "total_orders": {
      "pctChange": 8.4,
      "direction": "up",
      "sentiment": "positive",
      "comparisonLabel": "vs. prior month",
      "priorValue": 191,
      "valueKind": "count",
      "unit": "orders"
    },
    "on_time_pct": {
      "pctChange": -0.5,
      "direction": "flat",
      "sentiment": "neutral",
      "comparisonLabel": "vs. prior month"
    }
  },
  "processMetrics": {
    "time_start_operation": { "avg_days": 0.5, "avg_hours": 4.2, "median_days": 0.3, "median_hours": 2.8 },
    "time_picking": { "avg_days": 0.2, "avg_hours": 1.5, "median_days": 0.1, "median_hours": 0.9 }
  },
  "detailTableMeta": { "totalRows": 3400 }
}
```

---

## GET /api/kpi/outbound/charts

| Campo | Valor |
|-------|-------|
| **Descripción** | Datos para todos los gráficos outbound |
| **Respuesta** | `{ monthlyDespatched[], volumeTrends{}, volumePallets{}, channelPie[], weekday{}, top10Clients[] }` |

`volumePallets` solo tiene series cuando el filtro de cliente es **BENECASA**; en el resto de clientes llega `{ monthly: [], daily: [] }`.

```json
{
  "volumePallets": {
    "daily": [{ "label": "02 Aug", "value": 48, "highlight": false }],
    "monthly": [{ "label": "Aug 2026", "value": 1200, "highlight": true }]
  }
}
```

---

## GET /api/kpi/outbound/tables/meta

| Campo | Valor |
|-------|-------|
| **Descripción** | Conteos de filas para tablas lazy |
| **Respuesta** | `{ lateOnTimeMeta: { totalRows }, lateCutoffMeta: { totalRows } }` |

---

## GET /api/kpi/outbound/tables

| Campo | Valor |
|-------|-------|
| **Parámetros adicionales** | `table=late_ontime|late_cutoff`, `page`, `pageSize` (1–200, default 100) |
| **Respuesta** | `{ table, rows[], totalRows, page, pageSize, totalPages }` |

---

## GET /api/kpi/outbound/detail

| Campo | Valor |
|-------|-------|
| **Descripción** | Detalle completo de órdenes filtradas, paginado |
| **Parámetros adicionales** | `page`, `pageSize` |
| **Caché** | **No** usa `with_response_cache` |
| **Respuesta** | `{ rows[], totalRows, page, pageSize, totalPages }` |

---

## GET /api/kpi/outbound/stream

| Campo | Valor |
|-------|-------|
| **Método** | GET (SSE) |
| **Content-Type** | `text/event-stream` |
| **Eventos** | `summary` → `charts` → `tables_meta` → `done` |
| **Descripción** | Carga progresiva principal del dashboard |

**Ejemplo evento SSE:**
```
event: summary
data: {"empty":false,"summary":{...},"processMetrics":{...}}

event: charts
data: {"monthlyDespatched":[...],"volumeTrends":{...},"volumePallets":{...}}

event: done
data: {"ok":true}
```

---

## GET /api/kpi/outbound/snapshot/stream

El dashboard Outbound lee JSON precalculado en `dashboard_snapshot` (mismo patrón que Finances). El job `outbound_dashboard_snapshots` arma **una vez al día** a las **06:05 Colombia** (tras el primer `mintsoft_orders` OK) las vistas del año+mes Colombia para **All, BENECASA, LANDERS y SALONIN**. `/outbound/stream` usa el mismo camino: **All nunca se recalcula en el request** (evita OOM). Warehouse / Overview no usa este snapshot. La clave Redis y la de `dashboard_snapshot` llevan `KPI_PAYLOAD_VERSION` (`in-full-received-1`). Un despliegue con los estados de on-time, in-full y atraso deja de leer respuestas del formato anterior hasta el job de las 06:05.

Refresh relee el JSON; no invalida ni reconstruye pandas. Si aún no hay vista del día, el stream devuelve vacío con mensaje (no live All).

Activación frontend: Outbound usa snapshot por defecto (`NEXT_PUBLIC_KPI_API_MODE=snapshot`; `default` fuerza live, no usar en prod).

---

## GET /api/kpi/outbound/dashboard

Agregador legacy (summary + charts). **No consumido por el frontend Next.js migrado.**

---

## POST /api/kpi/cache/invalidate?dataset=outbound

| Campo | Valor |
|-------|-------|
| **Descripción** | Invalida caché DataFrame y caché JSON de respuestas |
| **Respuesta** | `{ "ok": true }` |
| **Uso frontend** | Botón Refresh en filtros |

---

# 11. Componentes visuales

El chrome vigente es Ledger ([page-ui.md](../platform/page-ui.md), [graphs-ui.md](../platform/graphs-ui.md), [tables-ui.md](../platform/tables-ui.md)). Títulos de sección: `KpiSectionTitle`. Gráficas: tema `qct-ledger` y `LEDGER_COLORS` (barras tinta, línea de cumplimiento `#B8860B`). Los hex `#FDD402` de este capítulo describen el tema anterior.

## Barra de filtros (`KpiFiltersBar`)

### Descripción visual
Selectores Year, Month, Period, Client; botón Refresh; indicador "Updated X ago".

### Objetivo
Acotar todos los KPIs, gráficos y tablas a un subconjunto temporal y de cliente.

### Endpoint Backend
Datos via SSE `summary.meta.clients`; refresh via `POST /cache/invalidate` + re-stream.

### Origen del dato
`get_analytics_client_options()` → `SELECT DISTINCT client_shortname FROM mintsoft_orders_analytics`

### Transformaciones
Default Outbound: año y mes **actuales** (`defaultOutboundKpiFilters`); cliente = `user.clientShortname`. Debounce 450ms antes de aplicar. Inbound sigue en Year/Month = All.

---

## KPI Cards: variación periodo anterior (`summaryDeltas`)

### Descripción visual
Cada tarjeta de **Orders Compliance** y **Orders Lines & Quantity** muestra debajo del valor:
- Porcentaje de variación con icono (↑ / ↓ / —)
- Texto en inglés del periodo comparativo (`comparisonLabel`)

### Títulos de sección (estándar QCT)

Patrón compartido con Inbound y Finances — documentado también en [`Inbound.md`](Inbound.md) § KpiSectionTitle.

| Componente | Cuándo | Estilo |
|------------|--------|--------|
| `KpiSectionTitle` | Secciones principales con refresh por zona (Orders Compliance, Analytics Charts, Budget Compliance, Monthly Accumulated YTD) | Amarillo `#FDD402`, uppercase, borde inferior `border-quick-yellow/20`, Updated + Refresh |
| `SectionTitle` | Subsecciones sin refresh (Orders Lines & Quantity, tablas auxiliares) | Mismo amarillo, sin acciones de refresh |

**Implementación:** `web/src/components/kpi/KpiSectionTitle.tsx`, `web/src/components/kpi/KpiCard.tsx` (`SectionTitle`).  
Estándar visual de tarjetas KPI: [cards-ui.md](../platform/cards-ui.md).

- **Orders Compliance** y **Analytics Charts** usan `KpiSectionTitle` con Updated / Refresh.
- **Orders Lines & Quantity** mantiene `SectionTitle` (sin refresh de zona).

### Colores de tarjeta

| Sección | Comportamiento |
|---------|----------------|
| Orders Compliance | `deltaDrivesAccent`: borde y valor según `sentiment`. `reserveSublabelSpace` en Total Orders para alinear variación con tarjetas que tienen sublabel. |
| Orders Lines & Quantity | `deltaDrivesAccent`: borde y valor según `sentiment`. |

Cada delta incluye `priorValue`, `valueKind` y `unit` (opcional) para mostrar texto `Prior: 191 orders` o `Prior: 94.3%` bajo el porcentaje de variación.

### Endpoint
Mismo `GET /api/kpi/outbound/summary` / SSE `summary` — sin request adicional.

### Cálculo backend
`build_outbound_summary` → `build_outbound_summary_deltas(df_raw, params, summary, calculate_summary)`  
Coste: +1 filtrado pandas + +1 `calculate_despatched_ontime_summary` en cache miss (mismo DataFrame cacheado).

### Anti-patrón
No calcular deltas en el frontend ni añadir jobs ETL solo para variación.

---

## KPI Card: Total Orders

### Descripción visual
Tarjeta amarilla con número entero grande.

### Objetivo
Total de pedidos DESPATCHED en el periodo filtrado.

### Endpoint Backend
`GET /api/kpi/outbound/summary` (SSE event `summary`)

### Origen del dato
`mintsoft_orders_analytics` → `calculate_despatched_ontime_summary()` → `total_orders`

### Transformaciones
`nunique(ORDERNUMBER)` WHERE status = DESPATCHED

### JSON recibido
```json
{ "summary": { "total_orders": 1250 } }
```

### Mapeo Frontend
`formatNumber(summary.total_orders)` → `KpiCard label="Total Orders"` + `delta={summaryDeltas.total_orders}`

---

## KPI Card: On Time / Late

### Descripción visual
Tarjeta verde (On Time) y roja (Late) con porcentaje y subtexto conteo.

### Endpoint Backend
`/api/kpi/outbound/summary`

### Origen del dato
Columna `ontime` en analytics (calculada en pipeline)

### Transformaciones
Porcentaje = `(on_time_orders / total_orders) * 100`, redondeo 1 decimal

### Mapeo Frontend
`formatPct(summary.on_time_pct)` + sublabel con conteos + `summaryDeltas` (`deltaDrivesAccent`)

---

## KPI Card: In Full

### Descripción visual
Misma familia que On Time / Late: porcentaje grande, sublabel `órdenes sin novedad / total`, delta vs mes anterior (`Prior: x%`, `vs. prior month`). Subir el % es positivo (verde).

### Objetivo
Porcentaje de órdenes DESPATCHED del periodo **sin novedad IN FULL Approved**: `(total_orders - órdenes con novedad APROVED) / total_orders`. El sublabel es `órdenes in full / total`. Subir el % es positivo (verde).

### Join
No se denormaliza `mintsoft_orders_analytics`. El indicador se calcula en el summary:

1. Líneas: `kpi_in_full_novedad` con status Approved / APROVED
2. Grano orden: `(UPPER(customer), ORDER sin sufijo Mintsoft)`
3. Join a `mintsoft_orders_analytics` por cliente + número de orden **normalizado**: se quita el sufijo `-SO-#####` / `-ST-#####` de `ORDERNUMBER` (ej. `26001743-SO-00011` = `26001743`)
4. Filtro de mes/año/cliente: el mismo de Outbound (`DESPATCHDATE` / `CLIENTSHORTNAME`) sobre las órdenes. Solo entran órdenes DESPATCHED del periodo.

### JSON
```json
{ "summary": { "in_full_orders": 12, "in_full_pct": 3.4, "total_orders": 350 } }
```

### Mapeo Frontend
`KpiCard label="In Full"` + `formatPct(in_full_pct)` + sublabel counts + `summaryDeltas.in_full_pct`

---

## KPI Cards: Cutoff On Time / Late (LANDERS)

### Condición de visibilidad
Solo cuando `appliedFilters.client === 'LANDERS'`

### Origen del dato
Columna `cutoff_time_compliance` / `CUTOFFTIMECOMPLIANCE`

---

## KPI Cards: Lines & Quantity (4 tarjetas)

### Objetivo
Volumen operativo: líneas totales, promedio líneas/orden, cantidad total, promedio cantidad/orden.

### Origen
Agregación sobre DESPATCHED en `calculate_despatched_ontime_summary`

### UI
`KpiCard` con `deltaDrivesAccent` — color de tarjeta según `summaryDeltas.*.sentiment` (verde / amarillo / rojo).

---

## Value Stream Map

### Descripción visual
4 pasos horizontales expandibles: Operation Start, Picking, Stage, Total Processing. Conectores verde (etapas 1–2) y rojo (etapa 3→4) con posición fija; al expandir una tarjeta el panel "How it is measured" se superpone (`absolute`) sin mover los conectores.

### Objetivo
Visualizar tiempos promedio y medianos (días/horas hábiles) por etapa.

### Endpoint Backend
`/api/kpi/outbound/summary` → `processMetrics`

### Origen del dato
Columnas `timestartpicking_days`, `totaltimepicking_days`, `timestage_days`, `processcomplete_days` (+ hours) en analytics

### Transformaciones
Una fila por ORDERNUMBER (dedup); avg/median sobre DESPATCHED

### JSON recibido
```json
{
  "processMetrics": {
    "time_start_operation": { "avg_days": 0.5, "avg_hours": 4.2, "median_days": 0.3, "median_hours": 2.8 },
    "time_picking": { "avg_days": 0.2, "avg_hours": 1.5, "median_days": 0.1, "median_hours": 0.9 },
    "time_stage": { "avg_days": 0.1, "avg_hours": 0.8, "median_days": 0.1, "median_hours": 0.5 },
    "time_process_complete": { "avg_days": 0.8, "avg_hours": 6.5, "median_days": 0.6, "median_hours": 4.2 }
  }
}
```

### Mapeo Frontend
`ValueStreamMap metrics={pm}` → cada step lee `metrics[step.key]`; toggle expande overlay; conectores `self-start mt-14`.

---

## Analytics Charts (tabs)

### Descripción
Sección con pestañas que montan un solo gráfico (o par) a la vez para rendimiento (`max 1–2 ECharts` activos). Volume Pallets solo aparece para BENECASA; Top 10 solo para LANDERS.

| Tab | Contenido |
|-----|-----------|
| **Monthly** | Combo barras + línea on-time % (sin trend line; labels negros en barras, blancos en línea) |
| **Channel & Volume** | Pie de pedidos por canal (leyenda izquierda; datalabels negros: cantidad + %) |
| **Volume Trends** | Barras mensuales con toggle Units / Orders / Lines |
| **Weekday** | Created y Despatched by weekday (grid 2 columnas) |
| **Volume Pallets** | Barras de pallets (`NUMBEROFPARCELS`) con toggle Daily / Monthly — **solo BENECASA** |
| **Top 10** | Rankings Clients (LANDERS) y Points of Sale |

Título de sección: `KpiSectionTitle` (amarillo) + Updated / Refresh por zona charts.

### Estado frontend
`chartSection` en `OutboundDashboard.tsx`: `monthly` \| `distribution` \| `volumeTrends` \| `weekday` \| `volumePallets` \| `rankings`

### Mapeo Frontend
`CHART_SECTIONS` → botones; solo el bloque del tab activo renderiza `ChartCard` + `LazyEChart`.  
Estándar visual: [graphs-ui.md](../platform/graphs-ui.md).

---

## Chart: Monthly Despatched Orders & On-Time %

### Descripción visual
Gráfico combo sin subtítulo en `ChartCard`: barras = total orders (datalabels negros en la base inferior); línea verde = on-time % con marcadores y borde verde, datalabels blancos encima de cada punto. **No** se renderiza la serie On Time % Trend (el backend puede seguir enviando `onTimePctTrend` en JSON).

### Endpoint Backend
`/api/kpi/outbound/charts` → `monthlyDespatched`

### Origen del dato
**Preferido:** `outbound_monthly_ontime_archive` UNION `outbound_monthly_ontime_recent`  
**Fallback:** `mv_outbound_monthly_ontime` o agregación pandas sobre DataFrame

### Transformaciones
Tendencia lineal (`onTimePctTrend`) calculada en backend vía regresión numpy; **no expuesta** en el gráfico Next.js (solo barras + línea on-time %).

### JSON recibido
```json
{
  "monthlyDespatched": [
    { "label": "Jan 2026", "totalOrders": 420, "onTimeOrders": 400, "lateOrders": 20, "onTimePct": 95.2, "onTimePctTrend": 94.8 }
  ]
}
```

### Mapeo Frontend
`monthlyDespatchedOption(data)` → ECharts combo; barras con labels negros `insideBottom`; línea onTimePct con labels blancos `top` y `borderColor` verde; sin serie trend.

---

## Chart: Despatched Orders by Channel (Pie)

### Descripción visual
Donut con leyenda vertical a la izquierda (no superpuesta al gráfico); serie desplazada al centro-derecha (`center: 62%`). Colores de segmentos: paleta ECharts por defecto (sin override). Datalabels negros dentro de cada segmento: cantidad de pedidos + porcentaje (sin nombre de canal; el nombre queda en leyenda).

### Endpoint
`/api/kpi/outbound/charts` → `channelPie`

### Origen
`mintsoft_orders_analytics.CHANNEL_NAME`, DESPATCHED, dedup por ORDERNUMBER

### Mapeo Frontend
`channelPieOption()` → pie ECharts; colores default; leyenda `left: 8`; labels negros `inside` con cantidad y %

---

## Chart: Outbound Volume Trends

### Descripción
Barras mensuales por métrica (Units / Orders / Lines). Tab dedicado **Volume Trends** (separado de Channel & Volume). Datalabels en la base inferior de cada barra; mes pico resaltado en rojo (`#EF4444`).

### Endpoint
`volumeTrends.units|orders|lines`

### Transformaciones
Agrupa por mes; `highlight: true` en mes pico (barra roja en frontend)

### Mapeo Frontend
Tab `volumeTrends` → botones cambian `volumeMetric` state → `volumeTrendOption(label, data)` con datalabels `insideBottom`

---

## Chart: Outbound Volume Pallets (BENECASA)

### Descripción visual
Barras verticales de pallets despachados. Mismo formato que Volume Trends: amarillo `#FDD402`, pico en rojo `#EF4444`, datalabels negros en la base (ocultos si hay más de 31 barras), export PNG. Toggle **DAILY** (default) / **MONTHLY** debajo del título, igual que UNITS/ORDERS/LINES.

El tab **Volume Pallets** está a la derecha de **Weekday** y **solo se renderiza** si `appliedFilters.client === "BENECASA"`.

### Endpoint Backend
`/api/kpi/outbound/charts` → `volumePallets.daily` | `volumePallets.monthly`

Orquestación: `build_outbound_charts` llama `outbound_volume_pallets_series(df_complete, df_volume)` solo si el cliente es BENECASA.

### Origen del dato

| Capa | Dónde está `NUMBEROFPARCELS` |
|------|------------------------------|
| API Mintsoft | Cabecera del pedido (`NumberOfParcels`) |
| `mintsoft_orders_list` | `row_payload->>'NUMBEROFPARCELS'` (JSONB; no hay columna SQL) |
| `mintsoft_orders_analytics` | `analytics_row->>'NUMBEROFPARCELS'` (se conserva; ya no está en `COLUMNS_DELETE_API`) |
| UI | DataFrame expandido por `load_analytics_dataframe` |

### Transformaciones

1. Filtrar DESPATCHED con ONTIME On Time/Late.
2. Una fila por orden: `MAX(NUMBEROFPARCELS)` por `ORDERNUMBER` (evita doble conteo por líneas).
3. **Daily:** agrupa por día de `DESPATCHDATE` (usa `df_complete` → respeta mes del filtro).
4. **Monthly:** agrupa por mes (usa `df_volume` → año completo, igual que Volume Trends).
5. `highlight: true` en el periodo de mayor volumen.

### Mapeo Frontend
`CHART_SECTIONS.volumePallets` → `palletGranularity` → `volumeTrendOption("Pallets", series, { yAxisName, rotateLabels })`

Archivos: `web/src/components/kpi/OutboundDashboard.tsx`, `web/src/types/kpi.ts`, `services/kpi_chart_data.py`, `api/app/services/kpi/outbound_service.py`

Tests: `tests/test_outbound_volume_pallets.py`

---

## Chart: Created / Despatched by Weekday

### Descripción visual
Barras por día Lun–Dom con datalabels en la base inferior; la barra de mayor valor se marca en rojo (`#EF4444`). Título únicamente en `ChartCard` (sin duplicar en ECharts).

### Endpoint
`weekday.created`, `weekday.despatched`

### Origen
ORDERDATE (todos) vs DESPATCHDATE (solo DESPATCHED)

### Mapeo Frontend
`weekdayBarOption(data)` → barras por día Lun–Dom; título solo en `ChartCard` (sin `title` ECharts); max orders en rojo; labels en base de barra

---

## Chart: Top 10 Clients (LANDERS)

### Descripción visual
Barras horizontales Orders + Items con datalabels dentro de cada barra; barra Orders de mayor valor en rojo. Título únicamente en `ChartCard`.

### Endpoint
`top10Clients` (vacío si client ≠ LANDERS)

### Origen
GROUP BY FIRSTNAME en DESPATCHED

---

## Chart: Top 10 Points of Sale

### Descripción visual
Misma convención que Top 10 Clients: datalabels en barras; mayor Orders en rojo. Título solo en `ChartCard` (evita doble título con ECharts).

### Endpoint
`top10Pos`

### Origen
GROUP BY COMPANYNAME en DESPATCHED

---

## Sección: REPORTS

Agrupa las tablas operativas del dashboard, colapsadas por defecto.

### Tablas
- **Late On-Time Orders** — `GET /api/kpi/outbound/tables?table=late_ontime`
- **Late Cutoff Orders** (LANDERS) — `table=late_cutoff`
- **Orders Detail** — `GET /api/kpi/outbound/detail`

### Mapeo Frontend
`KpiSectionTitle` REPORTS → `LazyLateTable` / `LazyDetailTable` → `KpiAgGridTablePanel`

---

## Tabla: Late On-Time Orders

### Endpoint
`GET /api/kpi/outbound/tables?table=late_ontime&page=&pageSize=`

### Origen
`build_late_ontime_orders_table()` — pedidos DESPATCHED con ONTIME = LATE

### Columnas
ORDERNUMBER, COMPANYNAME, CHANNEL_NAME, ORDERDATE, PICKINGFINISHTIME, REQUIREDDESPATCHDATE, DESPATCHDATE

### Mapeo Frontend
`LazyLateTable` → `KpiAgGridTablePanel` (AG Grid, fondo blanco, colapsada por defecto; mismo patrón que Priority Work)

---

## Tabla: Late Cutoff Orders (LANDERS)

### Endpoint
`table=late_cutoff`

### Origen
CUTOFFTIMECOMPLIANCE = LATE

---

## Sección: DETAIL IN FULL

### Layout
1. Filtros **MONTH** (el mismo de la barra principal; cambiarlo aquí o arriba actualiza toda la página), **TYPE / RESPONSIBLE / STATUS**. **Approved, Denied y Pending** siempre están disponibles aunque el mes actual no tenga esos status, para que Monthly muestre el histórico.
2. Una fila de altura estable: tarjetas **Faltantes** y **Sobrantes** a **220px fijos** | gráfica **MONTHLY** (predeterminada, combo histórico del año), **RESPONSIBLE** y **STATUS**. El ancho de las tarjetas no cambia con cliente ni filtros.
3. Tabla AG Grid colapsada, con ORDER DATE y DESPATCH DATE resueltos desde analytics

La gráfica **MONTHLY** responde a los filtros de la sección: **All** muestra el total de novedades; **Approved / Denied / Pending** muestran solo esas novedades. TYPE y RESPONSIBLE también recortan las barras. El tooltip abre con **Total Orders** del mes (el mismo dato que Monthly Despatched Orders & On-Time %), luego Issues, Approved, Denied y Pending. La línea verde **In Full %** solo aparece con STATUS = All o Approved.

La tarjeta **In Full** de Orders Compliance usa verde ≥ 99%, amarillo 95–99% y rojo < 95%.

Faltantes = Missing Part / Shortage. Sobrantes = Excess / Overage. Denominador = órdenes DESPATCHED del periodo.

### Datos
Viaja en el SSE `charts` (`inFull`) junto al resto de gráficas Outbound, reutilizando el mismo dataframe en cache. No hay una segunda carga de analytics.

### Mapeo Frontend
`InFullAnalysisSection` → `data.inFull` del dashboard progresivo

---

## Tabla: Orders Detail

### Endpoint
`GET /api/kpi/outbound/detail`

### Origen
Todas las filas filtradas de analytics con fechas formateadas MM/DD/YYYY HH:MM

### Mapeo Frontend
`LazyDetailTable` → `KpiAgGridTablePanel` (AG Grid, fondo blanco, colapsada por defecto)

---

# 12. Relaciones entre componentes

```mermaid
graph TB
    subgraph Frontend
        Page[page.tsx]
        Dash[OutboundDashboard]
        Hook[useKpiProgressiveDashboard]
        Stream[fetchKpiStream]
        APIClient[api.ts]
        Charts[options.ts + LazyEChart]
    end

    subgraph Backend
        Router[kpi.py]
        Svc[outbound_service]
        DC[data_cache]
        RC[response_cache]
    end

    subgraph Analytics
        OA[out_analysis]
        KC[kpi_chart_data]
        MV[kpi_mv]
    end

    subgraph Data
        ETL[sync_mintsoft_orders]
        ANA[(mintsoft_orders_analytics)]
        LAY[(outbound_monthly layers)]
    end

    Page --> Dash
    Dash --> Hook
    Hook --> Stream
    Hook --> APIClient
    Stream --> Router
    APIClient --> Router
    Dash --> Charts
    Router --> Svc
    Svc --> DC
    Svc --> RC
    Svc --> OA
    Svc --> KC
    KC --> MV
    MV --> LAY
    DC --> ANA
    ETL --> ANA
    ETL --> LAY
```

| Relación | Descripción |
|----------|-------------|
| Hook ↔ Stream | Hook delega carga inicial a SSE; zone refresh usa REST directo |
| Svc ↔ DC | Un DataFrame compartido por proceso; invalidado por refresh token |
| Svc ↔ RC | Respuestas JSON cacheadas por sección + hash filtros |
| KC ↔ MV | Chart mensual evita escanear DataFrame completo |
| ETL ↔ Layers | Post-sync mantiene agregados mensuales incrementales |
| Dash ↔ Charts | Solo monta ECharts del tab activo (performance) |

---

# 13. Dependencias

```
Mintsoft API
    ↓
services/api/orders_list.py
    ↓
services/etl/sync_mintsoft_orders.py
    ↓
mintsoft_orders_list + mintsoft_orders_namevalues_list
    ↓
services/etl/mintsoft_orders_analytics_transform.py
    ↓
services/outbound_orders_pipeline.py
    ↓
mintsoft_orders_analytics
    ↓
services/outbound_monthly_kpi_layers.py → outbound_monthly_* tables
    ↓
services/etl/mintsoft_orders_analytics_transform.load_analytics_dataframe()
    ↓
api/app/services/kpi/data_cache.py
    ↓
api/app/services/kpi/outbound_service.py
    ↓
services/out_analysis.py + services/kpi_chart_data.py
    ↓
api/app/routers/kpi.py (/api/kpi/outbound/*)
    ↓
web/src/lib/fetchKpiStream.ts
    ↓
web/src/hooks/useKpiProgressiveDashboard.ts
    ↓
web/src/components/kpi/OutboundDashboard.tsx
    ↓
Usuario (browser)
```

| Elemento | Depende de | Motivo |
|----------|------------|--------|
| `outbound_service` | `load_analytics_dataframe` | Fuente única de verdad analítica |
| `outbound_monthly_despatched_series` | capas/MV | Performance chart mensual |
| `OutboundDashboard` | `useKpiProgressiveDashboard` | Separación data/UI |
| `useKpiProgressiveDashboard` | `fetchKpiStream` | Protocolo SSE unificado |
| `transform_orders_detail_for_analytics` | `outbound_constants` | Reglas de negocio centralizadas |
| `warm_kpi_caches` | ETL post-sync | Primera request post-ETL rápida |

---

# 14. Posibles puntos críticos

## Consultas pesadas

| Punto | Riesgo | Mitigación existente |
|-------|--------|----------------------|
| `load_analytics_dataframe()` SELECT completo | Escaneo de tabla grande en cada cache miss | Caché in-memory TTL 300s + refresh token |
| Filtros pandas en memoria | CPU/RAM con datasets muy grandes | Índices compuestos en analytics; capas mensuales para chart principal |
| `build_outbound_detail_table` sin caché | Recalcula en cada página | Paginación server-side; tablas lazy |

## Transformaciones complejas

| Punto | Riesgo |
|-------|--------|
| Business day calculations | Dependencia de lista `US_HOLIDAYS` estática (2026–2030); requiere actualización manual |
| Reglas LANDERS | Lógica especial dispersa en constants + columns + UI condicional |
| INSERT-only analytics | Correcciones históricas requieren intervención manual (no UPDATE). Excepción: backfill idempotente de `NUMBEROFPARCELS` desde list → `analytics_row` |
| NUMBEROFPARCELS por línea | Sumar el campo en grain de ítem duplica pallets; la gráfica usa MAX por orden |

## Cuellos de botella

| Punto | Descripción |
|-------|-------------|
| ETL API Mintsoft | Paginación por cliente; límites `ETL_ORDERS_MAX_PAGES` |
| Upsert chunks 250 | Muchas round-trips DB en sync grandes |
| SSE serial | Summary → charts → tables_meta secuencial (charts espera summary) |
| Single DataFrame cache | Un proceso API = un cache; no compartido entre workers |

## Duplicidad de lógica

| Área | Detalle |
|------|---------|
| Plotly vs ECharts | `out_analysis.py` tiene builders Plotly legacy; API usa `kpi_chart_data.py` |
| UI legacy vs Next.js | UI migrada a Next.js; pipeline compartido vía `api/app/services/kpi/` |
| MV vs Layers | Dos mecanismos de pre-agregación; layers preferidas si existen |

## Dependencias importantes

- Mintsoft API disponible y credenciales válidas
- PostgreSQL con scripts 016–019 + 051 aplicados
- Redis opcional pero recomendado para multi-worker
- Catálogo `mintsoft_client` con clientes activos

## Posibles mejoras

| Mejora | Beneficio |
|--------|-----------|
| Filtrado SQL pushdown (year/client) | Reducir tamaño DataFrame en memoria |
| Particionado `mintsoft_orders_analytics` por mes | Queries más rápidas |
| Extender `US_HOLIDAYS` dinámicamente | Evitar deuda técnica post-2030 |
| Unificar builders Plotly/ECharts | Un solo path de agregación |
| Cache detail table por hash filtros | Reducir recomputación paginación |

---

# 15. Verificación ETL y herramientas de diagnóstico

Esta sección documenta herramientas **independientes del dashboard Outbound** pensadas para comprobar qué datos devuelve la API de Mintsoft y depurar discrepancias entre origen y KPIs. **No alimentan la UI** ni sustituyen el ETL productivo.

## Cuándo usar cada herramienta

| Situación | Herramienta recomendada |
|-----------|-------------------------|
| "¿Qué pedidos trae la API con estos filtros/fechas?" | `sync_mintsoft_orders_download_validation` |
| "¿Cuántas filas hay por página de la API?" | `sync_mintsoft_orders_download_validation` + SQL por `api_page` |
| "¿La API responde bien para ayer sin tocar la BD?" | `sync_mintsoft_orders_yesterday_test` |
| "¿El mapping de columnas del ETL es correcto?" | Tests unitarios + comparar validation vs `mintsoft_orders_list` |
| "¿Los KPIs del dashboard cuadran?" | ETL productivo + `mintsoft_orders_analytics` (no validation) |

```mermaid
flowchart LR
    subgraph Diagnóstico["Solo verificación"]
        V[sync_mintsoft_orders_download_validation]
        T[sync_mintsoft_orders_yesterday_test]
        VAL[(mintsoft_orders_download_validation)]
    end

    subgraph Productivo["Alimenta dashboard"]
        S[sync_mintsoft_orders]
        ANA[(mintsoft_orders_analytics)]
        API[Outbound KPI API]
    end

    MS[Mintsoft API] --> V
    MS --> T
    MS --> S
    V --> VAL
    S --> ANA
    ANA --> API
```

---

## 15.1. Download Validation (`mintsoft_orders_download_validation`)

### Objetivo de negocio

Responder: *¿Qué datos exactos está entregando Mintsoft en este momento, con la misma ventana de fechas y clientes que usaría el ETL productivo?*

Útil cuando:
- Los KPIs del dashboard no coinciden con lo esperado en Mintsoft
- Se sospecha truncamiento por paginación (`ETL_ORDERS_MAX_PAGES`)
- Hay que auditar estados, fechas de despacho o shortnames antes de transformar

### Diferencias con el ETL productivo

| Aspecto | ETL productivo (`sync_mintsoft_orders`) | ETL validación |
|---------|----------------------------------------|----------------|
| Tabla destino | `mintsoft_orders_list` (JSONB + upsert) | `mintsoft_orders_download_validation` (columnas planas) |
| Transformaciones | Pipeline outbound, analytics, layers | **Ninguna** — datos API tal como se mapean |
| Política de datos | Upsert histórico + INSERT analytics | **TRUNCATE + INSERT** — solo última corrida |
| Alimenta dashboard | Sí | **No** |
| Trazabilidad paginación | No expuesta por fila | Columna `api_page` por fila |
| Identificador de corrida | `batch_id` en sync log | `validation_run_id` (UUID) |

### Archivos involucrados

| Archivo | Rol |
|---------|-----|
| `services/etl/sync_mintsoft_orders_download_validation.py` | Lógica ETL validación |
| `scripts/sync_mintsoft_orders_download_validation.py` | CLI con resumen post-ejecución |
| `scripts/050_mintsoft_orders_download_validation.sql` | DDL tabla + índices |
| `services/etl/schema_bootstrap.py` | `ensure_mintsoft_orders_download_validation_schema()` |
| `tests/test_mintsoft_orders_download_validation.py` | Tests unitarios mapping e insert |
| `services/etl/sync_run_log.py` | Pipeline key `mintsoft_orders_download_validation` |

### Esquema de tabla

Tabla: `mintsoft_orders_download_validation`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | BIGSERIAL | PK autoincremental |
| `validation_run_id` | UUID | ID de la corrida actual (todas las filas comparten el mismo) |
| `api_page` | INT | Página de la API de origen |
| `client_id` | INT | Cliente solicitado |
| `order_id` | BIGINT | ID pedido Mintsoft |
| `order_item_id` | INT | Línea (0 si cabecera sin item) |
| `order_number` | TEXT | Número de orden |
| `order_status_name` | TEXT | Estado textual |
| `order_date` | TIMESTAMPTZ | Fecha creación |
| `despatch_date` | TIMESTAMPTZ | Fecha despacho |
| `required_despatch_date` | TIMESTAMPTZ | Despacho requerido |
| `picking_finish_time` | TIMESTAMPTZ | Fin picking (si viene en payload) |
| `client_short_name` | TEXT | Shortname resuelto |
| `channel_name` | TEXT | Canal |
| `company_name` | TEXT | Punto de venta |
| `item_sku` / `item_quantity` | TEXT / NUMERIC | Detalle línea |
| `downloaded_at` | TIMESTAMPTZ | Timestamp de inserción |

**Índices:** `validation_run_id`, `api_page`, `client_id`, `order_id`, `order_status_name`, `order_number`

### Variables de entorno (compartidas con ETL principal)

| Variable | Default | Efecto en validación |
|----------|---------|----------------------|
| `ETL_ORDERS_DATE_RANGE` | `yesterday_today` | Misma ventana que sync productivo |
| `ETL_ORDERS_DATE_RANGE=months` | — | + `ETL_ORDERS_MONTHS_BACK` |
| `ETL_ORDERS_DATE_RANGE=none` | — | Sin filtro de fecha |
| `ETL_ORDERS_MAX_PAGES` | por cliente | Limita páginas API (útil para pruebas rápidas) |
| `ETL_ORDERS_CLIENT_IDS` | — | Override lista clientes |
| `ETL_ORDERS_USE_OUTBOUND_CLIENTS` | false | Solo clientes KPI outbound `[42, 52]` |
| `ETL_ORDERS_VALIDATION_INSERT_CHUNK` | `250` | Tamaño chunk INSERT |
| `ETL_ORDERS_VALIDATION_INSERT_RETRIES` | `3` | Reintentos por chunk |
| `DATABASE_URL` | — | Requerido |

### Ejecución

Desde la raíz del repositorio (con `.env` y `DATABASE_URL` configurados):

```powershell
# Opción 1: script CLI (imprime resumen por api_page al finalizar)
python scripts/sync_mintsoft_orders_download_validation.py

# Opción 2: módulo Python
python -m services.etl.sync_mintsoft_orders_download_validation
```

**Salida esperada (consola):**
- Plan de páginas por cliente
- Ventana de fechas aplicada
- Conteo órdenes API vs filas detalle vs filas guardadas
- Desglose filas por `api_page`
- `validation_run_id` de la corrida
- Bloque `=== Desglose tiempos sync_mintsoft_orders_download_validation ===` (schema / API / transform / BD / TOTAL con %)

### Desglose tiempos ETL (Outbound)

Módulo compartido: `services/etl/etl_timing.py` (`format_seconds`, `print_timing_breakdown`).

| Script | Bloque final |
|--------|----------------|
| `python -m services.etl.sync_mintsoft_orders` | Fases: schema, API, transform, list upsert, analytics, MVs, warm cache |
| `python -m services.etl.sync_mintsoft_orders_download_validation` | schema, API, transform, TRUNCATE+INSERT |

### Consultas SQL de verificación útiles (Outbound validation)

**Conteo por página (detectar truncamiento):**
```sql
SELECT api_page, COUNT(*) AS row_count
FROM mintsoft_orders_download_validation
GROUP BY api_page
ORDER BY api_page;
```

**Pedidos DESPATCHED en ventana por cliente:**
```sql
SELECT client_short_name, order_status_name, COUNT(DISTINCT order_number) AS orders
FROM mintsoft_orders_download_validation
WHERE despatch_date >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY 1, 2
ORDER BY 1, 2;
```

**Comparar volumen validation vs list (misma corrida manual):**
```sql
SELECT COUNT(*) FROM mintsoft_orders_download_validation;
SELECT COUNT(*) FROM mintsoft_orders_list;
```

**Última corrida:**
```sql
SELECT validation_run_id::text, COUNT(*) AS rows, MIN(downloaded_at), MAX(downloaded_at)
FROM mintsoft_orders_download_validation
GROUP BY validation_run_id;
```

### Comportamiento ante errores (Outbound validation)

| Escenario | Comportamiento |
|-----------|----------------|
| Sin filas API | TRUNCATE tabla (queda vacía) |
| Fallo en primer chunk tras reintentos | **No** se borra snapshot anterior (TRUNCATE va en misma tx que primer INSERT) |
| Fallo en chunk intermedio | `PartialValidationInsertError` con `rows_committed`; sync log status `error` |
| Sin clientes activos | Exit 0, 0 filas; mensaje para ejecutar `sync_mintsoft_clients` |

### Tests automatizados (Outbound validation)

Archivo: `tests/test_mintsoft_orders_download_validation.py`

| Test | Qué verifica |
|------|--------------|
| `test_build_orders_detail_records_preserves_api_page` | `_API_PAGE` se propaga desde API |
| `test_detail_row_to_validation_params_maps_columns` | Mapeo ORDERNUMBER, status, client_id |
| `test_summarize_rows_by_page` | Agregación por página |
| `test_partial_validation_insert_error_carries_committed_count` | Error parcial reporta filas commitadas |
| `test_resolve_etl_orders_date_range_yesterday_today` | Ventana de fechas ETL |

Ejecutar:
```powershell
pytest tests/test_mintsoft_orders_download_validation.py -v
```

---

## 15.2. Prueba API sin base de datos (`sync_mintsoft_orders_yesterday_test`)

### Objetivo

Consultar Mintsoft con filtro **despacho = ayer (UTC)** y mostrar resumen en consola, **sin escribir en PostgreSQL**.

### Cuándo usarla

- Verificación rápida de conectividad y credenciales API
- Smoke test antes de ejecutar ETL completo o validation
- Contar órdenes/líneas de ayer sin riesgo de modificar datos

### Ejecución

```powershell
python -m services.etl.sync_mintsoft_orders_yesterday_test
```

### Variables opcionales

| Variable | Efecto |
|----------|--------|
| `ETL_ORDERS_CLIENT_IDS=42,52` | Lista explícita de clientes |
| `ETL_ORDERS_USE_OUTBOUND_CLIENTS=true` | Solo clientes KPI outbound |
| `ETL_ORDERS_MAX_PAGES=3` | Limitar páginas por cliente |

### Salida

- `SinceDespatchDate` / `ToDespatchDate` (ayer UTC)
- Órdenes por cliente
- Total cabeceras API y líneas detalle

> **Nota:** Este script **no tiene tests unitarios dedicados** en el repositorio; es una utilidad de consola documentada en su docstring.

---

## 15.3. Checklist de verificación recomendado

Cuando los KPIs Outbound no cuadran, seguir este orden:

1. **Conectividad API** — `python -m services.etl.sync_mintsoft_orders_yesterday_test`
2. **Snapshot plano** — `python scripts/sync_mintsoft_orders_download_validation.py` con la misma `ETL_ORDERS_DATE_RANGE` del cron productivo
3. **SQL diagnóstico** — conteos por `api_page`, `order_status_name`, `client_short_name`
4. **ETL productivo** — revisar log de `sync_mintsoft_orders` y filas insertadas en analytics
5. **Caché API** — `POST /api/kpi/cache/invalidate?dataset=outbound` + refresh en UI
6. **Comparación final** — analytics filtrado vs expectativa Mintsoft (no validation directamente en dashboard)

```mermaid
flowchart TD
    A[KPIs no cuadran] --> B{API responde?}
    B -->|No| C[yesterday_test + credenciales]
    B -->|Sí| D[Ejecutar download_validation]
    D --> E[SQL: api_page, status, fechas]
    E --> F{Datos API OK?}
    F -->|No| G[Revisar paginación / ventana fechas / clientes]
    F -->|Sí| H[Revisar ETL productivo + analytics]
    H --> I[Invalidar caché + refresh dashboard]
```

---

## 15.4. Limitaciones conocidas

| Limitación | Detalle |
|------------|---------|
| Validation no refleja transformaciones | No tiene ONTIME, cutoff, tiempos hábiles ni reglas LANDERS |
| TRUNCATE por corrida | Solo se conserva el último snapshot; no hay historial de validaciones |
| No expuesto en UI | No hay pantalla Next.js ni endpoint FastAPI para esta tabla |
| Comparación 1:1 con analytics | Requiere join manual por `(client_id, order_id, order_item_id)` |
| Script 050 no en bootstrap orders | Se aplica vía `ensure_mintsoft_orders_download_validation_schema()` al ejecutar validation |

---

## 15.5. Verificación `NUMBEROFPARCELS` / Volume Pallets

```sql
-- En list (origen ETL)
SELECT COUNT(*) FILTER (WHERE row_payload ? 'NUMBEROFPARCELS')
FROM mintsoft_orders_list;

-- En analytics (lo que lee Outbound)
SELECT COUNT(*) FILTER (WHERE analytics_row ? 'NUMBEROFPARCELS')
FROM mintsoft_orders_analytics
WHERE client_id = 52;  -- BENECASA
```

Tests:

```powershell
pytest tests/test_outbound_volume_pallets.py tests/test_mintsoft_orders_analytics_refresh_mode.py -q
```

Si el tab no aparece: filtrar cliente **BENECASA** y pulsar Refresh (caché de charts). Backfill histórico: el refresh de analytics o `scripts/070_mintsoft_orders_analytics_numberofparcels.sql`.

---

# 16. Resumen ejecutivo

**Outbound** es el panel de control de pedidos de salida de Quick Control Tower. Permite a operadores y clientes conocer, en tiempo casi real, qué tan bien se están despachando los pedidos, cuánto tarda cada etapa del proceso y qué pedidos incumplieron sus plazos.

**Flujo de información:** Los pedidos nacen en Mintsoft (WMS). Un proceso ETL los descarga periódicamente, los guarda en PostgreSQL y aplica reglas de negocio (cumplimiento a tiempo, tiempos hábiles, cutoff para LANDERS). Los resultados se almacenan en una tabla analítica inmutable y en capas mensuales pre-calculadas para acelerar gráficos.

**Transformación:** Cada pedido se enriquece con metadatos de picking, se calculan duraciones en días hábiles americanos y se clasifica como On Time o Late según el contrato de cada cliente. Solo los pedidos DESPATCHED reciben calificación de cumplimiento.

**Entrega al usuario:** La aplicación Next.js carga los datos progresivamente: primero aparecen las tarjetas KPI, luego los gráficos y finalmente los metadatos de tablas. Al entrar, Outbound aplica **año y mes actuales**; el usuario puede cambiar los filtros después. Puede refrescar zonas individuales, exportar gráficos PNG y descargar tablas CSV. Las tablas grandes no se cargan completas: se paginan desde el servidor bajo demanda. BENECASA ve el tab **Volume Pallets** (campo `NUMBEROFPARCELS`).

**Piezas participantes:**

| Capa | Componente clave |
|------|------------------|
| Origen | Mintsoft API |
| ETL | `sync_mintsoft_orders`, pipeline outbound, capas mensuales |
| Base de datos | `mintsoft_orders_analytics`, `outbound_monthly_*` |
| Backend | FastAPI `/api/kpi/outbound/*`, caché Redis/memoria |
| Frontend | `OutboundDashboard`, SSE, ECharts, TanStack Query |
| Diagnóstico (no UI) | `sync_mintsoft_orders_download_validation`, `yesterday_test` |

El sistema está diseñado para **paridad funcional** con el dashboard original, con mejoras de rendimiento enterprise: streaming progresivo, caché multinivel, agregados incrementales y UI responsive con carga lazy de componentes pesados.

---

# 17. NUMBEROFPARCELS y Volume Pallets (BENECASA)

Documentación de los cambios de Outbound para persistir pallets y visualizarlos.

## 17.1. Qué cambió

| Área | Antes | Ahora |
|------|--------|--------|
| ETL transform | `NUMBEROFPARCELS` estaba en `COLUMNS_DELETE_API` y **no** llegaba a analytics | Se conserva en `mintsoft_orders_analytics.analytics_row` |
| Filas históricas | Analytics es INSERT-only: las filas viejas no se regeneran | Backfill idempotente desde `mintsoft_orders_list.row_payload` |
| UI Analytics Charts | Tabs Monthly, Channel, Volume Trends, Weekday, Top 10 (Landers) | Tab **Volume Pallets** a la derecha de Weekday, **solo BENECASA** |
| Filtros al entrar | Year = All, Month = All | Year = año actual, Month = mes actual (`defaultOutboundKpiFilters`) |

## 17.2. Dónde se guarda el campo

Ninguna tabla tiene columna SQL `number_of_parcels`. El valor viaja en JSONB.

```mermaid
flowchart LR
    API["Mintsoft Order.NumberOfParcels"] --> LIST["mintsoft_orders_list.row_payload"]
    LIST --> PIPE["transform_orders_detail_for_analytics<br/>ya no borra NUMBEROFPARCELS"]
    PIPE --> ANA["mintsoft_orders_analytics.analytics_row"]
    LIST --> BF["backfill_numberofparcels_from_list"]
    BF --> ANA
    ANA --> UI["Outbound Volume Pallets"]
```

| Tabla | ¿Tiene el campo? | Cómo |
|-------|------------------|------|
| `mintsoft_orders_list` | Sí | `row_payload->>'NUMBEROFPARCELS'` |
| `mintsoft_orders_analytics` | Sí | `analytics_row->>'NUMBEROFPARCELS'` |
| `mintsoft_orders_namevalues_list` | No | Namevalues no traen parcels |
| `analytics.overview_order_line` (vista `mintsoft_orders_new`) | No | Snapshot Operational Overview (script 129) |
| `mintsoft_orders_download_validation` | No | Columnas planas de diagnóstico |

## 17.3. Backfill y ETL

Analytics **no hace UPDATE** de filas existentes (`ON CONFLICT DO NOTHING`). Por eso:

1. Filas **nuevas** ya salen con `NUMBEROFPARCELS` (quitado de `COLUMNS_DELETE_API`).
2. Filas **históricas** se completan con `backfill_numberofparcels_from_list()` al inicio de `refresh_mintsoft_orders_analytics` (solo si la clave aún no existe).
3. Script manual: `scripts/070_mintsoft_orders_analytics_numberofparcels.sql`.

## 17.4. Gráfica Volume Pallets

- Visible solo con filtro cliente **BENECASA**.
- Toggle **Daily** (default) y **Monthly**.
- Colores corporativos (amarillo QCT, pico rojo), mismo `volumeTrendOption` que Volume Trends.
- Agregación: `MAX(NUMBEROFPARCELS)` por `ORDERNUMBER`, luego suma por periodo. Daily respeta el mes del filtro; Monthly usa el año completo.

Detalle visual: [Chart: Outbound Volume Pallets](#chart-outbound-volume-pallets-benecasa).

## 17.5. Filtros default

`defaultOutboundKpiFilters` en `useKpiProgressiveDashboard.ts` usa `currentKpiYearMonth()` (`kpiFormat.ts`): año calendario del navegador y mes en inglés (`January`…`December`). Inbound no cambia (sigue All/All).

## 17.6. Archivos

| Archivo | Rol |
|---------|-----|
| `services/constants/outbound_constants.py` | Ya no elimina `NUMBEROFPARCELS` |
| `services/etl/mintsoft_orders_analytics_transform.py` | Backfill + refresh |
| `scripts/070_mintsoft_orders_analytics_numberofparcels.sql` | Backfill SQL manual |
| `services/kpi_chart_data.py` | `outbound_volume_pallets_series` |
| `api/app/services/kpi/outbound_service.py` | Incluye `volumePallets` si BENECASA |
| `web/src/components/kpi/OutboundDashboard.tsx` | Tab, gráfica, default filtros |
| `web/src/hooks/useKpiProgressiveDashboard.ts` | `defaultOutboundKpiFilters` |
| `web/src/lib/kpiFormat.ts` | `currentKpiYearMonth` |
| `web/src/types/kpi.ts` | Tipo `volumePallets` |
| `tests/test_outbound_volume_pallets.py` | Grain y agrupación diaria |
| `tests/test_mintsoft_orders_analytics_refresh_mode.py` | Conserva el campo en transform |

---

*Documento generado a partir del código fuente del repositorio Quick Control Tower. Capítulo independiente del manual de migración Next.js — módulo Outbound.*

*Referencias adicionales en el repositorio:*
- `docs/platform/kpi-performance-phases-ui-backend.md`
- `docs/platform/kpi-enterprise-phase1-ui-backend.md`
- `docs/platform/kpi-enterprise-phase2-ui.md`
- `docs/platform/dashboard-snapshots-api-backend.md`
- `docs/platform/enterprise-module-standards-ui-api.md`
