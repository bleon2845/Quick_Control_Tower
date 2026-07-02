# Finances — Migración enterprise QCT

Migración de `screens/Finances.py` a Next.js + FastAPI en `/platform/finances`.

## Alcance implementado

| Fase | Entregable |
|------|------------|
| **A** | Filtros (mes análisis + BL), KPI cards YTD, Budget Compliance, gauges de ejecución |
| **B** | Charts mensuales (YTD total, heatmap BL), tablas lazy paginadas (quotes, customers) |
| **C** | SSE progresivo, TanStack Query SWR, ChartCard, export PNG, caché Redis/memoria |

## API (`/api/finance`)

```
GET  /meta
GET  /summary?year=&month=&businessLine=
GET  /charts?year=&month=
GET  /tables/meta?year=&month=&businessLine=&bdm=&customer=
GET  /tables?table=quotes|customers&page=&pageSize=
GET  /stream          → SSE summary → charts → tables_meta → done
POST /cache/invalidate
```

**Auth:** solo usuarios `company` (`require_company_user`).

## Frontend

| Ruta | Componente |
|------|------------|
| `/platform/finances` | `FinancesDashboard.tsx` |
| Hook | `useFinanceProgressiveDashboard.ts` |
| Charts | `finance/charts/options.ts` (ECharts + heatmap) |

Reutiliza: `KpiRefreshIndicator`, `KpiSectionHeader`, `ChartCard`, `LazyEChart`, `DataTable`, `QueryProvider`.

## Gaps vs Streamlit (pendiente)

- Upload de archivos (QuickBooks, Primus, Budget, Customers)
- Botón **Analysis** / pipeline ETL desde UI
- Commercial performance YTD, New customers sections completas
- Expanders MoM customers, pending review, inactive BL

## Verificación

```powershell
uvicorn api.app.main:app --reload --port 8000
cd web && npm run dev:clean
# Login company user → /platform/finances
```

```powershell
cd web && npm run build
python -c "from api.app.routers.finance import router; print(router.prefix)"
```

## Referencias

- [`dashboard-snapshots.md`](dashboard-snapshots.md) — Fase 5 snapshots PostgreSQL
- [`kpi-enterprise-phase1.md`](kpi-enterprise-phase1.md)
- [`kpi-enterprise-phase2.md`](kpi-enterprise-phase2.md)
- [`.cursor/rules/migration-enterprise-qct.mdc`](../../.cursor/rules/migration-enterprise-qct.mdc)
