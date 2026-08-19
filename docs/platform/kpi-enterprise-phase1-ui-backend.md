# KPI Enterprise — Fase 1 (UI y Backend)

Mejoras de rendimiento y capa visual enterprise para dashboards Inbound/Outbound.

## 1E — Agregaciones DB / materialized views

**Archivos:** `services/kpi_mv.py`, `scripts/045_kpi_analytics_perf.sql`, `services/kpi_chart_data.py`

Series históricas mensuales leen primero desde MV; si no existen, fallback a pandas.

| Materialized view | Uso |
|-------------------|-----|
| `mv_inbound_monthly_kpi` | Expected vs Received |
| `mv_inbound_monthly_ontime` | Orders On Time % |
| `mv_outbound_monthly_ontime` | Monthly despatched + on-time |
| `mv_outbound_monthly_kpi` | Volumen mensual (legacy) |

### SQL — ejecutar una vez

```powershell
# Desde la raíz del repo (ajusta DATABASE_URL)
psql $env:DATABASE_URL -f scripts/045_kpi_analytics_perf.sql
```

O con URL explícita:

```powershell
psql "postgresql://user:pass@host:5432/qct" -f scripts/045_kpi_analytics_perf.sql
```

### Refresh automático post-ETL

Tras sync ASN/Orders, el scheduler ejecuta `REFRESH MATERIALIZED VIEW` y warm cache.

Manual:

```python
from services.kpi_mv import refresh_kpi_materialized_views
refresh_kpi_materialized_views()
```

---

## 1B + 1C — ECharts optimizado

**Archivos:** `web/src/components/kpi/charts/echartsCore.ts`, `EChart.tsx`

- Tree-shaking: solo Bar, Line, Pie + componentes necesarios
- Tema `qct` registrado globalmente
- `notMerge={false}` + `replaceMerge={['series']}` para updates incrementales
- Animación desactivada si > 24 puntos de datos

---

## 1A — Menos gráficos montados (Outbound)

**Archivo:** `OutboundDashboard.tsx`

- Tabs: **Monthly** | **Channel & Volume** | **Weekday** | **Top 10**
- Solo se montan gráficos de la sección activa
- Volume: toggle Units / Orders / Lines (1 chart a la vez)
- `LazyEChart`: desmonta canvas al salir del viewport

---

## 2A + 2B + 2D — Capa visual enterprise

**Archivos:** `ChartCard.tsx`, `ChartEmptyState`, `theme.ts` + `echartsCore.ts`

- `ChartCard`: título, subtítulo, contenedor unificado
- Tema ECharts `qct` alineado a paleta Quick
- Empty states contextuales + botón **Reset filters**

---

## Redis (opcional, recomendado producción)

```env
REDIS_URL=redis://localhost:6379/0
```

Docker Compose ya incluye servicio `redis`. Sin Redis → caché JSON en memoria (TTL 5 min).

Invalidar caché: botón Refresh en filtros o `POST /api/kpi/cache/invalidate`.

---

## Verificación

```powershell
# Backend
uvicorn api.app.main:app --reload --port 8000

# Frontend
cd web && npm run build

# Python
python -c "from services.kpi_mv import refresh_kpi_materialized_views; from api.app.services.kpi.inbound_service import build_inbound_charts; print('ok')"
```

---

## Fase 2 — Implementada

Ver [`kpi-enterprise-phase2-ui.md`](kpi-enterprise-phase2-ui.md).

Para continuar con mejoras adicionales, solicitar en Agent mode.
