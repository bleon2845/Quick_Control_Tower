# Commercial

Migración a Next.js + FastAPI en `/platform/commercial`.

## Alcance implementado

| Fase | Entregable |
|------|------------|
| **A** | Ruta + auth `company` + filtros open/closed + funnel flip cards + rankings |
| **B** | Charts combo deals created, tablas lazy paginadas, SSE progresivo, caché Redis/memoria |
| **C** | Zone refresh, PNG export, skeletons combo, warm cache post-ETL Bigin, índices SQL |

## API (`/api/commercial`)

```
GET  /meta
GET  /summary?openYear&openMonth&openDay&openFreq&closedYear&closedMonth&closedDay&closedFreq
GET  /charts
GET  /tables/meta
GET  /tables?table=&page=&pageSize=
GET  /stream          → SSE summary → charts → tables_meta → done
POST /cache/invalidate
```

**Auth:** solo usuarios `company` (`require_company_user`).

**Fuente de datos:** PostgreSQL `bigin_deal_analytics` (ETL `sync_bigin_deals`).

**Stages del embudo (open):** `LEADS` · `RFQ` · `LOGISTICS COMPANIES QUOTES` · `SHIPPER QUOTES`.  
**Closed:** `Cerrado ganado` · `Cerrado perdido` (alias EN: Closed Won / Closed Lost).  
**Business Prospecting:** tarjetas 50% / 75% / 90% + chart por fecha (Día/Semana/Mes) con series Won/Lost; historial de eventos en `bigin_deal_probability_history`; duraciones por probabilidad y tiempo a cierre en `bigin_deal_lifecycle`.

**Summary Deals:** primera sección del dashboard — conteo, valor total y promedio de días de deals ganados (calendario Open Operation).

**ETL:** full pull paginado (sin filtro incremental por fecha). UPSERT en `bigin_deal`; historial de stage en `bigin_deal_stage_history`; historial de probabilidad/cierre en `bigin_deal_probability_history`; rebuild de `bigin_deal_analytics` y `bigin_deal_lifecycle`. Reset: `python -m services.etl.sync_bigin_deals --full-resync`.

## Frontend

| Ruta | Componente |
|------|------------|
| `/platform/commercial` | redirect → `/platform/commercial/dashboard` |
| `/platform/commercial/dashboard` | `CommercialDashboard.tsx` |
| Hook | `useCommercialProgressiveDashboard.ts` |
| Charts | `commercial/charts/options.ts` (ECharts combo bar+line) |

Reutiliza: `KpiRefreshIndicator`, `KpiSectionHeader`, `ChartCard`, `LazyEChart`, `DataTable`, `consumeKpiStream`.  
Estándares UI: [page-ui.md](../platform/page-ui.md) · [cards-ui.md](../platform/cards-ui.md) · [graphs-ui.md](../platform/graphs-ui.md).

## Filtros

Dos bloques independientes (paridad con la UI anterior):

- **Open Operation:** year / month / day + freq (D/W/M/Y) para chart
- **Closed Deals:** mismos filtros, scope distinto

## Tablas lazy

| Key | Sección |
|-----|-------------------|
| `priority_work` | Priority Work (top 5) |
| `business_line_open` | Pivot open funnel (heatmap) |
| `business_line_closed` | Pivot closed (heatmap) |
| `won_accounts` | Closed Won accounts |
| `lost_accounts` | Closed Lost accounts |
| `open_detail` | Open deals verification |
| `closed_detail` | Closed deals verification |

## Verificación

```powershell
uvicorn api.app.main:app --reload --port 8000
cd web && npm run dev:clean
# Login company user → /platform/commercial/dashboard
```

```powershell
cd web && npm run build
python -c "from api.app.routers.commercial import router; print(router.prefix)"
psql $DATABASE_URL -f scripts/046_bigin_commercial_perf.sql
```

## Gaps / notas

- No confundir con **Commercial Performance YTD** en Finances (`quickbooks_commercial_ytd`).
- La UI lee `bigin_deal_analytics` (no API Bigin live en runtime).
- Funciones no migradas: `build_owner_line_matrix`, `style_commercial_matrix`.

## Referencias

- [`Finances.md`](Finances.md)
- [enterprise-module-standards-ui-api.md](../platform/enterprise-module-standards-ui-api.md)
- [`kpi-performance-phases-ui-backend.md`](../platform/kpi-performance-phases-ui-backend.md)
