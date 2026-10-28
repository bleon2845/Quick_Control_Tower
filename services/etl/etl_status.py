"""Salud de pipelines ETL activos a partir de ``etl_sync_run``.

La cadencia sale del scheduler (UTC). Un pipeline queda ``stale`` cuando ya
pasaron dos ocurrencias programadas sin un cierre OK: eso es más del doble
del intervalo, y no marca el silencio nocturno de órdenes (11:00–23:00 UTC)
ni el hueco largo entre corridas de ASN / Bigin.

``easypost_weekly_rates`` está pausado y no entra en esta lista.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Mapping

from services.etl.sync_run_log import (
    PIPELINE_BI_SMART_SERVICES_REPORT,
    PIPELINE_BIGIN_ACTIVITIES,
    PIPELINE_BIGIN_DEALS,
    PIPELINE_MINTSOFT_ASN,
    PIPELINE_MINTSOFT_CLIENTS,
    PIPELINE_MINTSOFT_ORDERS,
    PIPELINE_MINTSOFT_ORDERS_NEW,
    PIPELINE_PRIMUS_FINANCE_DAILY,
    PIPELINE_PRIMUS_QUOTES,
    PIPELINE_QUICKAPP_QUOTES,
    PIPELINE_QUICKBOOKS_QBO,
    PIPELINE_WAREHOUSE_STORAGE,
    PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
    PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
)

EtlHealth = Literal["ok", "stale", "error", "never_run"]

# Dos slots vencidos = se pasó el doble del intervalo sin un OK.
_STALE_AFTER_MISSED_SLOTS = 2


def _hourly_slots(start_hour: int, end_hour: int, minute: int = 0) -> tuple[tuple[int, int], ...]:
    return tuple((hour, minute) for hour in range(start_hour, end_hour + 1))


@dataclass(frozen=True)
class EtlPipelineSpec:
    pipeline: str
    label_es: str
    label_en: str
    interval_hours: float
    slots_utc: tuple[tuple[int, int], ...]
    weekdays: tuple[int, ...] | None = None


# weekdays: lunes = 0, igual que datetime.weekday(). None = todos los días.
ACTIVE_ETL_PIPELINES: tuple[EtlPipelineSpec, ...] = (
    EtlPipelineSpec(
        PIPELINE_MINTSOFT_CLIENTS,
        "Clientes Mintsoft",
        "Mintsoft Clients",
        168,
        ((3, 0),),
        weekdays=(0,),
    ),
    EtlPipelineSpec(
        PIPELINE_MINTSOFT_ORDERS,
        "Órdenes Mintsoft",
        "Mintsoft Orders",
        1,
        _hourly_slots(11, 23),
    ),
    # El cron :15 solo reintenta si el hijo encadenado a orders no cerró OK.
    # La cadencia real es la misma franja horaria que orders.
    EtlPipelineSpec(
        PIPELINE_MINTSOFT_ORDERS_NEW,
        "Órdenes Mintsoft (nuevo)",
        "Mintsoft Orders (new)",
        1,
        _hourly_slots(11, 23),
    ),
    EtlPipelineSpec(
        PIPELINE_MINTSOFT_ASN,
        "ASN Mintsoft",
        "Mintsoft ASN",
        5,
        ((12, 30), (17, 30), (22, 30)),
    ),
    EtlPipelineSpec(
        PIPELINE_PRIMUS_FINANCE_DAILY,
        "Primus Finance",
        "Primus Finance",
        24,
        ((6, 15),),
    ),
    EtlPipelineSpec(
        PIPELINE_PRIMUS_QUOTES,
        "Cotizaciones Primus",
        "Primus Quotes",
        24,
        ((6, 22),),
    ),
    EtlPipelineSpec(
        PIPELINE_WAREHOUSE_STORAGE,
        "Storage Warehouse",
        "Storage Warehouse",
        24,
        ((6, 25),),
    ),
    EtlPipelineSpec(
        PIPELINE_QUICKBOOKS_QBO,
        "QuickBooks P&L",
        "QuickBooks P&L",
        24,
        ((6, 0),),
    ),
    EtlPipelineSpec(
        PIPELINE_QUICKAPP_QUOTES,
        "Cotizaciones QuickApp",
        "QuickApp Quotes",
        24,
        ((6, 20),),
    ),
    EtlPipelineSpec(
        PIPELINE_BI_SMART_SERVICES_REPORT,
        "Servicios BI Smart",
        "BI Smart Services",
        24,
        ((1, 0),),
    ),
    EtlPipelineSpec(
        PIPELINE_BIGIN_DEALS,
        "Deals Bigin",
        "Bigin Deals",
        7,
        ((6, 30), (10, 0), (18, 30), (23, 30)),
    ),
    EtlPipelineSpec(
        PIPELINE_BIGIN_ACTIVITIES,
        "Actividades Bigin",
        "Bigin Activities",
        7,
        ((6, 35), (10, 5), (18, 35), (23, 35)),
    ),
    EtlPipelineSpec(
        PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
        "Vistas Finances",
        "Finance dashboard views",
        24,
        ((10, 20),),
    ),
    # Encadenado al primer mintsoft_orders OK del día Colombia (no cron propio).
    EtlPipelineSpec(
        PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
        "Vistas Outbound",
        "Outbound dashboard views",
        24,
        ((11, 0),),
    ),
)


def _as_utc(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def missed_scheduled_slots(
    last_ok: datetime,
    spec: EtlPipelineSpec,
    now: datetime,
) -> int:
    """Ocurrencias con ``last_ok < slot <= now``. Corta al umbral de stale."""
    if now <= last_ok:
        return 0
    count = 0
    day = last_ok.date()
    last_day = now.date()
    while day <= last_day:
        if spec.weekdays is None or day.weekday() in spec.weekdays:
            for hour, minute in spec.slots_utc:
                slot = datetime(day.year, day.month, day.day, hour, minute, tzinfo=timezone.utc)
                if last_ok < slot <= now:
                    count += 1
                    if count >= _STALE_AFTER_MISSED_SLOTS:
                        return count
        day += timedelta(days=1)
    return count


def classify_etl_health(
    last_run: Mapping[str, Any] | None,
    spec: EtlPipelineSpec,
    *,
    now: datetime,
) -> EtlHealth:
    """``error`` si el último cierre falló; ``stale`` si vencieron dos slots sin OK."""
    if last_run is None:
        return "never_run"
    status = str(last_run.get("status") or "").strip().lower()
    if status == "error":
        return "error"
    anchor = _as_utc(last_run.get("finished_at")) or _as_utc(last_run.get("started_at"))
    if anchor is None:
        return "stale"
    clock = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
    clock = clock.astimezone(timezone.utc)
    if missed_scheduled_slots(anchor, spec, clock) >= _STALE_AFTER_MISSED_SLOTS:
        return "stale"
    return "ok"
