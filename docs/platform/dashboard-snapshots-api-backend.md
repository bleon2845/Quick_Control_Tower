# Dashboard Snapshots — API y Backend

Pre-computed JSON payloads for **Finances**, **Inbound**, and **Outbound** Next.js dashboards, stored in PostgreSQL and served via parallel `/snapshot/stream` API routes.

## Architecture

```
ETL / Analysis  →  analytics tables  →  build snapshots  →  dashboard_snapshot
                                                              ↓
User opens page  →  GET .../snapshot/stream  →  read JSON (fallback to live build)
```

Finances web defaults to snapshot mode (`NEXT_PUBLIC_FINANCE_API_MODE=snapshot`). Outbound KPI defaults to snapshot (`NEXT_PUBLIC_KPI_API_MODE=snapshot`); Inbound stays live unless that env is `snapshot` for inbound as well.

A scheduler job at **10:20 UTC (05:20 Colombia)** runs `python -m services.etl.sync_finance_dashboard_snapshots` after the overnight finance ETL batch and Bigin 10:00/10:05, **even if some of those ETLs failed**. It refreshes Not Yet Invoiced and writes JSON only for the default analysis month (QBO day-10 rule) plus the last Analysis month — not 18 months and not a full QBO analytics rebuild. Pipeline `finance_dashboard_snapshots` is listed on **ETL status**; `success` means the JSON views were written. Redis warm at 05:20 lasts ~6 h (through the 11:00 Colombia peak). The finance snapshot stream serves that JSON even if Bigin ran later the same day.

## Database

Apply once:

```powershell
psql $env:DATABASE_URL -f scripts/050_dashboard_snapshots.sql
```

Tables:

| Table | Purpose |
|-------|---------|
| `dashboard_snapshot` | `summary`, `charts`, `tables_meta` JSON per module + filter key |
| `dashboard_snapshot_run` | Daily refresh audit log |

## Daily refresh (transform-only)

Rebuilds analytics from existing PostgreSQL data (no Mintsoft/BI Smart API calls):

```powershell
python scripts/refresh_dashboard_snapshots.py
python scripts/refresh_dashboard_snapshots.py --module finance --verbose
python scripts/refresh_dashboard_snapshots.py --period 2026-06 --dry-run
```

Steps per module:

- **finance:** QB derived analytics, primus_analytics, quickapp tables, snapshot build per period
- **inbound:** `mintsoft_asn_analytics`, materialized views, default-filter snapshots (all tabs)
- **outbound:** `mintsoft_orders_analytics`, materialized views, default-filter snapshots

Finance snapshots also rebuild automatically at the end of **Settings → Run Analysis**.

## API

| Endpoint | Description |
|----------|-------------|
| `GET /api/finance/snapshot/stream` | Finance SSE from snapshots |
| `GET /api/kpi/inbound/snapshot/stream` | Inbound SSE from snapshots |
| `GET /api/kpi/outbound/snapshot/stream` | Outbound SSE from snapshots |
| `GET /api/snapshots/status` | Storage + hit/miss metrics |

Inbound missing snapshot sections fall back to live v1 builders. Outbound **All** (and the daily BENECASA / LANDERS / SALONIN month) never falls back to live pandas — the API serves the last JSON or a pending empty payload.

## Frontend

Toggle snapshot mode via environment (same pages, no menu change):

```env
NEXT_PUBLIC_FINANCE_API_MODE=snapshot
NEXT_PUBLIC_KPI_API_MODE=snapshot
```

Finances and Outbound default to `snapshot` (Docker build-arg and `.env.example`). Inbound stays live unless `NEXT_PUBLIC_KPI_API_MODE=snapshot`. Outbound views are rebuilt once per Colombia day at **:05 UTC** after the first Mintsoft orders sync (`outbound_dashboard_snapshots`).

## Comparison workflow

1. Run `python scripts/refresh_dashboard_snapshots.py`
2. Open dashboard with `default` mode — note load time / `X-Response-Time`
3. Set `NEXT_PUBLIC_*_API_MODE=snapshot`, restart `npm run dev`
4. Compare same filters and period

## Files

```
scripts/050_dashboard_snapshots.sql
scripts/refresh_dashboard_snapshots.py
api/app/services/snapshot/
api/app/services/finance/snapshot_service.py
api/app/services/kpi/inbound_snapshot_service.py
api/app/services/kpi/outbound_snapshot_service.py
api/app/routers/snapshots.py
web/src/lib/financeStream.ts   — financeApiMode()
web/src/lib/kpiStream.ts       — kpiApiMode()
```

## Cutover

Finances snapshot mode is on by default. KPI snapshot remains opt-in.

1. Apply `scripts/050_dashboard_snapshots.sql` if the tables are missing
2. Recreate **web** so `NEXT_PUBLIC_FINANCE_API_MODE=snapshot` is baked in
3. Deploy scheduler with the 10:20 UTC job (do not start a second scheduler against prod)
4. Monitor **Estado ETL** pipeline `finance_dashboard_snapshots` and `GET /api/snapshots/status`
