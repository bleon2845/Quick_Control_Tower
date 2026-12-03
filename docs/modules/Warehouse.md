# Warehouse

La interfaz está en `web/src/features/warehouse/`. Las rutas `web/src/components/` citadas abajo son el código anterior y ya no existen.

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
17. [Diseño](#17-diseño)
18. [Vista Hour by hour](#18-vista-hour-by-hour)
19. [Correo Warehouse por hora](#19-correo-warehouse-por-hora)

---

# 1. Introducción

## ¿Qué es Operational Overview?

**Operational Overview** (Resumen Operativo) es el módulo de la plataforma Quick Control Tower (QCT) dedicado al **monitoreo en tiempo casi real del ciclo de vida de pedidos outbound** en el almacén. A diferencia de los dashboards KPI de Inbound/Outbound (orientados a cumplimiento histórico y tendencias mensuales), este módulo responde a la pregunta operativa: *¿qué pedidos están sin procesar, en proceso o finalizados ahora mismo, y cuánto tiempo llevan en cada etapa?*

## ¿Qué problema resuelve?

Este módulo está implementado en **Next.js** (`/platform/operational-overview`). Permite a operadores y supervisión interna:

- Visualizar el **pipeline operativo actual** agrupado en tres secciones: UNPROCESSED, IN PROCESS y FINISHED.
- Conocer **conteos por estado** (FRAUDRISK, NEW, PICKINGSTARTED, DESPATCHED, etc.) con indicadores de carga relativa (acentos rojo/verde/amarillo).
- Medir **tiempos operativos** (waiting time, picking time, packing time) y **prioridad** según fechas requeridas de despacho o entrega.
- Comparar el estado actual contra el **corte ETL anterior** (deltas de órdenes, participación por sección, órdenes nuevas desde último sync).
- Analizar **patrones horarios** de llegada de órdenes (UNPROCESSED) y de picking (FINISHED).
- Consultar **tablas detalladas** por estado con exportación CSV y resaltar filas críticas (máximos tiempos, prioridad urgente, picking incompleto).

## ¿Qué información procesa?

| Categoría | Ejemplos |
|-----------|----------|
| Identificación de pedido | Número de orden, cliente (`CLIENTSHORTNAME`), estado Mintsoft |
| Fechas clave | Order date, required delivery/despatch, picking start/finish, despatch date |
| Volumen | Líneas por orden (`ITEM_SKU` = conteo de líneas), unidades (`ITEM_QUANTITY`) |
| Tiempos derivados | WAITINGTIME, PICKINGTIME, PACKINGTIME (formato `hh:mm:ss`) |
| Prioridad | Priority Urgent, Priority 1, Priority 2, Priority 3 |
| Operadores | Picking user, despatched by user |
| Deltas | Variación vs snapshot anterior por sección |

**Fuente primaria:** API de Mintsoft (`GET /api/Order/List`) para pedidos recientes, complementada con `mintsoft_orders_analytics` para despachos del día. Los datos se materializan en `mintsoft_orders_new` (snapshot completo reemplazado en cada ETL).

## ¿Qué actores utilizan esta página?

| Actor | Uso típico |
|-------|------------|
| **Usuario empresa (company)** | Acceso completo al dashboard, filtro por cliente, monitoreo operativo |
| **Operaciones / supervisión** | Seguimiento de colas, prioridades urgentes, tiempos de espera |
| **Administración / ETL** | Ejecuta `sync_mintsoft_orders_new` y revisa `lastSync` en UI |
| **Usuario cliente** | **Sin acceso** — redirigido a `/platform`; enlace oculto en sidebar |

## Objetivo funcional dentro de la plataforma

Operational Overview es un módulo **independiente del Customer KPI** (`/platform/customer-kpi/*`). Su objetivo es ofrecer una **vista operativa en vivo del almacén** para usuarios internos de la empresa, con actualización periódica vía ETL encadenado al sync outbound y comparación automática entre cortes ETL mediante snapshots.

**Ruta en la aplicación:** `/platform/operational-overview`

---

# 2. Glosario

| Término | Definición |
|---------|------------|
| **Operational Overview** | Panel de resumen operativo del almacén; también "Resumen Operativo" en la UI |
| **UNPROCESSED** | Sección de pedidos aún no iniciados en picking (FRAUDRISK, ONBACKORDER, NEW, PRINTED, AWAITINGPICKING) |
| **IN PROCESS** | Sección de pedidos en flujo activo (PICKINGSTARTED, PICKED, PACKED) |
| **FINISHED** | Sección de pedidos despachados (DESPATCHED) |
| **Waiting Time** | Tiempo desde creación del pedido hasta inicio de picking (o hasta ahora si aún no hay picking) |
| **Picking Time** | Tiempo desde inicio de picking hasta fin de picking (o hasta ahora si picking activo) |
| **Packing Time** | Tiempo desde fin de picking hasta ahora (solo estados PICKED/PACKED) |
| **Priority Urgent** | Fecha requerida (despacho o entrega según cliente) es anterior al día operativo actual |
| **Priority 1** | Fecha requerida es el día operativo actual |
| **Priority 2** | Fecha requerida ausente o no determinable |
| **Priority 3** | Fecha requerida es posterior al día operativo actual |
| **Operational TZ** | Zona horaria operativa del almacén: `America/New_York` (Miami) |
| **Mintsoft → Miami shift** | Resta de 5 horas a timestamps Mintsoft (ORDERDATE, picking, despatch) para alinear con hora de almacén |
| **Snapshot ETL** | Registro en `operational_overview_snapshot_*` capturado tras cada corrida exitosa de `sync_mintsoft_orders_new` |
| **Delta / Corte anterior** | Comparación del estado actual vs el penúltimo snapshot (OFFSET 1) |
| **mintsoft_orders_new** | Tabla snapshot operativa; una fila por orden (agregada); reemplazada completa en cada ETL |
| **Flip card** | Tarjeta de estado que rota al hacer clic para mostrar desglose de prioridades |
| **Accent (red/green/yellow)** | Color de tarjeta según carga relativa de órdenes en la sección |
| **AG Grid** | Tabla interactiva usada para detalle de órdenes por estado |
| **ETL** | Extract, Transform, Load — `sync_mintsoft_orders_new` |
| **Pipeline** | Nombre de corrida ETL: `mintsoft_orders_new` en `etl_sync_run` |
| **Company user** | Usuario interno con `userType !== "client"`; único autorizado en API y UI |

---

# 3. Arquitectura General

## Capas Storage (ronda 5)

Catálogo de ubicaciones: sync manual desde la página Storage → `raw.mintsoft_location` + `warehouse.location` (vista compat `public.warehouse_location`). Foto diaria de ocupación (06:25 UTC): `analytics.storage_location_snapshot` (vista compat `public.warehouse_storage_location`); sin raw del ProductsInLocationReport. Inventario: [`docs/architecture/warehouse-layers-storage.md`](../architecture/warehouse-layers-storage.md).

## Diagrama de flujo de datos

```mermaid
flowchart TB
    subgraph Origen["Origen externo"]
        MS["Mintsoft API<br/>GET /api/Order/List"]
    end

    subgraph OutboundETL["ETL Outbound (dependencia)"]
        SYNC_OB["sync_mintsoft_orders"]
        LIST["staging.mintsoft_order_line"]
        ANA["analytics.order_line"]
    end

    subgraph ETL["ETL Operational Overview"]
        SYNC_NEW["sync_mintsoft_orders_new"]
        ENRICH["enrich_orders_new_records"]
        SNAP_CAP["capture_operational_overview_snapshot"]
    end

    subgraph DB["PostgreSQL"]
        NEW["analytics.overview_order_line"]
        SNAP_RUN["analytics.overview_snapshot_run"]
        SNAP_SEC["analytics.overview_snapshot_section"]
        SNAP_ORD["analytics.overview_snapshot_order"]
        ETL_LOG["etl_sync_run"]
    end

    subgraph Backend["Backend FastAPI"]
        ROUTER["operational_overview.py"]
        DASH_SVC["operational_overview_dashboard.py"]
        CHARTS["operational_overview_charts.py"]
        METRICS["operational_overview_metrics.py"]
        SNAP_SVC["operational_overview_snapshot.py"]
    end

    subgraph Frontend["Frontend Next.js"]
        QUERY["TanStack Query"]
        DASH["OperationalOverviewDashboard.tsx"]
        USER["Usuario empresa"]
    end

    MS --> SYNC_OB
    SYNC_OB --> LIST
    SYNC_OB --> ANA

    SYNC_OB -->|éxito| SYNC_NEW
    MS --> SYNC_NEW
    LIST -.->|excluye duplicados| SYNC_NEW
    ANA -.->|despacho hoy| SYNC_NEW
    SYNC_NEW --> ENRICH
    ENRICH --> NEW
    SYNC_NEW --> SNAP_CAP
    SNAP_CAP --> SNAP_RUN
    SNAP_CAP --> SNAP_SEC
    SNAP_CAP --> SNAP_ORD
    SYNC_NEW --> ETL_LOG

    NEW --> DASH_SVC
    SNAP_SEC --> SNAP_SVC
    SNAP_ORD --> SNAP_SVC
    ETL_LOG --> DASH_SVC
    DASH_SVC --> CHARTS
    DASH_SVC --> METRICS
    DASH_SVC --> SNAP_SVC

    ROUTER --> DASH_SVC
    ROUTER -->|REST GET| QUERY
    QUERY --> DASH
    DASH --> USER
```

## Explicación del flujo

1. **Dependencia outbound:** El scheduler ejecuta `sync_mintsoft_orders` cada hora; solo si termina OK lanza `sync_mintsoft_orders_new`.
2. **Extracción:** El ETL consulta Mintsoft para cada cliente con `active = 'Y'` en `mintsoft_client` (el catálogo de `sync_mintsoft_clients`, lunes 03:00 UTC) con ventana de 15 días por `OrderDate`.
3. **Deduplicación:** Órdenes ya presentes en `staging.mintsoft_order_line` se excluyen de la porción API (evita duplicar el histórico outbound).
4. **Complemento analytics:** Órdenes **despachadas hoy** se cargan desde `analytics.order_line` aunque ya estén en `staging.mintsoft_order_line`.
5. **Agregación:** Múltiples líneas por orden se consolidan en una fila (`ORDER_ITEM_ID=0`, `ITEM_SKU`=conteo líneas, `ITEM_QUANTITY`=suma unidades).
6. **Enriquecimiento:** Se aplican zona horaria Miami, tiempos derivados y prioridad (`enrich_orders_new_records`).
7. **Persistencia:** `TRUNCATE` (o `DELETE`) + `INSERT` completo en `analytics.overview_order_line` (vista compat `public.mintsoft_orders_new`).
8. **Snapshot:** Tras ETL exitoso, se capturan conteos y claves de órdenes por sección en `analytics.overview_snapshot_*` para deltas en la UI.
9. **Backend:** FastAPI lee `analytics.overview_order_line`, construye secciones, tarjetas, gráficos, highlights y deltas.
10. **Frontend:** TanStack Query consume `GET /api/operational-overview/dashboard`; el usuario filtra por cliente y explora tablas/gráficos.

---

# 4. Tecnologías utilizadas

| Tecnología | Uso dentro del proyecto | Motivo |
|------------|---------------------------|--------|
| **Next.js 15** | Framework frontend; ruta `/platform/operational-overview` | App Router, estándar del proyecto |
| **React 19** | Componentes UI (`OperationalOverviewDashboard.tsx`, etc.) | Biblioteca UI declarativa |
| **TypeScript** | Tipado estricto (`types/operational-overview.ts`, API client) | Seguridad de tipos |
| **TailwindCSS** | Estilos (glass-card, quick-yellow, flip cards, responsive) | Design system unificado |
| **TanStack Query** | `useQuery` con key `["operational-overview","dashboard", client]` | Caché cliente, refetch al cambiar filtro |
| **ECharts** | Gráficos de barras apiladas y burbujas horarias | Patrones de llegada y picking |
| **AG Grid** | Tablas detalladas agrupadas por estado | Filtrado, orden, export CSV |
| **FastAPI** | Router `/api/operational-overview/*` | API async Python, OpenAPI |
| **Python 3.11** | ETL, servicios de dashboard, métricas, snapshots | Stack backend |
| **Pandas** | Agregación y transformación en ETL `sync_mintsoft_orders_new` | Análisis tabular en pipeline |
| **SQLAlchemy** | Acceso PostgreSQL en ETL y servicios | ORM/query layer estándar |
| **PostgreSQL** | `mintsoft_orders_new`, snapshots, `etl_sync_run` | Base de datos operacional |
| **Mintsoft REST API** | Fuente de pedidos (`/api/Order/List`) | Sistema WMS autoritativo |
| **Lucide React** | Icono `ClipboardList` en sidebar | Iconografía consistente |
| **zoneinfo** | `America/New_York` para tiempos y prioridad | Zona operativa Miami |

---

# 5. Estructura de carpetas

```
Quick_Control_Tower/
├── web/src/
│   ├── app/platform/operational-overview/
│   │   ├── page.tsx                              # Ruta Next.js (shell delgado)
│   │   └── layout.tsx                            # Passthrough (children)
│   ├── components/operational-overview/
│   │   ├── OperationalOverviewDashboard.tsx      # Dashboard raíz + TanStack Query
│   │   ├── OperationalOverviewModuleFrame.tsx    # Header, título, last sync
│   │   ├── OperationalOverviewClientFilter.tsx   # Filtro select de cliente
│   │   ├── OperationalOverviewSummarySection.tsx # Sección OVERVIEW + metodología
│   │   ├── OperationalOverviewMethodologyNotice.tsx
│   │   ├── OperationalOverviewDisclosure.tsx     # Panel colapsable reutilizable
│   │   ├── OperationalOverviewOverviewBoard.tsx  # 3 tarjetas de totales por sección
│   │   ├── OperationalOverviewSectionCard.tsx    # Tarjeta total + DeltaBadge
│   │   ├── OperationalOverviewSection.tsx        # Vista de sección (cards + charts + tabla)
│   │   ├── OperationalStatusCard.tsx             # Flip card por estado
│   │   ├── OperationalOverviewAvgPickingCard.tsx # Promedio picking (FINISHED)
│   │   ├── OperationalOverviewInvalidPickingCard.tsx
│   │   ├── OperationalOverviewOrderArrivalChart.tsx
│   │   ├── OperationalOverviewPickingChart.tsx
│   │   ├── operationalOverviewChartOptions.ts    # Builders ECharts
│   │   ├── operationalArrivalChartColors.ts
│   │   ├── OperationalOverviewTablePanel.tsx     # Panel colapsable + CSV
│   │   ├── OperationalOverviewGrid.tsx           # Agrupa grids por estado
│   │   ├── OperationalOverviewStatusGrid.tsx     # AG Grid por grupo
│   │   ├── operationalOverviewGridConfig.ts      # Column defs + cell classes
│   │   ├── operationalOverviewColumns.ts         # Helpers export/grouping
│   │   ├── operationalOverviewExport.ts          # Builder CSV
│   │   └── operational-overview-grid.css         # Estilos AG Grid dark
│   ├── types/
│   │   └── operational-overview.ts               # DTOs TypeScript
│   └── lib/
│       └── api.ts                                # apiGetOperationalOverviewDashboard/Summary
│
├── api/app/
│   └── routers/
│       └── operational_overview.py               # Endpoints /summary, /dashboard
│
├── services/
│   ├── operational_overview_dashboard.py         # Orquestación principal dashboard
│   ├── operational_overview_summary.py           # Facade re-export summary
│   ├── operational_overview_metrics.py           # Tiempos, prioridad, timezone
│   ├── operational_overview_charts.py            # Perfiles horarios y totales
│   ├── operational_overview_snapshot.py          # Captura y deltas de snapshots
│   ├── api/
│   │   └── orders_list.py                        # Clientes y ventana de fechas OO
│   └── etl/
│       ├── sync_mintsoft_orders_new.py           # ETL principal
│       ├── schema_bootstrap.py                   # ensure_mintsoft_orders_new_schema
│       └── scheduler/
│           └── scheduler.py                      # Job encadenado post-outbound
│
├── scripts/
│   ├── sync_mintsoft_orders_new.py               # CLI wrapper
│   ├── 055_mintsoft_orders_new.sql               # DDL tabla principal
│   ├── 056_mintsoft_orders_new_rebuild.sql
│   ├── 057_mintsoft_orders_new_add_lastupdated.sql
│   ├── 058_mintsoft_orders_new_item_sku_numeric.sql
│   ├── 060_mintsoft_orders_new_operational_metrics.sql
│   └── 061_operational_overview_snapshots.sql
│
└── tests/
    ├── test_operational_overview_metrics.py
    ├── test_operational_overview_charts.py
    ├── test_operational_overview_snapshot.py
    └── test_operational_overview_summary.py
```

## Propósito de cada carpeta

| Carpeta | Propósito |
|---------|-----------|
| `web/src/app/.../operational-overview/` | Punto de entrada de la ruta; delega al dashboard |
| `web/src/features/warehouse/` | UI del módulo. La hoja de la tabla operativa compartida está en `web/src/shared/ui/operational-overview-grid.css` |
| `web/src/types/` | Contratos TypeScript alineados con respuesta API |
| `api/app/routers/` | Definición HTTP; auth company-only |
| `services/` | Lógica de negocio reutilizada por API y ETL |
| `services/etl/` | Sincronización Mintsoft → `mintsoft_orders_new` |
| `scripts/` | Migraciones SQL y CLI de ETL |
| `tests/` | Tests unitarios de métricas, charts, snapshots y summary |

---

# 6. Documentación de cada archivo

## web/src/app/platform/operational-overview/page.tsx

### Propósito
Punto de entrada de la ruta Next.js. Renderiza `OperationalOverviewDashboard`.

### Responsabilidad
Separar routing de lógica de negocio; mantener el shell mínimo.

### Dependencias
- Importa: `OperationalOverviewDashboard`
- Dependen de él: layout de plataforma (`AppShell`), sidebar

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `default export (Page)` | — | JSX | Renderiza `<OperationalOverviewDashboard />` |

---

## web/src/components/operational-overview/OperationalOverviewDashboard.tsx

### Propósito
Componente raíz del dashboard. Gestiona autenticación, filtro de cliente, carga de datos y layout general.

### Responsabilidad
- Bloquear acceso a usuarios `client` (redirect a `/platform`).
- Ejecutar `useQuery` contra `/api/operational-overview/dashboard`.
- Renderizar frame, filtro, overview y las tres secciones.

### Dependencias
- Importa: `apiGetOperationalOverviewDashboard`, `useAuth`, componentes hijos
- Dependen de él: `page.tsx`

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `OperationalOverviewDashboard` | — | JSX | Componente principal exportado |

### Flujo y conexiones
- **Quién llama:** `page.tsx`
- **A quién llama:** `apiGetOperationalOverviewDashboard(token, { client, signal })`
- **Cuándo:** Montaje y cada cambio de `client` (query key)
- **Recibe:** `OperationalOverviewDashboard` JSON
- **Entrega:** UI completa con 3 secciones + overview

---

## services/operational_overview_dashboard.py

### Propósito
Orquestador backend que lee `mintsoft_orders_new`, agrupa por sección/estado, calcula tarjetas, highlights, gráficos y deltas.

### Responsabilidad
- SQL principal `_ORDERS_SQL` → filas crudas.
- Filtro opcional por `CLIENTSHORTNAME`.
- Serialización `_serialize_order_row` con prioridad recalculada.
- Construcción de `sections[]`, `overview`, `clients`, `lastSync`.

### Constantes clave

| Constante | Valor |
|-----------|-------|
| `OPERATIONAL_SECTIONS` | 3 secciones con statuses y campo de highlight |
| `_STATUS_AVG_METRIC` | Métrica promedio por estado (waiting/picking/packing) |

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `operational_overview_status_accents` | `order_counts` | `dict[str, str]` | Asigna red/green/yellow por carga |
| `build_operational_overview_dashboard` | `client?`, `eng?` | `dict` | Payload completo del dashboard |
| `build_operational_overview_summary` | `eng?` | `dict` | Tarjetas planas ordenadas por status global |

---

## services/operational_overview_metrics.py

### Propósito
Reglas de zona horaria, duraciones operativas y prioridad. Usado en ETL (`enrich_orders_new_record`) y en lectura (`compute_priority` en dashboard).

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `operational_today` | `now?` | `date` | Fecha actual en Miami |
| `shift_to_operational_time` | `datetime` | `datetime` | Resta 5h Mintsoft → Miami |
| `parse_mintsoft_timestamp` | `datetime` | `datetime` | Fechas requeridas sin shift |
| `compute_waitingtime_seconds` | `record`, `now?` | `int \| None` | Waiting time según estado |
| `compute_pickingtime_seconds` | `record`, `now?` | `int \| None` | Picking time según estado |
| `compute_packingtime_seconds` | `record`, `now?` | `int \| None` | Packing time (PICKED/PACKED) |
| `compute_priority` | `record`, `today?` | `str` | Priority Urgent/1/2/3 |
| `enrich_orders_new_record` | `record`, `now?` | `dict` | Aplica shift, tiempos y prioridad |
| `priority_highlight_tier` | `priority` | `str \| None` | Mapeo a red/yellow/green para grid |

---

## services/operational_overview_charts.py

### Propósito
Construye datasets para gráficos ECharts de llegada de órdenes y perfil horario de picking.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `build_section_overview_totals` | `section_rows` | `dict` | orderCount, lineCount, unitCount |
| `build_unprocessed_order_arrival_profile` | `raw_rows` | `dict` | byDate + byHourByDate apilado por status |
| `build_picking_hourly_profile` | `raw_rows`, `now?` | `dict` | PICKING_START/FINISH por fecha y hora |

---

## services/operational_overview_snapshot.py

### Propósito
Persiste y compara snapshots por corte ETL para deltas en la sección OVERVIEW.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `ensure_operational_overview_snapshot_schema` | `eng?` | `None` | Aplica DDL script 061 |
| `capture_operational_overview_snapshot` | `eng?`, `etl_finished_at?` | `int \| None` | Inserta run + sections + orders |
| `build_overview_section_deltas` | `current_sections`, `current_order_sets` | `tuple` | Enriquece con deltas vs penúltimo snapshot |

---

## services/etl/sync_mintsoft_orders_new.py

### Propósito
ETL principal: Mintsoft API + analytics supplement → `mintsoft_orders_new` + snapshot + log.

### Fases de timing (`_ORDERS_NEW_TIMING_PHASES`)

| Fase | Descripción |
|------|-------------|
| `schema` | Bootstrap DDL tablas orders y orders_new |
| `api` | Extracción API Mintsoft por clientes operativos |
| `transform` | Mapeo API + NameValues (picking start/finish/user) |
| `aggregate` | Una fila por orden |
| `filter` | Excluir órdenes en `mintsoft_orders_list` |
| `analytics` | Cargar despachos de hoy desde analytics |
| `db` | Vaciar tabla + INSERT snapshot |

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `run_sync` | `triggered_by?` | `dict` | Ejecuta pipeline completo |
| `PartialOrdersNewInsertError` | — | Exception | Error parcial con `rows_committed` |

---

## api/app/routers/operational_overview.py

### Propósito
Expone endpoints REST con auth `require_company_user` y bootstrap de esquema.

### Tabla de funciones

| Función | Parámetros | Retorno | Descripción |
|---------|------------|---------|-------------|
| `_handle_operational_error` | `exc` | — | 503 si tabla no existe; 500 otro caso |
| `operational_overview_summary` | `auth` | `dict` | GET `/summary` |
| `operational_overview_dashboard` | `auth`, `client?` | `dict` | GET `/dashboard` |

---

# 7. Flujo completo del ETL

## Diagrama de fases

```mermaid
flowchart LR
    A[schema bootstrap] --> B[API Mintsoft<br/>15 días OrderDate]
    B --> C[transform + NameValues]
    C --> D[aggregate 1 fila/orden]
    D --> E[excluir mintsoft_orders_list]
    E --> F[supplement analytics<br/>despacho hoy]
    F --> G[enrich tiempos + prioridad]
    G --> H[TRUNCATE/DELETE + INSERT]
    H --> I[finish_etl_sync]
    I --> J[capture_operational_overview_snapshot]
```

## Detalle paso a paso

### 1. Bootstrap de esquema
- `ensure_mintsoft_orders_new_schema(engine)` — scripts 055–060.
- `ensure_mintsoft_orders_schema(engine)` — requerido para dedup y analytics.

### 2. Resolución de clientes
- Default: todos los `mintsoft_id` con `active = 'Y'` en `mintsoft_client`. `OPERATIONAL_OVERVIEW_CLIENT_IDS` solo se usa si ese catálogo no responde.
- Override: `ETL_ORDERS_NEW_CLIENT_IDS=42,45`.

### 3. Ventana de fechas API
- `orders_operational_overview_date_params()` — últimos **15 días** por `OrderDate` (`SinceDate` / `ToDate`).
- Override: `ETL_ORDERS_NEW_DAYS_BACK`.

### 4. Extracción API
- `fetch_orders_for_client_ids()` con paginación por cliente.
- Límite páginas: `ETL_ORDERS_MAX_PAGES` (heredado de orders_list).

### 5. Transformación y NameValues
- Picking start/finish/user y despatched-by desde NameValues.
- Shortname desde `mintsoft_client` lookup.

### 6. Agregación por orden
- `ITEM_SKU` = número de líneas/SKUs del pedido.
- `ITEM_QUANTITY` = suma de unidades.
- `ORDER_ITEM_ID = 0` en fila agregada.

### 7. Filtro de deduplicación
- Claves `(CLIENT_ID, ORDER_ID)` presentes en `mintsoft_orders_list` se excluyen de la porción API.

### 8. Complemento analytics
- Query a `mintsoft_orders_analytics` WHERE `despatch_date` = día de ejecución (TZ `ETL_ORDERS_NEW_TIMEZONE`, default `America/New_York`).
- Permite ver despachos de hoy aunque el pedido ya esté en el histórico outbound.

### 9. Enriquecimiento
- `enrich_orders_new_records()` aplica shift −5h, WAITINGTIME, PICKINGTIME, PACKINGTIME, PRIORITY.

### 10. Persistencia
- `TRUNCATE TABLE mintsoft_orders_new` (default) o `DELETE` si `ETL_ORDERS_NEW_USE_TRUNCATE=false`.
- INSERT en chunks de 250 (`ETL_ORDERS_NEW_INSERT_CHUNK`).

### 11. Post-proceso
- `begin_etl_sync` al arrancar; `finish_etl_sync(pipeline="mintsoft_orders_new")` al cerrar (success o error).
- `capture_operational_overview_snapshot(etl_finished_at=...)`.

## Scheduler

```
sync_mintsoft_orders (cada hora :00)
  └─ si OK → subprocess sync_mintsoft_orders_new
  └─ si falla → orders_new NO se ejecuta (logged)
  └─ :15 follow-up si orders OK y orders_new no cerró success
```

## Ejecución manual

```powershell
# Desde la raíz del repositorio
python -m services.etl.sync_mintsoft_orders_new

# Alternativa CLI
python scripts/sync_mintsoft_orders_new.py
```

---

# 8. Reglas de negocio

## 8.1. Secciones y estados

| Sección | key | Estados incluidos | Campo highlight en tabla |
|---------|-----|-------------------|------------------------|
| UNPROCESSED | `unprocessed` | FRAUDRISK, ONBACKORDER, NEW, PRINTED, AWAITINGPICKING | `waitingTime` (máximo de sección) |
| IN PROCESS | `in_process` | PICKINGSTARTED, PICKED, PACKED | `pickingTime` (máximo de sección) |
| FINISHED | `finished` | DESPATCHED | missing picking start/finish |

**Orden global de estados** (`OPERATIONAL_OVERVIEW_STATUS_ORDER`):

`FRAUDRISK → ONBACKORDER → NEW → PRINTED → AWAITINGPICKING → PICKINGSTARTED → PICKED → PACKED → DESPATCHED`

## 8.2. Zona horaria

| Tipo de campo | Tratamiento |
|---------------|-------------|
| ORDERDATE, ATNEWDATE, PICKINGSTARTTIME, PICKINGFINISHTIME, DESPATCHDATE | Resta 5 horas (Mintsoft → Miami) |
| REQUIREDDELIVERYDATE, REQUIREDDESPATCHDATE | Hora wall-clock Mintsoft etiquetada en `America/New_York` sin restar horas |
| Día operativo (`operational_today`) | Fecha actual en `America/New_York` |

## 8.3. Tiempos derivados

### WAITINGTIME

| Estado del pedido | Cálculo |
|-------------------|---------|
| FRAUDRISK, NEW, PRINTED, ONBACKORDER, AWAITINGPICKING | `ORDERDATE → now` (al momento del ETL) |
| PICKINGSTARTED, PICKED, PACKED, DESPATCHED | `ORDERDATE → PICKINGSTART` (congelado) |

### PICKINGTIME

| Estado | Cálculo |
|--------|---------|
| PICKINGSTARTED | `PICKINGSTART → now` |
| PICKED, PACKED, DESPATCHED | `PICKINGSTART → PICKINGFINISH` |

### PACKINGTIME

| Estado | Cálculo |
|--------|---------|
| PICKED, PACKED | `PICKINGFINISH → now` |
| Otros | `null` |

**Formato almacenado:** `hh:mm:ss`

> **Nota operativa:** Los tiempos se calculan en el ETL y se almacenan en BD. No se actualizan en vivo entre corridas; la UI muestra el valor del último corte.

## 8.4. Prioridad

**Fecha de referencia:**

| Cliente | Campo de referencia |
|---------|---------------------|
| BENECASA | `REQUIREDDELIVERYDATE` |
| Todos los demás | `REQUIREDDESPATCHDATE` |

**Clasificación** (vs `operational_today`):

| Prioridad | Condición |
|-----------|-----------|
| Priority Urgent | `reference_day < today` |
| Priority 1 | `reference_day == today` |
| Priority 2 | `reference_day` ausente |
| Priority 3 | `reference_day > today` |

**Highlight en grid:**

| Prioridad | Tier color |
|-----------|------------|
| Priority Urgent, Priority 1 | `red` |
| Priority 2 | `yellow` |
| Priority 3 | `green` |

**Recálculo en lectura:** El dashboard invoca `compute_priority()` al serializar filas; no lee la columna `PRIORITY` almacenada en ETL. Esto permite que Priority 1/Urgent cambien cuando pasa el día sin re-ejecutar ETL (los tiempos sí permanecen del último ETL).

## 8.5. Acentos de tarjetas de estado

Dentro de cada sección, entre los estados presentes:

| Regla | Accent |
|-------|--------|
| Mayor conteo de órdenes | `red` |
| Menor conteo | `green` |
| Valores intermedios | `yellow` |
| Un solo estado en sección | `yellow` |
| Todos iguales | todos `yellow` |
| DESPATCHED | **siempre** `green` (excepción) |

## 8.6. Promedio en tarjetas

| Estado | Métrica promedio mostrada |
|--------|---------------------------|
| FRAUDRISK, ONBACKORDER, NEW, PRINTED, AWAITINGPICKING | waiting time |
| PICKINGSTARTED | picking time |
| PICKED, PACKED | packing time |
| DESPATCHED | sin promedio de tiempo en tarjeta |

## 8.7. Métricas exclusivas FINISHED

| Métrica | Cálculo |
|---------|---------|
| `invalidPicking.orderCount` | Órdenes DESPATCHED sin `pickingStartTime` o sin `pickingFinishTime` |
| `avgPickingPerOrder.label` | Promedio de `pickingTime` por `orderNumber` distinto |

## 8.8. Deltas de overview (snapshots)

| Campo | Descripción |
|-------|-------------|
| `sharePct` | % de órdenes de la sección sobre total actual |
| `deltaOrders` | Diferencia de conteo vs penúltimo snapshot |
| `deltaSharePct` | Diferencia de share % vs penúltimo snapshot |
| `deltaDirection` | `up` / `down` / `flat` según `deltaOrders` |
| `newOrdersSinceLastSync` | Órdenes en sección actual que no estaban en snapshot anterior |
| `previousSnapshotAt` | Timestamp del penúltimo corte |

**Condiciones especiales:**

- Sin snapshot previo → todos los deltas `null`; UI muestra "Sin corte anterior".
- Con filtro de cliente activo → deltas deshabilitados (`null`); solo share recalculado dentro del subconjunto filtrado.

## 8.9. Control de acceso

| Capa | Regla |
|------|-------|
| Sidebar | Solo visible en navegación `company` |
| Página | Redirect `client` → `/platform` |
| API | `require_company_user` → HTTP 403 |

---

# 9. Flujos del proceso

## 9.1. Flujo de carga del dashboard

```mermaid
sequenceDiagram
    participant U as Usuario empresa
    participant FE as OperationalOverviewDashboard
    participant TQ as TanStack Query
    participant API as FastAPI
    participant DB as PostgreSQL

    U->>FE: Navega a /platform/operational-overview
    FE->>FE: Verifica userType !== client
    FE->>TQ: useQuery(dashboard, client)
    TQ->>API: GET /api/operational-overview/dashboard?client=
    API->>API: ensure_mintsoft_orders_new_schema
    API->>DB: SELECT mintsoft_orders_new
    API->>DB: SELECT etl_sync_run (lastSync)
    API->>DB: SELECT snapshot deltas
    API-->>TQ: OperationalOverviewDashboard JSON
    TQ-->>FE: data
    FE->>U: Render overview + 3 secciones
```

## 9.2. Flujo de filtro por cliente

1. Usuario cambia `<select>` en `OperationalOverviewClientFilter`.
2. `setClient(value)` actualiza estado local.
3. Query key cambia → TanStack Query refetch automático.
4. Backend filtra filas WHERE `CLIENTSHORTNAME = client`.
5. Deltas de overview se anulan; share % se recalcula sobre subconjunto.

## 9.3. Flujo de flip card

1. Usuario hace clic en `OperationalStatusCard`.
2. Tarjeta rota (`flipped` state).
3. Reverso muestra desglose PU / P1 / P2 / P3 desde `priorityBreakdown`.

## 9.4. Flujo de exportación CSV

1. Usuario expande `OperationalOverviewTablePanel`.
2. Clic en botón export → `buildOperationalOverviewExport(section)`.
3. Descarga `operational-overview-{sectionKey}.csv` con columnas según sección.

## 9.5. Flujo ETL → UI (ciclo horario)

1. Scheduler: `sync_mintsoft_orders` OK.
2. `sync_mintsoft_orders_new` reemplaza `mintsoft_orders_new`.
3. `capture_operational_overview_snapshot` guarda nuevo corte.
4. Usuario refresca o espera `staleTime` (60s) + refetch.
5. Overview muestra deltas vs corte anterior; `lastSync` actualizado en el panel de filtros.

---

# 10. Documentación de APIs

**Base URL:** `/api/operational-overview`  
**Auth:** Bearer token o cookie de sesión; requiere usuario **company** (`require_company_user`).  
**Bootstrap:** Cada request ejecuta `ensure_mintsoft_orders_new_schema(engine)`.

---

## GET /api/operational-overview/summary

| Campo | Valor |
|-------|-------|
| **Descripción** | Resumen plano de todas las tarjetas de estado (sin secciones ni tablas) |
| **Query params** | Ninguno |
| **Uso frontend** | **No consumido** actualmente por la UI Next.js |
| **Errores** | `503` tabla no lista; `500` error interno; `403` usuario cliente |

**Respuesta (`OperationalOverviewSummary`):**

```json
{
  "cards": [
    {
      "status": "NEW",
      "orderCount": 42,
      "lineCount": 42,
      "itemQuantitySum": 380.0,
      "itemSkuSum": 42.0,
      "avgDurationLabel": "04:15:30",
      "accent": "red",
      "priorityBreakdown": {
        "priorityUrgent": 5,
        "priority1": 12,
        "priority2": 3,
        "priority3": 22
      }
    }
  ],
  "totalOrders": 250,
  "lastSync": {
    "finishedAt": "2026-07-13T18:00:05Z",
    "rowsUpserted": 250,
    "status": "success"
  }
}
```

Las tarjetas siguen `OPERATIONAL_OVERVIEW_STATUS_ORDER`; estados sin datos devuelven conteos en cero.

---

## GET /api/operational-overview/dashboard

| Campo | Valor |
|-------|-------|
| **Descripción** | Payload completo del dashboard |
| **Query params** | `client?: string` — shortname del cliente; omitir o `All` = sin filtro |
| **Uso frontend** | Endpoint principal (`apiGetOperationalOverviewDashboard`) |
| **Errores** | `503`, `500`, `403` (igual que summary) |

**Respuesta (`OperationalOverviewDashboard`):**

```json
{
  "sections": [
    {
      "key": "unprocessed",
      "title": "UNPROCESSED",
      "statuses": ["FRAUDRISK", "ONBACKORDER", "NEW", "PRINTED", "AWAITINGPICKING"],
      "cards": [ "..." ],
      "rows": [ "..." ],
      "charts": {
        "orderArrivalHourly": {
          "availableDates": ["2026-07-10", "2026-07-11"],
          "byDate": { "categories": [], "series": [] },
          "byHourByDate": {}
        }
      }
    }
  ],
  "overview": {
    "sections": [
      {
        "key": "unprocessed",
        "orderCount": 85,
        "lineCount": 85,
        "unitCount": 1200.0,
        "sharePct": 34.0,
        "deltaOrders": 5,
        "deltaSharePct": 1.2,
        "deltaDirection": "up",
        "newOrdersSinceLastSync": 3
      }
    ],
    "previousSnapshotAt": "2026-07-13T17:00:02Z"
  },
  "clients": ["All", "BENECASA", "KERAMER", "LANDERS", "SALONIN"],
  "selectedClient": "All",
  "totalOrders": 250,
  "lastSync": { "finishedAt": "...", "rowsUpserted": 250, "status": "success" }
}
```

**Highlights en `rows[]` (server-side):**

| Flag | Condición |
|------|-----------|
| `highlightWaitingTime` | Máximo `waitingTime` en sección UNPROCESSED |
| `highlightPickingTime` | Máximo `pickingTime` en sección IN PROCESS |
| `highlightPriorityUrgent` | `priority === "Priority Urgent"` |
| `highlightPriorityTier` | `red` / `yellow` / `green` |
| `highlightMissingPickingStart` | FINISHED sin picking start |
| `highlightMissingPickingFinish` | FINISHED sin picking finish |

---

# 11. Componentes visuales

El chrome vigente está en [§17. Diseño](#17-diseño) y en [page-ui.md](../platform/page-ui.md). Lo que sigue en este capítulo mezcla el layout actual con clases del tema anterior.

## Module Frame (`OperationalOverviewModuleFrame`)

### Descripción visual
Encabezado con título "Warehouse" y badge de módulo.

### Objetivo
Identificar el módulo operativo del almacén.

### Endpoint Backend
`GET /api/operational-overview/dashboard`

---

## Filtro de cliente (`OperationalOverviewClientFilter`)

### Descripción visual
Panel de filtros (mismo patrón que Commercial/Brokerage): título **Filtros**, etiqueta de última sincronización ETL a la derecha, y `<select>` de cliente con `All` más `mintsoft_client` activos (`active = 'Y'`).

### Objetivo
Acotar dashboard a un cliente activo y contextualizar frescura de datos (`lastSync.finishedAt`).

### Endpoint Backend
`GET /api/operational-overview/dashboard?client=LANDERS` → campos `clients`, `lastSync`

### Efecto secundario
Desactiva deltas de overview; opacidad 70% mientras `isFetching`.

---

## Sección OVERVIEW (`OperationalOverviewSummarySection`)

### Descripción visual
- Título OVERVIEW con borde inferior amarillo.
- Panel colapsable de metodología (`OperationalOverviewMethodologyNotice`).
- Tres tarjetas (`OperationalOverviewSectionCard`) con totales y badges de delta.

### Objetivo
Vista ejecutiva del reparto de órdenes entre UNPROCESSED / IN PROCESS / FINISHED y evolución vs corte anterior.

### Origen del dato
`dashboard.overview.sections[]` + `previousSnapshotAt`

### Componentes hijos
- `DeltaBadge` — flecha up/down/flat + conteo delta
- Texto "Sin corte anterior" si `previousSnapshotAt === null`

---

## Tarjeta de estado (`OperationalStatusCard`)

### Descripción visual
Flip card con gradiente según accent (red/green/yellow).

**Frente:** conteo órdenes, tiempo promedio, líneas y unidades.  
**Reverso:** desglose Priority Urgent / P1 / P2 / P3 con colores semánticos.

### Objetivo
Resumen por estado Mintsoft dentro de cada sección.

### Origen del dato
`section.cards[]` desde API

### Interacción
Clic → toggle `flipped` (accesible con `aria-pressed`).

---

## Tarjetas FINISHED especiales

| Componente | Muestra |
|------------|---------|
| `OperationalOverviewInvalidPickingCard` | Conteo órdenes con picking incompleto |
| `OperationalOverviewAvgPickingCard` | Promedio picking time por orden (`avgPickingPerOrder.label`) |

---

## Gráfico llegada de órdenes (`OperationalOverviewOrderArrivalChart`)

### Descripción visual
Solo en sección UNPROCESSED. Selector de fecha + dos gráficos ECharts:
1. Barras apiladas por fecha (por status).
2. Burbujas por hora del día seleccionado.

Estándar (excepción Warehouse, sin `ChartCard`): [graphs-ui.md](../platform/graphs-ui.md) §6.8.

### Objetivo
Identificar picos de llegada de pedidos nuevos al almacén.

### Origen del dato
`section.charts.orderArrivalHourly`

### Transformaciones frontend
`buildStackedBlockBarOption`, `buildBubbleOption` en `operationalOverviewChartOptions.ts`

---

## Gráfico picking (`OperationalOverviewPickingChart`)

### Descripción visual
Solo en sección FINISHED. Misma estructura dual (by date + by hour) para series `PICKING_START` y `PICKING_FINISH`.

### Origen del dato
`section.charts.pickingHourly`

---

## Panel de tablas (`OperationalOverviewTablePanel` → `OperationalOverviewGrid`)

### Descripción visual
Panel colapsable (cerrado por defecto) con botón export CSV. Dentro: grupos colapsables por estado con AG Grid.

### Objetivo
Detalle operativo filtrable y exportable.

### Columnas por sección

| Sección | Columnas adicionales |
|---------|---------------------|
| Todas | client, order#, qty SKU/units, fechas requeridas, order date, waiting time, priority |
| in_process, finished | picking start/finish/user, picking time |
| finished | packing time, despatch date/user |

### Estilos de celda (`operational-overview-grid.css`)

| Clase CSS | Condición |
|-----------|-----------|
| `.ops-grid-cell-danger` | highlight waiting/picking/missing picking |
| `.ops-grid-cell-priority-red` | Priority Urgent / P1 |
| `.ops-grid-cell-priority-yellow` | Priority 2 |
| `.ops-grid-cell-priority-green` | Priority 3 |

### Sincronización de columnas
`OperationalOverviewGrid` sincroniza orden de columnas entre grids de distintos estados.

---

# 12. Relaciones entre componentes

```mermaid
flowchart TB
    subgraph Frontend
        Page[page.tsx]
        Dash[OperationalOverviewDashboard]
        API_CLIENT[api.ts]
        Types[operational-overview.ts]
        Page --> Dash
        Dash --> API_CLIENT
        API_CLIENT --> Types
    end

    subgraph Backend
        Router[operational_overview.py]
        DashboardSvc[operational_overview_dashboard.py]
        Metrics[operational_overview_metrics.py]
        Charts[operational_overview_charts.py]
        Snapshot[operational_overview_snapshot.py]
        Router --> DashboardSvc
        DashboardSvc --> Metrics
        DashboardSvc --> Charts
        DashboardSvc --> Snapshot
    end

    subgraph ETL
        SyncNew[sync_mintsoft_orders_new]
        SyncNew --> Metrics
        SyncNew --> Snapshot
    end

    subgraph DB
        NEW[(mintsoft_orders_new)]
        SNAP[(snapshot tables)]
        SyncNew --> NEW
        Snapshot --> SNAP
        DashboardSvc --> NEW
        Snapshot --> SNAP
    end

    API_CLIENT -->|GET /dashboard| Router
```

| Elemento | Depende de | Motivo |
|----------|------------|--------|
| `OperationalOverviewDashboard` | `apiGetOperationalOverviewDashboard` | Separación data/UI |
| `build_operational_overview_dashboard` | `mintsoft_orders_new` | Fuente única de verdad operativa |
| `build_overview_section_deltas` | snapshots + datos actuales | Deltas sin ETL adicional en lectura |
| `sync_mintsoft_orders_new` | `sync_mintsoft_orders` OK | Garantiza orders_list y analytics actualizados |
| `enrich_orders_new_records` | `operational_overview_metrics` | Reglas centralizadas ETL + lectura prioridad |
| Flip cards / grids | `OperationalOverviewSectionView` | Composición por sección |

---

# 13. Dependencias

## Dependencias con Outbound (fuertes)

| Dependencia | Uso |
|-------------|-----|
| `GET /api/Order/List` | Misma capa `services/api/orders_list.py` |
| `mintsoft_orders_list` | Excluye pedidos ya sincronizados por outbound ETL |
| `mintsoft_orders_analytics` | Suplementa despachos del día operativo |
| `sync_mintsoft_orders` (scheduler) | Precondición para ejecutar `sync_mintsoft_orders_new` |
| `ORDER_STATUS_BY_ID` | Constantes de estado Mintsoft |
| `mintsoft_client` | Lookup de `CLIENTSHORTNAME` |

## Dependencias con Inbound

**Ninguna directa.** Operational Overview opera exclusivamente sobre el ciclo de vida de pedidos outbound.

## Diferencias de alcance de clientes

| Módulo | Clientes |
|--------|----------|
| Operational Overview (ETL) | Pedidos recientes de clientes operativos (`sync_mintsoft_orders_new`) |
| Operational Overview (filtro UI) | `mintsoft_client` con `active = 'Y'` (mismos que Settings / clientes activos) |
| Outbound KPI | Clientes activos en BD o `ETL_ORDERS_CLIENT_IDS` / outbound subset |

## Dependencias de infraestructura

| Componente | Requerido |
|------------|-----------|
| PostgreSQL | Scripts 055–061 aplicados (o bootstrap automático) |
| Mintsoft API | Credenciales válidas en `.env` |
| Auth | Usuario tipo `company` |
| Scheduler | Para actualización horaria automática |

---

# 14. Posibles puntos críticos

## Datos y ETL

| Punto | Riesgo | Mitigación existente |
|-------|--------|----------------------|
| TRUNCATE completo cada ETL | Pérdida de snapshot anterior en tabla principal (solo queda último corte) | Historial en `operational_overview_snapshot_*` |
| Tiempos no en vivo | WAITING/PICKING activos congelados hasta próximo ETL | `lastSync` visible; ETL horario |
| Fallo `sync_mintsoft_orders` | `orders_new` no corre; datos obsoletos | Log explícito en scheduler |
| Sin analytics del día | Despachos de hoy pueden faltar | Complemento `load_analytics_params_for_despatch_date` |
| Primera ejecución | Tabla vacía → 503 hasta primer ETL | Mensaje API con comando de sync |

## Backend

| Punto | Riesgo |
|-------|--------|
| SELECT completo sin paginación | Carga todas las filas en memoria Python |
| Sin caché Redis | Cada request recalcula dashboard completo |
| Prioridad recalculada vs tiempos ETL | Inconsistencia temporal entre priority (live) y durations (ETL-time) |

## Frontend

| Punto | Riesgo |
|-------|--------|
| Tablas AG Grid con todas las filas | Performance con volúmenes muy altos en cliente |
| `/summary` sin uso | Endpoint mantenido pero no validado por UI en producción |
| `staleTime: 60s` | Usuario puede ver datos hasta 1 min sin refetch automático |

## Seguridad y acceso

| Punto | Riesgo |
|-------|--------|
| Solo `require_company_user` | Correcto por diseño; verificar que client JWT nunca acceda |
| Datos multi-cliente en vista `All` | Usuarios company ven todos los clientes del snapshot |

## Posibles mejoras

| Mejora | Beneficio |
|--------|-----------|
| SSE o polling para tiempos activos | Waiting/picking en vivo sin esperar ETL |
| Paginación server-side en tablas | Escalar a más órdenes |
| Caché de respuesta dashboard (Redis) | Reducir CPU en requests repetidos |
| Tests integración API + ETL | Mayor confianza en regresiones |
| Unificar lectura de `PRIORITY` columna | Consistencia ETL vs API (o documentar intención) |

---

# 15. Verificación ETL y herramientas de diagnóstico

## Cuándo usar cada herramienta

| Situación | Herramienta recomendada |
|-----------|-------------------------|
| Dashboard vacío o 503 | `python -m services.etl.sync_mintsoft_orders_new` |
| Datos desactualizados | Revisar log scheduler `sync_mintsoft_orders` → `sync_mintsoft_orders_new` |
| ¿Cuántas órdenes hay por estado? | SQL sobre `mintsoft_orders_new` |
| ¿Deltas incorrectos? | SQL sobre `operational_overview_snapshot_*` |
| ¿API Mintsoft responde? | `python -m services.etl.sync_mintsoft_orders_yesterday_test` (outbound) |
| ¿Pedidos excluidos por dedup? | Comparar API vs `mintsoft_orders_list` keys |

```mermaid
flowchart LR
    subgraph Diagnóstico
        YT[yesterday_test]
        SQL[SQL mintsoft_orders_new]
        SNAP_SQL[SQL snapshot tables]
    end

    subgraph Productivo
        SYNC_OB[sync_mintsoft_orders]
        SYNC_NEW[sync_mintsoft_orders_new]
        NEW[(mintsoft_orders_new)]
        API[GET /operational-overview/dashboard]
    end

    YT -.->|conectividad| SYNC_NEW
    SYNC_OB --> SYNC_NEW
    SYNC_NEW --> NEW
    NEW --> API
    SQL --> NEW
    SNAP_SQL --> API
```

---

## 15.1. Verificación del ETL `sync_mintsoft_orders_new`

### Ejecución

```powershell
python -m services.etl.sync_mintsoft_orders_new
# o
python scripts/sync_mintsoft_orders_new.py
```

### Variables de entorno relevantes

| Variable | Default | Efecto |
|----------|---------|--------|
| `DATABASE_URL` | — | Requerido |
| `ETL_ORDERS_NEW_CLIENT_IDS` | `42,45,49,52,57` | Override clientes |
| `ETL_ORDERS_NEW_DAYS_BACK` | `15` | Ventana OrderDate API |
| `ETL_ORDERS_NEW_TIMEZONE` | `America/New_York` | Día de despacho para supplement analytics |
| `ETL_ORDERS_NEW_RUN_DATE` | hoy en TZ | Override fecha de corrida |
| `ETL_ORDERS_MAX_PAGES` | por cliente | Límite paginación API |
| `ETL_ORDERS_NEW_INSERT_CHUNK` | `250` | Tamaño batch INSERT |
| `ETL_ORDERS_NEW_USE_TRUNCATE` | `false` (usa TRUNCATE por defecto en código) | TRUNCATE vs DELETE |
| `ETL_ORDERS_NEW_INSERT_RETRIES` | `5` | Reintentos por chunk |

### Consultas SQL útiles

**Conteo por estado:**
```sql
SELECT UPPER(TRIM("ORDER_STATUS_NAME")) AS status, COUNT(*) AS orders
FROM mintsoft_orders_new
GROUP BY 1
ORDER BY 1;
```

**Órdenes Priority Urgent (lógica aproximada en SQL):**
```sql
SELECT "CLIENTSHORTNAME", "ORDERNUMBER", "REQUIREDDESPATCHDATE", "REQUIREDDELIVERYDATE"
FROM mintsoft_orders_new
WHERE "ORDER_STATUS_NAME" NOT IN ('DESPATCHED')
ORDER BY "ORDERDATE" DESC
LIMIT 50;
```

**Última corrida ETL:**
```sql
SELECT finished_at, rows_upserted, status, error_message
FROM etl_sync_run
WHERE pipeline = 'mintsoft_orders_new'
ORDER BY finished_at DESC
LIMIT 5;
```

**Snapshots recientes:**
```sql
SELECT r.id, r.captured_at, r.total_orders, s.section_key, s.order_count, s.share_pct
FROM operational_overview_snapshot_run r
JOIN operational_overview_snapshot_section s ON s.snapshot_run_id = r.id
ORDER BY r.captured_at DESC, s.section_key
LIMIT 12;
```

**Órdenes nuevas en unprocessed vs corte anterior:**
```sql
WITH prev AS (
  SELECT order_number
  FROM operational_overview_snapshot_order
  WHERE snapshot_run_id = (
    SELECT id FROM operational_overview_snapshot_run
    ORDER BY captured_at DESC OFFSET 1 LIMIT 1
  )
  AND section_key = 'unprocessed'
)
SELECT n."ORDERNUMBER"
FROM mintsoft_orders_new n
WHERE UPPER(TRIM(n."ORDER_STATUS_NAME")) IN ('NEW','PRINTED','AWAITINGPICKING','FRAUDRISK','ONBACKORDER')
  AND n."ORDERNUMBER" NOT IN (SELECT order_number FROM prev);
```

---

## 15.2. Tests automatizados

| Archivo | Qué verifica |
|---------|--------------|
| `test_operational_overview_metrics.py` | Shift −5h, fechas requeridas, duraciones, prioridad, regla BENECASA |
| `test_operational_overview_charts.py` | Totales por fecha, buckets horarios picking y arrival |
| `test_operational_overview_snapshot.py` | Agrupación por sección, share %, dirección delta |
| `test_operational_overview_summary.py` | Accents, DESPATCHED verde, highlights finished, filtro cliente |

Ejecutar:

```powershell
pytest tests/test_operational_overview_metrics.py tests/test_operational_overview_charts.py tests/test_operational_overview_snapshot.py tests/test_operational_overview_summary.py -v
```

### Gaps de cobertura (no hay tests para)

- Router FastAPI integración
- `build_operational_overview_dashboard` end-to-end con BD
- Componentes React
- `run_sync` ETL integración completa

---

## 15.3. Checklist de verificación recomendado

Cuando el Operational Overview no muestra datos esperados:

1. **Auth** — Usuario es `company` (no `client`).
2. **Tabla existe** — `SELECT COUNT(*) FROM mintsoft_orders_new` (si error → ejecutar ETL).
3. **Outbound previo** — Verificar última corrida `sync_mintsoft_orders` exitosa.
4. **ETL orders_new** — Ejecutar `python -m services.etl.sync_mintsoft_orders_new` manualmente.
5. **SQL diagnóstico** — Conteos por estado y por cliente.
6. **Snapshots** — Al menos 2 cortes para validar deltas.
7. **API directa** — `GET /api/operational-overview/dashboard` con token company.
8. **Frontend** — Hard refresh; verificar query key y filtro cliente.

```mermaid
flowchart TD
    A[Dashboard vacío o incorrecto] --> B{Usuario company?}
    B -->|No| C[Acceso denegado — esperado]
    B -->|Sí| D{mintsoft_orders_new tiene filas?}
    D -->|No| E[Ejecutar sync_mintsoft_orders_new]
    D -->|Sí| F{sync_mintsoft_orders reciente OK?}
    F -->|No| G[Corregir outbound ETL primero]
    F -->|Sí| H[SQL por estado/cliente]
    H --> I[Revisar snapshots y API response]
```

---

# 16. Resumen ejecutivo

**Operational Overview** es el panel de control operativo en tiempo casi real de Quick Control Tower. Permite al equipo interno de la empresa conocer, en cada corte ETL, cuántos pedidos están sin procesar, en proceso de picking/packing o ya despachados, cuánto tiempo llevan en cada etapa y qué prioridad operativa tienen según sus fechas requeridas.

**Flujo de información:** Los pedidos se extraen de Mintsoft (ventana reciente de 15 días) para un subconjunto fijo de clientes operativos. Se excluyen duplicados del histórico outbound y se complementan despachos del día desde analytics. Cada corrida reemplaza por completo la tabla `mintsoft_orders_new`, enriquecida con tiempos y prioridad en zona Miami. Un snapshot post-ETL permite comparar el estado actual contra el corte anterior sin jobs adicionales.

**Transformación:** Cada orden se clasifica en una de tres secciones del ciclo de vida, se le calculan duraciones operativas (waiting, picking, packing) y prioridad (Urgent/1/2/3) según reglas por cliente. Las tarjetas de estado usan acentos visuales según carga relativa; las tablas resaltan cuellos de botella y prioridades críticas.

**Entrega al usuario:** La aplicación Next.js carga el dashboard completo en una sola petición REST (TanStack Query, stale 60s). El usuario filtra por cliente, explora tarjetas interactivas (flip), gráficos horarios ECharts y tablas AG Grid exportables a CSV. Solo usuarios empresa tienen acceso; clientes externos no ven el módulo.

**Piezas participantes:**

| Capa | Componente clave |
|------|------------------|
| Origen | Mintsoft API + `mintsoft_orders_analytics` (despacho hoy) |
| ETL | `sync_mintsoft_orders_new`, `enrich_orders_new_records` |
| Base de datos | `mintsoft_orders_new`, `operational_overview_snapshot_*` |
| Backend | FastAPI `/api/operational-overview/*` |
| Frontend | `OperationalOverviewDashboard`, ECharts, AG Grid, TanStack Query |
| Scheduler | Encadenado tras `sync_mintsoft_orders` (horario) |

El sistema está diseñado como **vista operativa complementaria** a los dashboards KPI históricos de Inbound/Outbound: menos filtros temporales, más foco en el estado actual del almacén y en la evolución entre cortes ETL consecutivos.

---

# 17. Diseño

La página `/platform/operational-overview` usa el tema Ledger (`data-theme="ledger"`). La presentación no cambia datos, cálculos ni el orden de la página: filtro, OVERVIEW, UNPROCESSED, IN PROCESS, FINISHED.

## Colores por estado

Las series de llegada toman `LEDGER_COLORS.statusDistribution`:

| Estado | Color |
|--------|--------|
| FRAUDRISK | `#A8332B` |
| ONBACKORDER | `#C98A5A` |
| NEW | `#D9A800` |
| PRINTED | `#C9B458` |
| AWAITINGPICKING | `#A9A498` |

Picking start usa tinta `#1C1B19`. Picking finish usa oro `#D9A800`. En la gráfica "By date" de picking esas dos series van agrupadas, no apiladas, para no sumar dos conteos de las mismas órdenes. La gráfica de llegadas sigue apilada.

## Regla de acento de las tarjetas

Borde izquierdo de 3 px:

| Tarjeta | Acento |
|---------|--------|
| OVERVIEW unprocessed | `#FDD402` |
| OVERVIEW in process | neutro `#A9A498` |
| OVERVIEW finished | positivo `#1F6F4A` |
| Estado rojo | negativo `#A8332B` |
| Estado amarillo | `#FDD402` |
| Estado verde | positivo `#1F6F4A` |
| Picking inválido | negativo `#A8332B` |
| Promedio de picking | `#FDD402` |

Prioridad en el reverso y en celdas: urgente y P1 fondo `#F6E3DF` / texto `#A8332B`; P2 fondo `#FBF3D0` / texto `#8A6400`; P3 fondo `#E6F0E8` / texto `#1F6F4A`. El giro, la agrupación de la tabla y el CSV no cambian.

## Estilos de tabla

Panel blanco, borde `#D9D4C8`, radio 6 px. Cabecera carbón `#2A2925`, texto `#F4F1E8`, línea inferior `#FDD402`. Al pasar el cursor la cabecera pasa a `#3D3A34` y el texto sigue claro. Filas blancas, hover `#F0EDE6`, fila seleccionada `#FBF3D0`. La hoja `operational-overview-grid.css` es el único juego de estilos de `ops-overview-grid` y también la usan Finances, Commercial y Customer KPI.

---

# 18. Vista Hour by hour

La página abre en **Hour by hour**; el selector **Hour by hour | Order detail** lleva a las tablas y tarjetas por sección de siempre. Ambas vistas usan el mismo filtro de cliente.

## Orden de lectura

1. **Order flow**: los 9 estados en orden (Fraud risk → … → Despatched) agrupados en Unprocessed, In process y Finished. Cada tarjeta trae la cantidad actual, el cambio contra el corte anterior, una mini gráfica de los cortes de hoy y el tiempo promedio (espera, picking, espera a empaque o a despacho). El cuello de botella se marca en rojo. Debajo: Arrived today, Open, Despatched today y la barra de dónde están las órdenes abiertas.
2. **Arrivals and despatch by hour**: barras de llegadas (arriba) y despachos (abajo) por hora, línea de órdenes abiertas al cierre de cada hora (eje derecho), llegadas del mismo día de la semana anterior (punteada), franja de la hora más productiva y línea amarilla del corte actual. A la derecha, órdenes abiertas por prioridad y cuántas deben salir hoy (Urgent + Priority 1).
3. **Performance**: hora más productiva, cuello de botella y pickers sin actividad de picking; debajo, una tarjeta por picker.
4. **Hour book**: una fila por hora del turno 06:00–22:00 (solo horas transcurridas) con Arrived, Picking started, Picking finished, Despatched, Net, Open orders, In Picked y Active pickers.

## Datos y reglas

| Dato | Fuente / regla |
|---|---|
| Llegadas por hora | `ORDERDATE` del día operativo (Miami) |
| Picking started / finished, Active pickers | `PICKINGSTARTTIME`, `PICKINGFINISHTIME`, usuarios distintos con inicio o fin en la hora |
| Despachos por hora | `DESPATCHDATE` de hoy |
| Open orders al cierre de la hora | Órdenes con `ORDERDATE` antes del cierre y sin despachar a esa hora |
| Cantidad por estado en cada corte, In Picked | `operational_overview_snapshot_status` (script `102`), una fila por corte, cliente y estado. Se guarda tras cada ETL de `mintsoft_orders_new`; el histórico empieza a llenarse desde que se aplica el script |
| Llegadas semana anterior | Órdenes distintas de `mintsoft_orders_list` (hora Mintsoft − 5 h) + `mintsoft_orders_new` del mismo día hace 7 días |
| Hora más productiva | Hora con más órdenes que terminaron picking |
| Cuello de botella | Entre Awaiting picking, Picked y Packed, la cola con más horas de espera acumuladas (órdenes × espera promedio) |
| Picker sin actividad | Sin orden en Picking started y más de 30 min desde su último inicio o fin de picking. Se mide contra la hora del último ETL (los datos llegan cada hora) |

Mintsoft no envía hora de Printed ni de Packed, así que esas etapas solo muestran cantidad por corte, no volumen por hora.

## Archivos

- `services/operational_overview_hourly.py` — `compute_hourly_view` (cálculo puro) y `build_operational_overview_hourly` (lecturas a BD).
- `services/operational_overview_snapshot.py` — `build_status_counts` y escritura en `operational_overview_snapshot_status`.
- `api/app/routers/operational_overview.py` — `GET /api/operational-overview/hourly?client=`.
- `web/src/components/operational-overview/hourly/*` — vista (`OperationalHourlyView`, `StatusFlow`, `Chart`, `Priority`, `Performance`, `Book`, `hourlyFormat`).
- `tests/test_operational_overview_hourly.py`.

# 19. Correo Warehouse por hora

Correo automático tras cada sync de órdenes con la imagen del estado actual y qué trabajar primero. **Todo lo calcula el código, sin IA ni tokens.**

## Contenido

1. **Imagen PNG** (dibujada con Pillow, embebida en el correo, no adjunta): KPIs, flujo de los 9 estados con cambio vs el corte anterior, dónde están las órdenes abiertas, gráfica de llegadas y despachos por hora, mejor hora, cuello de botella y pickers.
2. **What to do now**: acciones ordenadas por urgencia (Now / Next / FYI), con frases plantilla:
   - Urgent y P1 sin empezar (deben salir hoy).
   - Cuello de botella (Picked → empacar antes de abrir picking; Packed → despachar; Awaiting Picking → más pickers).
   - Urgent/P1 bloqueadas en On Backorder o Fraud Risk (servicio al cliente).
   - Pickers sin actividad > 30 min.
   - Picks abiertos > 45 min (posible problema de stock o ubicación).
   - Si las órdenes abiertas crecieron o bajaron en la última hora.
3. **Start with these orders**: 10 órdenes listas para pickear (New, Printed, Awaiting Picking), ordenadas por prioridad, fecha requerida y antigüedad.

## Envío y configuración

- Job del scheduler `warehouse_hourly_email` a :20 y :45 UTC entre 11 y 23 h, de lunes a viernes. No sale sábado ni domingo. Envía solo si hay un sync de `mintsoft_orders_new` de hoy que ningún correo haya cubierto (un correo por corte). Cada envío queda en `etl_sync_run` con pipeline `warehouse_hourly_email`.
- Usa el SMTP existente (`SMTP_*`).
- Variables: `QCT_WAREHOUSE_EMAIL_ENABLED` (default false), `QCT_WAREHOUSE_EMAIL_TO` (lista separada por comas), `QCT_WAREHOUSE_EMAIL_CLIENT` (default All), `QCT_WAREHOUSE_EMAIL_FROM` (opcional), `QCT_PUBLIC_APP_URL` (opcional, agrega el botón a la vista).
- Pruebas manuales:
  - `python -m services.etl.send_warehouse_hourly_email --sample --preview out/` — guarda PNG/HTML/TXT sin enviar.
  - `python -m services.etl.send_warehouse_hourly_email --sample --to correo@quick.us` — envía con datos de ejemplo (marcado "Sample").
  - `python -m services.etl.send_warehouse_hourly_email --to correo@quick.us` — envía con datos reales.
- La imagen del contenedor scheduler instala `fonts-dejavu-core` para el texto del PNG.

## Archivos

- `services/operational_overview_recommendations.py` — reglas de acciones y lista de inicio.
- `services/operational_overview_report_image.py` — PNG.
- `services/operational_overview_email.py` — asunto, HTML, texto, mensaje con imagen inline, datos de ejemplo.
- `services/etl/send_warehouse_hourly_email.py` — decisión de envío, registro y CLI.
- `services/auth_email.py` — `send_email_message` (mismo transporte SMTP).
- `tests/test_warehouse_hourly_email.py`.

---

## Cálculos del paso 2

La ocupación, el ranking, el cliente dominante, la hora pico, los totales del tablero y el flag de salida pendiente viven en `qct/modules/warehouse/domain/`. El servicio legado llama esas funciones por `qct.modules.warehouse.api`.

La tarjeta de storage usa `occupancyPct`, `freeCount` y `rackCount`. El denominador son los racks del catálogo, con el mismo patrón que el conteo de ocupados. El porcentaje de cada pasillo sigue siendo ocupados / racks de ese pasillo.

El horario agrega `peaks` por serie y `priorityBoard.boardTotals`. El correo llama `board_totals`, la misma función. El borde del cliente lee `mustShipNotStartedFlag`.

No hay caché Redis de estas respuestas. `WAREHOUSE_PAYLOAD_VERSION` es `rack-board-1` (`qct/modules/warehouse/api.py`). Una caché futura debe incluir esa versión.

---

*Documento generado a partir del código fuente del repositorio Quick Control Tower. Capítulo independiente — módulo Operational Overview.*

*Referencias relacionadas:*
- [Outbound.md](Outbound.md) — ETL y analytics de pedidos (dependencia fuerte)
- [Inbound.md](Inbound.md) — Módulo de recepciones (sin dependencia directa)
- `docs/reference/platform-web-ui.md` — Shell y navegación de plataforma
