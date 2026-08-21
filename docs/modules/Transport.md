# Transport

Panel operativo de **Transport** (nombre visible en UI; código/rutas internas aún usan el prefijo `brokerage`).

Alimentado por el ETL Primus: extract API → `primus_shipments` / open-closed → `primus_shipments_analytics` → dashboard SSE.

## Propósito

Control operativo de shipments Primus: facturación y margen, pendientes de booking, track & trace en tránsito, concentración de clientes y ranking comercial (LTL / FTL).

## Identidad UI vs rutas técnicas

| Capa | Valor actual |
|------|----------------|
| Nombre en sidebar / títulos | **Transport** |
| Orden en menú (company) | Customer KPI → Finances → Commercial KPIs → Warehouse → **Transport** |
| Ruta UI | `/platform/brokerage` → `/platform/brokerage/dashboard` |
| API | `/api/brokerage/*` |
| i18n keys | `sidebar.brokerage`, `brokerage.*` |
| Código frontend | `web/src/components/brokerage/*`, `web/src/hooks/useBrokerageProgressiveDashboard.ts` |
| Código backend | `api/app/routers` + `api/app/services/brokerage/`, `services/brokerage_analysis.py` |

> Renombrar paths a `/platform/transport` o `/api/transport` es opcional y no está hecho; solo cambió el naming visible.

## Rutas

| Capa | Ruta |
|------|------|
| UI layout | `/platform/brokerage` |
| UI dashboard | `/platform/brokerage/dashboard` |
| API | `/api/brokerage/*` |

Autenticación: rol **company** (`require_company_user`). Usuarios `client` son redirigidos fuera del módulo.

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/brokerage/meta` | Comerciales, clientes, líneas, rango de fechas, `rowCount`, **`lastSync`**, `defaultFilters`, `generatedAt` |
| `GET` | `/api/brokerage/summary` | KPIs, embudo, alertas, insight |
| `GET` | `/api/brokerage/charts` | Series mensuales LTL/FTL, tendencia por comercial, clientes nuevos |
| `GET` | `/api/brokerage/tables` | Booking, tránsito (+ status filters), clientes, ranking |
| `GET` | `/api/brokerage/stream` | SSE: `summary` → `charts` → `tables` → `done` |
| `POST` | `/api/brokerage/cache/invalidate` | Invalida caché en memoria del dataset |

### Query filters

| Param | Valores | Notas |
|-------|---------|--------|
| `mode` | `ALL` \| `LTL` \| `FTL` | Línea de servicio |
| `comercial` | `ALL` o nombre | `user_name` en analytics |
| `client` | `ALL` o third party | `third_party_name` |
| `transitStatus` | `ALL` o status interno | Filtra tab / tabla de tránsito |

## Datos

| Tabla / artefacto | Rol |
|-------------------|-----|
| `primus_api_extract` | Historial append-only de validación API |
| `primus_shipments` | Shipments upsert (Brokerage/Transport) |
| `primus_shipments_analytics` | **Fuente del dashboard** (DDL `064` + columnas `065`) |
| `primus_shipments_open` | Shipments activos (no terminales) |
| `primus_shipments_closed` | Terminales: `INVOICED`, `CANCELED`, `CANCELED BY CARRIER` (+ aliases `CANCELLED*`) |

Campos clave en analytics: `etapa`, `linea`, `third_party_name`, `bill_to_amount`, `cost_amount`, `cost_source`, `lane`, `track_last_status_internal`, `db_updated_at`.

- Embudo (`etapa`) mapeado desde `track_last_status_internal`.
- `lastSync` en meta = `MAX(db_updated_at)` del frame preparado (`services/brokerage_analysis.build_meta_from_frame`).

## Frontend (estado actual)

Alineado al estándar visual de **Finances** (no al patrón AG Grid de Warehouse / Operational Overview).

| Pieza | Implementación |
|-------|----------------|
| Frame | `BrokerageModuleFrame` — badge **Transport** + icono `Container` + título Outfit |
| Filtros | `BrokerageFiltersPanel` — glass-card tipo Finances: FILTERS, rango, **Last Sync**, sin Refresh |
| KPIs | `FinanceMetricCard` + `FinanceMetricCardRow` ([cards-ui.md](../platform/cards-ui.md)): `formatUsd` / `formatPct` / `formatNumber`; acentos yellow / silver / green `#A9FD02` / red `#EF4444` / amber / white |
| Tablas | AG Grid via `TransportStaticTable` → `FinanceTablePanel` + `FinanceGrid` ([tables-ui.md](../platform/tables-ui.md)) |
| Charts | `ChartCard` + `LazyEChart` + tema `qct` en `brokerage/charts/options.ts` ([graphs-ui.md](../platform/graphs-ui.md)); PNG + skeleton; LTL/FTL `#2F6FED` / `#FF8A3D` |
| Datos | Hook SSE `useBrokerageProgressiveDashboard` |

### Layout Resumen — Operational alerts

1. **Operational alerts** (`SectionTitle`): grid **2×2** — Pending booking · Oldest (days) · In transit · Canceled  
2. **Client concentration** (sección aparte, 1×2): Active clients · Top 5 revenue %  


### Tabs

1. **Resumen Ejecutivo** — insight, KPIs facturado / promedio / margen, chart + tabla mensual LTL/FTL, embudo, alertas operativas  
2. **Pendientes de Booking** — KPIs de riesgo + tabla de shipments  
3. **En Tránsito · T&T** — tabla filtrable por `transitStatus` (filtro en panel superior)  
4. **Concentración Clientes** — ranking o detalle por cliente (select Client en filtros)  
5. **Ranking Comercial** — tabla reps, tendencia, clientes nuevos  

### Archivos clave UI

```
web/src/app/platform/brokerage/
web/src/components/brokerage/BrokerageDashboard.tsx
web/src/components/brokerage/BrokerageFiltersPanel.tsx
web/src/components/brokerage/BrokerageModuleFrame.tsx
web/src/components/brokerage/TransportStaticTable.tsx
web/src/components/brokerage/charts/options.ts
web/src/hooks/useBrokerageProgressiveDashboard.ts
web/src/types/brokerage.ts
web/src/i18n/translations.ts   # sidebar.brokerage = "Transport"
```

Estándares UI: [page-ui.md](../platform/page-ui.md) · [cards-ui.md](../platform/cards-ui.md) · [graphs-ui.md](../platform/graphs-ui.md) · [tables-ui.md](../platform/tables-ui.md) (AG Grid Finances; el doc histórico `finance-tables.md` apunta a este archivo).

## Backend / análisis

| Pieza | Ubicación |
|-------|-----------|
| Agregaciones | `services/brokerage_analysis.py` |
| Load + TTL cache | `api/app/services/brokerage/data_service.py` (`DATASET_KEY = "brokerage"`) |
| Dashboard service | `api/app/services/brokerage/dashboard_service.py` |

## ETL

Calendario completo: [ETLScheduler.md](ETLScheduler.md).

Job diario activo: **`sync_primus_finance_daily`**

| | |
|--|--|
| Cron | `02:00` UTC diario |
| Colombia (UTC−5) | **21:00 del día anterior** |
| Pipeline | `primus_finance_daily` |

Flujo diario:

1. `bookDateFrom` = `MIN(book_date)` de `primus_shipments_open` (fallback `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`, default 90).
2. Append `primus_api_extract`.
3. Upsert `primus_shipments` + `primus_shipments_analytics` (**Transport**).
4. Partición open / closed.
5. Proyección a Finances (`primus` + `primus_analytics`) desde open (mes actual).

```bash
# Validación / historial append-only
python -m services.etl.sync_primus_api_extract
python -m services.etl.sync_primus_api_extract --start 2026-01-01 --end 2026-08-18 --also-shipments

# Diario (scheduler): open → extract → analytics Transport → Finances
python -m services.etl.sync_primus_finance_daily
# Prod recomendado:
# docker compose run --rm --no-deps scheduler python -m services.etl.sync_primus_finance_daily

# Ventana rolling corta (legacy)
python -m services.etl.sync_primus_quotes
python -m services.etl.sync_primus_shipments

# Backfill histórico YTD (chunks mensuales)
python -m services.etl.sync_primus_ytd_backfill
python -m services.etl.sync_primus_ytd_backfill --year 2026
```

Variables: `PRIMUS_USER`, `PRIMUS_PASSWORD`, opcional `PRIMUS_BASE_URL`, `PRIMUS_SYNC_LOOKBACK_DAYS`, `PRIMUS_BACKFILL_YEAR`, `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`.

**Open / closed:** los cerrados no se vuelven a perseguir en el sync diario; el ancla de fechas usa el open más antiguo para no perder BOLs abiertos de meses anteriores.

## Relación con Finances

El mismo job diario alimenta Transport (analytics shipments) y Finances (proyección Primus desde `primus_shipments_open`). Ver [Finances.md](Finances.md).

## Historial de naming

| Antes | Ahora |
|-------|--------|
| Brokerage (nombre UI) | **Transport** |
| `docs/modules/brokerage.md` | **`docs/modules/Transport.md`** |
