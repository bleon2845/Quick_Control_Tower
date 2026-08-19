# KPI Dashboard — Performance Roadmap (UI y Backend)

Optimización de las páginas **Inbound** y **Outbound** (Next.js + FastAPI + PostgreSQL).

## Fase 1 — Implementada

Caché DataFrame, debounce, tablas detalle paginadas, payload reducido.

## Fase 2 — Implementada

Lazy ECharts, tablas virtualizadas, Inbound por tab, React.memo, fix crash Inbound.

## Fase 3 — Implementada

| Mejora | Ubicación |
|--------|-----------|
| Endpoints `/summary`, `/charts`, `/tables`, `/tables/meta` | `api/app/routers/kpi.py` |
| Caché Redis + fallback memoria | `api/app/services/kpi/response_cache.py` |
| Late tables paginadas (100 filas) | `inbound_service.py`, `outbound_service.py` |
| Índices compuestos + materialized views | `scripts/045_kpi_analytics_perf.sql` |
| Invalidación unificada | `POST /api/kpi/cache/invalidate` |

### Endpoints nuevos

```
GET /api/kpi/inbound/summary
GET /api/kpi/inbound/charts?tab=
GET /api/kpi/inbound/tables?tab=&table=late_asns|top_products&page=&pageSize=
GET /api/kpi/inbound/tables/meta?tab=
GET /api/kpi/outbound/summary
GET /api/kpi/outbound/charts
GET /api/kpi/outbound/tables?table=late_ontime|late_cutoff&page=&pageSize=
GET /api/kpi/outbound/tables/meta
```

### Redis (opcional)

```env
REDIS_URL=redis://localhost:6379/0
```

Sin Redis → caché JSON en memoria (mismo TTL 5 min).

### SQL performance

```bash
psql $DATABASE_URL -f scripts/045_kpi_analytics_perf.sql
```

---

## Fase 4 — Implementada

| Mejora | Ubicación |
|--------|-----------|
| SSE progresivo | `GET /api/kpi/{inbound\|outbound}/stream` |
| Frontend progresivo | `useKpiProgressiveDashboard.ts`, `kpiStream.ts` |
| Web Worker CSV export | `web/src/workers/csvExport.worker.ts` |
| Compresión GZip API | `GZipMiddleware` en `api/app/main.py` |
| Monitoring timing | `TimingMiddleware` → header `X-Response-Time` + logs KPI |
| Warm cache post-ETL | `warm_cache.py` + hooks en sync ASN/Orders |
| Redis en Docker | `docker-compose.yml` servicio `redis` |

### Flujo progresivo (SSE)

1. Evento `summary` → KPI cards visibles de inmediato  
2. Evento `charts` → gráficos históricos  
3. Evento `tables_meta` → contadores late tables (carga lazy al expandir)  
4. Evento `done`

### Cómo probar

```powershell
# Terminal 1 — API (con Redis opcional)
uvicorn api.app.main:app --reload --port 8000

# Terminal 2 — Frontend
cd web && npm run dev:clean
```

1. Inbound/Outbound muestran barra de progreso 33% → 66% → 100%  
2. KPI cards aparecen antes que los gráficos  
3. Late tables cargan al expandir (100 filas/página)  
4. Header `X-Response-Time` en respuestas API  
5. Tras ETL ASN/Orders → log "KPI cache warmed"

---

## Fase 5 — Snapshots (implementada)

| Mejora | Ubicación |
|--------|-----------|
| Tablas `dashboard_snapshot` | `scripts/050_dashboard_snapshots.sql` |
| Refresh diario transform-only | `scripts/refresh_dashboard_snapshots.py` |
| SSE snapshot Finance/KPI | `/api/finance/snapshot/stream`, `/api/kpi/*/snapshot/stream` |
| Toggle frontend | `NEXT_PUBLIC_FINANCE_API_MODE`, `NEXT_PUBLIC_KPI_API_MODE` |

Ver [`dashboard-snapshots-api-backend.md`](dashboard-snapshots-api-backend.md).

---

## Referencias

```
api/app/services/kpi/response_cache.py
api/app/services/kpi/warm_cache.py
api/app/middleware/timing.py
web/src/hooks/useKpiProgressiveDashboard.ts
web/src/lib/kpiStream.ts
scripts/045_kpi_analytics_perf.sql
```
