# Brokerage (Primus Shipments) — módulo QCT

Panel operativo de brokerage alimentado por el ETL Primus (`sync_primus_shipments` → `primus_shipments` → `primus_shipments_analytics`).

## Rutas

| Capa | Ruta |
|------|------|
| UI | `/platform/brokerage/dashboard` |
| API | `/api/brokerage/*` |

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/brokerage/meta` | Comerciales, clientes, rango de fechas, rowCount |
| `GET` | `/api/brokerage/summary` | KPIs, embudo, alertas |
| `GET` | `/api/brokerage/charts` | Series mensuales LTL/FTL, tendencia reps, clientes nuevos |
| `GET` | `/api/brokerage/tables` | Booking, tránsito, clientes, ranking |
| `GET` | `/api/brokerage/stream` | SSE: `summary` → `charts` → `tables` → `done` |
| `POST` | `/api/brokerage/cache/invalidate` | Invalida caché en memoria |

Filtros query: `mode` (`ALL`\|`LTL`\|`FTL`), `comercial`, `client`, `transitStatus`.

Autenticación: rol **company** (`require_company_user`).

## Datos

- Tabla: `primus_shipments_analytics` (DDL `064` + columnas brokerage `065`)
- Campos clave: `etapa`, `linea`, `third_party_name`, `bill_to_amount`, `cost_amount`, `cost_source`, `lane`
- Embudo (`etapa`) mapeado desde `track_last_status_internal` (misma lógica del Panel Brokerage HTML)

## Frontend

- `web/src/components/brokerage/BrokerageDashboard.tsx` — 5 tabs
- Hook SSE: `useBrokerageProgressiveDashboard`
- Charts: ECharts (patrón KPI)

## ETL

```bash
# Validación / historial append-only (tabla primus_api_extract)
python -m services.etl.sync_primus_api_extract
python -m services.etl.sync_primus_api_extract --start 2026-01-01 --end 2026-08-18 --also-shipments

# Diario (scheduler 06:00): desde MIN(open.book_date) → extract → open/closed → Brokerage → Finances
python -m services.etl.sync_primus_finance_daily

# Ventana rolling corta (solo shipments; legacy)
python -m services.etl.sync_primus_quotes
python -m services.etl.sync_primus_shipments

# Backfill histórico YTD (1-ene → hoy), chunks mensuales
python -m services.etl.sync_primus_ytd_backfill
python -m services.etl.sync_primus_ytd_backfill --year 2026
```

Tras el backfill YTD, la ventana corta se mantiene con los syncs de quotes/shipments. Variables: `PRIMUS_SYNC_LOOKBACK_DAYS`, `PRIMUS_BACKFILL_YEAR`, `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`.

**Open / closed:** `primus_shipments_open` (activos) y `primus_shipments_closed` (INVOICED / CANCELED / CANCELED BY CARRIER). El diario usa `bookDateFrom = MIN(open.book_date)` para no perder abiertos de meses anteriores; los cerrados no se vuelven a actualizar.
