# Capas Warehouse — ronda 4: KPI mensuales + novedades

Inventario (Paso 0) antes de mover.

Fecha: 2026-12-02. Misma receta que ASN/Orders/Overview (126–129).

## Resumen

### Capas derivadas → `analytics` (mismo nombre)

| Hoy | Destino | Escritores | Lectores |
|---|---|---|---|
| `inbound_monthly_kpi_{archive,recent}` | `analytics.*` | inbound_monthly_kpi_layers INSERT/DELETE | kpi_mv |
| `inbound_monthly_ontime_{archive,recent}` | `analytics.*` | inbound layers INSERT/DELETE | kpi_mv |
| `outbound_monthly_kpi_{archive,recent}` | `analytics.*` | outbound layers INSERT/DELETE | (capas; charts vía ontime) |
| `outbound_monthly_ontime_{archive,recent}` | `analytics.*` | outbound INSERT/DELETE + UPDATE overrides | kpi_mv / chart_data |

### Datos de módulo (edición humana) → `warehouse`

| Hoy | Destino | Escritores | Lectores |
|---|---|---|---|
| `kpi_in_full_novedad` | `warehouse.in_full_issue` | kpi_in_full UPSERT/UPDATE/DELETE | kpi_in_full SELECT |
| `kpi_in_full_order` (VIEW) | `warehouse.in_full_order` | — (derivada) | require_relations |
| `kpi_on_time_novedad` | `warehouse.on_time_issue` | kpi_on_time UPSERT/UPDATE/DELETE | kpi_on_time SELECT |
| `outbound_monthly_ontime_overrides` | `warehouse.outbound_ontime_override` | (manual SQL / futuro UI); layers UPDATE FROM | outbound layers |

**TRUNCATE / COPY / to_sql** sobre estas 12: **ninguno**. Escrituras: INSERT/DELETE/UPDATE/UPSERT.

## Detalle por archivo

### Capas mensuales

| archivo | operación | tras capas |
|---|---|---|
| `services/inbound_monthly_kpi_layers.py` TABLE_* + INSERT/DELETE | escritura | → `analytics.*` |
| `services/outbound_monthly_kpi_layers.py` TABLE_* + INSERT/DELETE/UPDATE overrides | escritura | → `analytics.*` + `warehouse.outbound_ontime_override` |
| `services/kpi_mv.py` UNION archive/recent | SELECT | → `analytics.*` |
| `services/kpi_chart_data.py` | vía kpi_mv | → analytics |
| `api/app/services/kpi/{inbound,outbound}_service.py` | vía chart/mv | → analytics |
| `scripts/051`, `053`, `059` | DDL | histórico |

### In Full / On Time

| archivo | operación | tras capas |
|---|---|---|
| `services/kpi_in_full.py` | UPSERT/UPDATE/DELETE/SELECT | → `warehouse.in_full_issue` |
| `services/kpi_on_time.py` | UPSERT/UPDATE/DELETE/SELECT | → `warehouse.on_time_issue` |
| `api/app/routers/kpi_in_full.py`, `kpi_on_time.py` | HTTP → services | sin SQL directo |
| `scripts/077–079`, `109` | DDL / VIEW | histórico |

**Nombres dinámicos:** `TABLE_*` en inbound/outbound_monthly_kpi_layers (f-strings INSERT/DELETE/UPDATE).

**Vista `kpi_in_full_order`:** depende de `kpi_in_full_novedad`; mover tabla primero, luego `ALTER VIEW … SET SCHEMA` + RENAME.

## Flujo

```text
analytics.asn_line / analytics.order_line
  → analytics.*_monthly_*_{archive,recent}
  → Customer KPI charts (kpi_mv)

Excel/API humana
  → warehouse.in_full_issue / warehouse.on_time_issue
  → warehouse.in_full_order (VIEW agregada)
  → warehouse.outbound_ontime_override → UPDATE capas ontime
```

Vistas compat en `public` con los 12 nombres viejos.
