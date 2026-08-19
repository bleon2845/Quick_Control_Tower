# KPI Enterprise — Fase 2 (UI)

Capa visual avanzada, caché cliente SWR, refresh por zona y observabilidad backend.

## 1D — Skeletons avanzados por tipo de chart

**Archivos:** `web/src/components/kpi/charts/ChartSkeleton.tsx`, `LazyEChart.tsx`

| Variante | Uso |
|----------|-----|
| `bar` | Weekday, Top 10 |
| `line` | On-time %, volume trends |
| `pie` | Channel breakdown |
| `combo` | Expected vs Received, monthly despatched |

Se muestran mientras el chart está fuera del viewport (IntersectionObserver) o antes de montar ECharts.

---

## 2C — Micro-interacciones

- Transición `opacity` suave al recalcular filtros (dashboard wrapper)
- `ChartCard` con `transition-all duration-300`
- KPI cards mantienen datos previos mientras llega el SSE (TanStack Query `keepPreviousData`)

---

## 2E — Refresh por zona + “Updated X min ago”

**Archivos:** `KpiSectionHeader.tsx`, `KpiFiltersPanel.tsx`, `useKpiProgressiveDashboard.ts`

| Zona | Endpoint REST |
|------|---------------|
| `summary` | `/api/kpi/{inbound\|outbound}/summary` |
| `charts` | `/api/kpi/{inbound\|outbound}/charts` |
| `tables_meta` | `/api/kpi/{inbound\|outbound}/tables/meta` |

Cada sección muestra **Updated X min ago** y botón **Refresh** local. El panel de filtros muestra la última actualización global.

---

## TanStack Query — stale-while-revalidate

**Archivos:** `web/src/providers/QueryProvider.tsx`, `web/src/hooks/useKpiProgressiveDashboard.ts`

- `@tanstack/react-query` con `staleTime: 60s`
- `placeholderData: keepPreviousData` — datos anteriores visibles durante refetch
- Query key: `['kpi', dataset, year, month, period, client, tab]`

---

## Export PNG

**Archivos:** `EChart.tsx`, `ChartCard.tsx`

Botón **PNG** en header del chart. Usa `echarts.getDataURL()` con fondo `#1a1a1a` y `pixelRatio: 2`.

---

## Observabilidad — p95 + cache hit rate

**Archivos:** `api/app/services/kpi/observability.py`, `response_cache.py`, `data_cache.py`, `routers/kpi.py`

```http
GET /api/kpi/metrics
Authorization: Bearer <token>
```

Respuesta ejemplo:

```json
{
  "latency_ms": { "count": 42, "p50_ms": 120, "p95_ms": 890, "p99_ms": 1200 },
  "cache": {
    "response": { "hits": 30, "misses": 12, "hit_rate": 0.7143 },
    "dataframe": { "hits": 8, "misses": 4, "hit_rate": 0.6667 }
  },
  "sections": {
    "summary": { "count": 14, "p95_ms": 450 },
    "charts": { "count": 14, "p95_ms": 820 }
  }
}
```

Integración Grafana/Datadog: scrape periódico de `/api/kpi/metrics` o exportar logs `qct.api.timing` existentes.

---

## Verificación

```powershell
# Backend
uvicorn api.app.main:app --reload --port 8000

# Frontend
cd web
npm run build
npm run dev:clean

# Métricas (con token JWT)
Invoke-RestMethod -Headers @{ Authorization = "Bearer $token" } http://localhost:8000/api/kpi/metrics
```

### Checklist funcional

1. Cambiar filtros → datos previos visibles + barra de progreso
2. **Updated X min ago** en filtros y secciones
3. Refresh por zona (solo summary o charts)
4. Export PNG en cada chart
5. Skeletons distintos según tipo de gráfico
6. `/api/kpi/metrics` muestra hit rate tras varias cargas

---

## Fase 1

Ver [`kpi-enterprise-phase1-ui-backend.md`](kpi-enterprise-phase1-ui-backend.md).
