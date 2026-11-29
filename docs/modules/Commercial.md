# Commercial

Migración a Next.js + FastAPI en `/platform/commercial`. La interfaz está en `web/src/features/commercial/`.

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

**Caché:** la clave Redis incluye `COMMERCIAL_PAYLOAD_VERSION` (`pipeline-total-1`). Un despliegue con Team Compliance, Avg. Rep Compliance, el % Won de cada mes y el estado de probabilidad deja de leer respuestas del formato anterior. La primera lectura recalcula. No hay snapshot de Commercial. `POST /cache/invalidate` sigue borrando `commercial:*`.

**Fuente de datos:** PostgreSQL `bigin_deal_analytics` (ETL `sync_bigin_deals`). Los importes de Bigin están en USD. Las sumas actuales son correctas. Si una fuente llega después en otra moneda, hay que conservar la moneda antes de sumar.

**Stages del embudo (open):** `CONTACT` · `PROSPECTING` · `LOGISTICS COMPANIES QUOTES` · `SHIPPERS QUOTES`.  
**Closed:** `CLOSED WON` · `CLOSED LOST` (alias ES: Cerrado ganado / Cerrado perdido).  
**Calendario unificado (Open Operation):**
- **Creados / Open / Funnel / 50·75·90 / Priority Work / Deals Monthly (barras):** `created_time`
- **Won / Lost / % Won / Pipeline won·lost / Won vs Invoiced / tablas won·lost / Business Line closed:** fecha de **cierre** (`closing_date` → `stage_modified_time` → `created_time`)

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

## Diseño

La plataforma pinta Commercial en Ledger. Embudo: borde izquierdo por etapa (`LEDGER_COLORS.funnel` / estado). Barras de owner: `seriesColor(index)`, no el hex de oficina que manda el API. Paneles de tabla: superficie blanca de [tables-ui.md](../platform/tables-ui.md).

## Filtros

Dos bloques independientes (paridad con la UI anterior):

- **Open Operation:** year / month / day + freq (D/W/M/Y) para chart
- **Closed Deals:** mismos filtros, scope distinto

## Tablas lazy

| Key | Sección |
|-----|-------------------|
| `priority_work` | Priority Work (open deals; columnas: Client, Business Line, …; sin Deal duplicado; Probability 50/75/90 con colores ops) |
| `business_line_open` | Heatmap Open Funnel: deals + amount por BDM × Business Line |
| `business_line_closed` | Heatmap Closed Deals: deals + amount por BDM × Business Line |
| `won_accounts` | Closed Won accounts |
| `lost_accounts` | Closed Lost accounts |
| `closed_detail` | Closed deals verification |

Orden Open Operation: Ranking → Priority Work → Won vs Invoiced → Deals Created → Pipeline → Activity → Monthly Management → Business Line Heatmaps (Open Funnel + Closed Deals, visibles, no desplegable).

## Pipeline by Commercial

- **Total Amount** = open + won + lost (mismo universo en gráfico, tarjetas y tabla).
- **Won** = solo Cerrado ganado.
- Conversión: Closed Amount / Total Amount.
- Tabla: rankings `rankCreated` (más deals totales) y `rankWon` (más deals won), más Total / Won.

## Commercial Activity

Fuente: `public.bigin_activity` (ETL `sync_bigin_activities`). Calendario = **Open Operation** (`created_time`).

| KPI | Definición |
|-----|------------|
| Activity Volume | Tasks + Calls + Events en el periodo (mix Email / Call / Event en subtitle) |
| Accounts Touched | `COUNT(DISTINCT related_to)` donde `related_module = Accounts` |
| Open Follow-ups | Tasks con status En curso / Not Started |
| Stale Accounts | Cuentas con última actividad ≥ 14 días |

Tablas: ranking por comercial; Accounts without Recent Activity (AG Grid, colapsables). Payload summary: `commercialActivity`.

## Gestión Comercial Mensual

Gráfico único (líneas) **después de Pipeline by Commercial**: creados vs cerrados (won) por mes, filtro por comercial, **target 20**.  
**Solo responde al filtro de año** (serie Jan–Dec; el mes del panel no la afecta). Payload charts: `monthlyManagement`.

## Deals Created / Won Deals

- **Deals Created:** todos los deals creados en el rango (cualquier stage). Summary: barras totales + % compliance vs target 80. Detail: por comercial vs target 20. Ejes alineados (80↔100% / 20↔100%), estilo Outbound On-Time.
- **Won Deals:** solo Cerrado ganado; misma gráfica (Summary/Detail).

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
- Deals abiertos al **90%** con **`closing_date` en el mes de Analysis** alimentan **PROSP. 90%**, **CLOSING + DEALS** y **% COMPL. + (DEALS 90%)** en Budget Compliance de Finances (detalle en [`Finances.md`](Finances.md)).

## Referencias

- [`Finances.md`](Finances.md)
- [enterprise-module-standards-ui-api.md](../platform/enterprise-module-standards-ui-api.md)
- [`kpi-performance-phases-ui-backend.md`](../platform/kpi-performance-phases-ui-backend.md)
