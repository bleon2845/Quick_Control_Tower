# Estándar enterprise — UI y API (módulos Next.js + FastAPI)

Guía para implementar módulos de plataforma al mismo nivel que **Inbound/Outbound KPI**.

**Docs relacionadas** (leer antes de implementar):

- [kpi-performance-phases-ui-backend.md](kpi-performance-phases-ui-backend.md) — fases 1–4 (caché, SSE, endpoints granulares)
- [kpi-enterprise-phase1-ui-backend.md](kpi-enterprise-phase1-ui-backend.md) — MV, ECharts, tabs, ChartCard
- [kpi-enterprise-phase2-ui.md](kpi-enterprise-phase2-ui.md) — skeletons, SWR, refresh zona, PNG, métricas
- [page-ui.md](page-ui.md) — títulos, charts, alertas
- [cards-ui.md](cards-ui.md) — KPI / metric cards
- [graphs-ui.md](graphs-ui.md) — ECharts / ChartCard
- [tables-ui.md](tables-ui.md) — AG Grid Finances / Transport

## Arquitectura

| Capa | Ubicación | Patrón |
|------|-----------|--------|
| Router | `api/app/routers/{modulo}.py` | Endpoints granulares + SSE stream |
| Service | `api/app/services/{modulo}/` | Lógica de negocio; sin pandas en React |
| Página | `web/src/app/platform/{ruta}/page.tsx` | Shell delgado; lógica en dashboard component |
| Dashboard | `web/src/components/{modulo}/` | Reutilizar `kpi/*` donde aplique |

## Backend (obligatorio)

1. **Endpoints separados**: `/summary`, `/charts`, `/tables`, `/tables/meta`, `/detail` (paginado)
2. **SSE progresivo**: `GET /api/{modulo}/stream` → eventos `summary` → `charts` → `tables_meta` → `done`
3. **Caché**: `data_cache.py` (DataFrame TTL) + `response_cache.py` (JSON Redis/memoria)
4. **Invalidación**: `POST /api/{modulo}/cache/invalidate` + warm cache post-ETL si aplica
5. **Observabilidad**: `TimingMiddleware` + `observability.py` (p95, cache hit rate en `/metrics`)
6. **SQL pesado**: script en `scripts/` con índices compuestos y/o materialized views + refresh post-ETL

## Frontend (obligatorio)

1. **Datos**: `useKpiProgressiveDashboard` (o hook equivalente) + TanStack Query (`keepPreviousData`, `staleTime: 60s`)
2. **Stream**: `fetchKpiStream` / `kpiStream.ts` — no bloquear UI esperando payload completo
3. **Filtros**: debounce ~450ms; `KpiFiltersBar` + **Updated X min ago**
4. **Gráficos**: [graphs-ui.md](graphs-ui.md) — `echartsCore.ts`, `LazyEChart`, tema `qct-ledger`
5. **Contenedor**: `ChartCard` + `ChartEmptyState` + botón Reset filters + **export PNG**
6. **Skeletons**: `ChartSkeleton` variant (`bar`|`line`|`pie`|`combo`) según tipo de chart
7. **Montaje**: máx. 1–2 charts activos — usar tabs/secciones como Outbound
8. **Tablas**: lazy al expandir; paginación server-side; `@tanstack/react-virtual` si >100 filas
9. **UX**: `KpiSectionHeader` (refresh por zona), `KpiRefreshIndicator`, transición opacity al refetch
10. **Frame**: `KpiModuleFrame`, paleta Quick (`glass-card`, quick-yellow). KPI cards: [cards-ui.md](cards-ui.md) (`KpiCard` / `FinanceMetricCard`).

## Fases recomendadas

| Fase | Entregable |
|------|------------|
| **A** | Ruta + auth + filtros + KPI cards + build OK |
| **B** | Charts + tablas lazy + SSE + caché backend |
| **C** | Enterprise UX (SWR, refresh zona, PNG, skeletons, métricas, SQL/MV) |

No saltar Fase B en pantallas con >10k filas o >4 gráficos.

## Reutilizar (no reimplementar)

```
web/src/components/kpi/charts/{echartsCore,EChart,LazyEChart,ChartCard,ChartSkeleton,options,theme}.tsx
web/src/components/kpi/{KpiCard,KpiFiltersPanel,KpiSectionHeader,KpiRefreshIndicator,DataTable,LazyDetailTable}.tsx
web/src/hooks/useKpiProgressiveDashboard.ts
web/src/lib/{kpiStream,fetchKpiStream,kpiQueryKeys,formatRelativeTime}.ts
api/app/services/kpi/{data_cache,response_cache,observability,warm_cache}.py
```

Adaptar nombres (`kpi` → `{modulo}`); copiar patrones, no duplicar lógica innecesaria.

## Criterios de aceptación

- [ ] `npm run build` y imports Python OK
- [ ] KPI cards visibles antes que charts (SSE o endpoints separados)
- [ ] Filtros muestran datos previos durante refetch (SWR)
- [ ] Tablas no cargan dataset completo en memoria del cliente
- [ ] Empty states contextuales; export PNG en charts
- [ ] Documentar SQL/MV en `docs/platform/` o `docs/modules/` si se añade performance DB

## Anti-patrones

- ❌ Un solo endpoint `/dashboard` gigante sin caché ni paginación
- ❌ Montar todos los ECharts a la vez en pantallas con muchos gráficos
- ❌ Lógica de agregación en componentes React
- ❌ `fetch` directo sin TanStack Query en dashboards con filtros
- ❌ Implementar UI sin paridad funcional con el módulo de referencia sin documentar gaps
