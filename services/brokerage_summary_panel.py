"""Transport Summary panel: Primus (LTL / FTL) + QuickApp (Dedicated / Transfer / Drayage).

Builds every block of the Summary tab from one list of normalized service records:
Overall Performance, Services By Stage, Service Lines (with the day-by-day month),
Revenue & GP By Month, Top Performers and Month Over Month.

Rules
- Period: January of the selected year through the selected month. Growth compares the
  selected month with the prior month. Overall cards show the selected month as the
  primary figure; Year Avg sits underneath (Avg Monthly card keeps Year Avg as primary).
- Revenue = Primus ``bill_to_amount`` / QuickApp ``Precio Total``. Canceled services are left
  out of revenue and service counts.
- GP only exists for Primus (``profit_usd_actual``, else bill - cost when cost > 0).
  QuickApp carries no cost, so GP for its lines is ``None``.
- Stages: Primus ``etapa``; QuickApp ``estado`` + ``invoicing_status`` mapped to the same
  five stages. Open stages count still-open services of any booked month; Invoiced /
  Canceled are month-to-date only.
- Waiting days: Mon–Fri workdays from the service date to ``today`` (Primus and QuickApp).
"""

from __future__ import annotations

import calendar
import math
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

import pandas as pd
from sqlalchemy import text

from services.brokerage_analysis import prepare_brokerage_frame
from services.etl.primus_shipments_analytics_transform import (
    ETAPA_CANCELADO,
    ETAPA_EN_TRANSITO,
    ETAPA_ENTREGADO,
    ETAPA_FACTURADO,
    ETAPA_PENDIENTE_BOOKING,
    etapa_match_values,
)

LINES: tuple[str, ...] = ("LTL", "FTL", "DEDICATED", "TRANSFER", "DRAYAGE")
PRIMUS_LINES = frozenset({"LTL", "FTL"})
LINE_SOURCE = {line: ("Primus" if line in PRIMUS_LINES else "QuickApp") for line in LINES}
STAGES: tuple[str, ...] = ("pending", "transit", "delivered", "invoiced", "canceled")
OPEN_STAGES = frozenset({"pending", "transit", "delivered"})
WAITING_DAYS = 3
TOP_LIMIT = 5
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

_PRIMUS_STAGE: dict[str, str] = {}
for _etapa, _stage in (
    (ETAPA_PENDIENTE_BOOKING, "pending"),
    (ETAPA_EN_TRANSITO, "transit"),
    (ETAPA_ENTREGADO, "delivered"),
    (ETAPA_FACTURADO, "invoiced"),
    (ETAPA_CANCELADO, "canceled"),
):
    for _value in etapa_match_values(_etapa):
        _PRIMUS_STAGE[_value] = _stage

STAGE_LABELS = {
    "Primus": {
        "pending": "Pending Booking",
        "transit": "In Transit",
        "delivered": "Delivered, Not Invoiced",
        "invoiced": "Invoiced MTD",
        "canceled": "Canceled MTD",
    },
    "QuickApp": {
        "pending": "Assigned / On Hold",
        "transit": "In Transit",
        "delivered": "Finalized, Pending Approval",
        "invoiced": "Invoiced MTD",
        "canceled": "Canceled MTD",
    },
}


@dataclass
class ServiceRecord:
    source: str
    line: str
    service_date: date
    revenue: float
    gp: float | None
    stage: str
    client: str
    bdm: str
    assigned_bdm: str
    comercial: str
    lane: str = ""
    days_pending: int = 0
    entered_at: datetime | None = None
    to_be_invoiced: bool = False


# ---------------------------------------------------------------- helpers


def _workdays_elapsed(start: date, end: date) -> int:
    """Mon–Fri days from ``start`` inclusive to ``end`` exclusive (same span idea as calendar days)."""
    if end <= start:
        return 0
    days = 0
    cursor = start
    one = timedelta(days=1)
    while cursor < end:
        if cursor.weekday() < 5:
            days += 1
        cursor += one
    return days


def _key(value: object) -> str:
    raw = str(value or "").strip().upper()
    raw = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return " ".join(raw.split())


def _num(value: object) -> float | None:
    if value is None:
        return None
    try:
        out = float(str(value).replace(",", "").strip()) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(out) else out


def _as_date(value: object) -> date | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    return None if pd.isna(parsed) else parsed.date()


def _as_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    return None if pd.isna(parsed) else parsed.to_pydatetime()


def _ratio(current: float | None, previous: float | None) -> float | None:
    from qct.modules.transport.api import ratio

    return ratio(current, previous)


def _month_key(day: date) -> tuple[int, int]:
    return day.year, day.month


def _prev_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def quickapp_stage(estado: object, invoicing_status: object) -> tuple[str, bool]:
    """QuickApp ``estado`` + ``invoicing_status`` → (stage, to_be_invoiced)."""
    state = _key(estado)
    invoicing = _key(invoicing_status)
    if "CANCEL" in state:
        return "canceled", False
    if state in {"ASIGNADO", "EN ESPERA"}:
        return "pending", False
    if state in {"EN TRANSITO"}:
        return "transit", False
    if state == "FINALIZADO":
        if invoicing == "INVOICED":
            return "invoiced", False
        return "delivered", invoicing == "TO BE INVOICED"
    return "pending", False


# ---------------------------------------------------------------- loaders


def primus_records(
    df: pd.DataFrame,
    *,
    today: date | None = None,
    name_lookup: dict[str, str] | None = None,
) -> list[ServiceRecord]:
    """Primus analytics frame → records (LTL / FTL only)."""
    prepared = prepare_brokerage_frame(df)
    if prepared.empty:
        return []
    as_of = today or date.today()
    lookup = name_lookup or {}
    if lookup:
        from services.finance_customer_quickbooks import lookup_catalog_value
    out: list[ServiceRecord] = []
    for row in prepared.to_dict("records"):
        line = str(row.get("linea") or "").strip().upper()
        if line not in PRIMUS_LINES:
            continue
        day = _as_date(row.get("book_date_iso"))
        if day is None:
            continue
        stage = _PRIMUS_STAGE.get(str(row.get("etapa") or ""))
        if stage is None:
            continue
        revenue = _num(row.get("bill_to_amount")) or 0.0
        profit = _num(row.get("profit_usd_actual"))
        if profit is None:
            cost = _num(row.get("cost_amount"))
            profit = (revenue - cost) if cost is not None and cost > 0 else None
        raw_client = str(row.get("third_party_name") or "").strip()
        client = (lookup_catalog_value(lookup, raw_client) if lookup else "") or raw_client
        out.append(
            ServiceRecord(
                source="Primus",
                line=line,
                service_date=day,
                revenue=revenue,
                gp=profit,
                stage=stage,
                client=client or "—",
                bdm=str(row.get("bdm") or "").strip(),
                assigned_bdm=str(row.get("assigned_bdm") or "").strip(),
                comercial=str(row.get("user_name") or "").strip(),
                lane=str(row.get("lane") or "").strip() if pd.notna(row.get("lane")) else "",
                # Workdays to today (same rule as QuickApp), not relative to max book date.
                days_pending=_workdays_elapsed(day, as_of),
                entered_at=_as_datetime(row.get("etapa_entered_at")),
            )
        )
    return out


_QUICKAPP_SQL = text(
    """
    SELECT fecha_solicitud, services_lines_name, estado, invoicing_status, row_payload,
           gp_usd, gp_pct
    FROM bi_smart_services_report_all
    WHERE services_lines_name IN ('FLORIDA LOCAL INLAND FREIGHT', 'INTERSTATE INLAND FREIGHT')
      AND fecha_solicitud IS NOT NULL
      AND fecha_solicitud::date >= :date_from
      AND fecha_solicitud::date <= :date_to
    """
)
_QUICKAPP_TOKEN_SQL = text("SELECT COUNT(*)::text || '-' || COALESCE(MAX(synced_at)::text, '') FROM bi_smart_services_report_all")
_QUICKAPP_CACHE: dict[tuple[str, str], tuple[str, float, list[dict[str, Any]]]] = {}
_QUICKAPP_TTL_S = 300


def load_quickapp_rows(date_from: date, date_to: date) -> list[dict[str, Any]]:
    """Raw QuickApp service rows for the range, cached until the ETL writes again."""
    from services.database import engine

    key = (date_from.isoformat(), date_to.isoformat())
    try:
        with engine.connect() as conn:
            token = str(conn.execute(_QUICKAPP_TOKEN_SQL).scalar() or "")
            cached = _QUICKAPP_CACHE.get(key)
            if cached and cached[0] == token and time.monotonic() - cached[1] < _QUICKAPP_TTL_S:
                return cached[2]
            rows = [dict(r) for r in conn.execute(_QUICKAPP_SQL, {"date_from": key[0], "date_to": key[1]}).mappings()]
    except Exception:
        return []
    _QUICKAPP_CACHE[key] = (token, time.monotonic(), rows)
    return rows


def quickapp_records(
    rows: Iterable[dict[str, Any]],
    *,
    today: date,
    name_lookup: dict[str, str] | None = None,
    bdm_lookup: dict[str, str] | None = None,
    assigned_lookup: dict[str, str] | None = None,
) -> list[ServiceRecord]:
    """BI Smart services rows → records (Dedicated / Transfer / Drayage)."""
    from services.brokerage_quotes_panel import resolve_quickapp_quote_service_line
    from services.finance_services_summary import (
        PAYLOAD_PRECIO_TOTAL,
        PAYLOAD_TIPO_SERVICIO,
        _payload_value,
        compute_quickapp_gp,
    )

    def lookup(table: dict[str, str] | None, name: str) -> str:
        if not table or not name:
            return ""
        from services.finance_customer_quickbooks import lookup_catalog_value

        return lookup_catalog_value(table, name)

    out: list[ServiceRecord] = []
    for row in rows:
        payload = row.get("row_payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        line = resolve_quickapp_quote_service_line(
            str(row.get("services_lines_name") or ""),
            str(_payload_value(payload, PAYLOAD_TIPO_SERVICIO) or ""),
        )
        day = _as_date(row.get("fecha_solicitud"))
        if not line or line not in LINES or day is None:
            continue
        stage, to_be_invoiced = quickapp_stage(
            row.get("estado") or _payload_value(payload, "Estado"),
            row.get("invoicing_status") or _payload_value(payload, "Invoicing status"),
        )
        raw_client = str(_payload_value(payload, "Empresa") or "").strip()
        catalog_name = lookup(name_lookup, raw_client)
        comercial = str(
            _payload_value(payload, "Business Developer Manager") or _payload_value(payload, "BDM") or ""
        ).strip()
        gp = _num(row.get("gp_usd"))
        if gp is None:
            gp, _ = compute_quickapp_gp(payload)
        out.append(
            ServiceRecord(
                source="QuickApp",
                line=line,
                service_date=day,
                revenue=_num(_payload_value(payload, PAYLOAD_PRECIO_TOTAL)) or 0.0,
                gp=gp,
                stage=stage,
                client=catalog_name or raw_client or "—",
                bdm=lookup(bdm_lookup, raw_client) if catalog_name else "",
                assigned_bdm=lookup(assigned_lookup, raw_client) if catalog_name else "",
                comercial=comercial,
                days_pending=_workdays_elapsed(day, today),
                to_be_invoiced=to_be_invoiced,
            )
        )
    return out


def filter_records(
    records: Iterable[ServiceRecord],
    *,
    mode: str = "ALL",
    comercial: str = "ALL",
    bdm: str = "ALL",
    assigned_bdm: str = "ALL",
    client: str = "ALL",
) -> list[ServiceRecord]:
    def active(value: str) -> str:
        value = str(value or "").strip()
        return "" if not value or value.upper() == "ALL" else value

    mode_f, rep_f, bdm_f, abdm_f, client_f = (active(v) for v in (mode, comercial, bdm, assigned_bdm, client))
    out = []
    for r in records:
        if mode_f and r.line != mode_f.upper():
            continue
        if rep_f and r.comercial != rep_f:
            continue
        if bdm_f and r.bdm != bdm_f:
            continue
        if abdm_f and r.assigned_bdm != abdm_f:
            continue
        if client_f and r.client != client_f:
            continue
        out.append(r)
    return out


# ---------------------------------------------------------------- aggregation


def _summary_gp_status(gp_pct: float | None, *, has_cost: bool) -> str | None:
    from qct.modules.transport.api import gp_status

    return gp_status(gp_pct, has_cost=has_cost)


def _summary_share_status(share: float | None) -> str | None:
    from qct.modules.transport.api import share_status

    return share_status(share)


def _gp_pct(records: list[ServiceRecord]) -> tuple[float | None, float | None]:
    """(GP $, GP %) over records that have a known GP; None when there are none."""
    known = [r for r in records if r.gp is not None and r.stage != "canceled"]
    if not known:
        return None, None
    gp = sum(r.gp for r in known if r.gp is not None)
    revenue = sum(r.revenue for r in known)
    return gp, (gp / revenue if revenue else None)


def _totals(records: list[ServiceRecord]) -> dict[str, Any]:
    billed = [r for r in records if r.stage != "canceled"]
    revenue = sum(r.revenue for r in billed)
    services = len(billed)
    gp_usd, gp_pct = _gp_pct(billed)
    return {
        "invoiced": revenue,
        "services": services,
        "avgAmount": (revenue / services) if services else None,
        "gpUsd": gp_usd,
        "gpPct": gp_pct,
    }


def _rank(
    records: list[ServiceRecord],
    key: str,
    *,
    empty_label: str,
    limit: int = TOP_LIMIT,
    by_count: bool = False,
) -> list[dict[str, Any]]:
    groups: dict[str, list[ServiceRecord]] = defaultdict(list)
    for r in records:
        if r.stage == "canceled":
            continue
        name = str(getattr(r, key) or "").strip()
        if key == "lane" and not name:
            continue
        groups[name or empty_label].append(r)
    rows = []
    for name, items in groups.items():
        totals = _totals(items)
        rows.append(
            {
                "name": name,
                "invoiced": totals["invoiced"],
                "services": totals["services"],
                "gpPct": totals["gpPct"],
                "gpStatus": _summary_gp_status(totals["gpPct"], has_cost=totals["gpUsd"] is not None),
            }
        )
    rows.sort(key=lambda x: (x["services"], x["invoiced"]) if by_count else (x["invoiced"], x["services"]), reverse=True)
    return rows[:limit]


def build_summary_from_records(
    records: list[ServiceRecord],
    *,
    year: int,
    month: int,
    today: date,
    previous_sync_at: datetime | None = None,
) -> dict[str, Any]:
    """Every Summary block from filtered records (year-to-date through ``year``-``month``)."""
    month_end = date(year, month, calendar.monthrange(year, month)[1])
    scope = [r for r in records if date(year, 1, 1) <= r.service_date <= month_end]
    # Open stages / pipeline: still-open services of any booked month through month_end.
    open_pool = [r for r in records if r.service_date <= month_end and r.stage in OPEN_STAGES]
    prev_y, prev_m = _prev_month(year, month)
    month_keys = [(year, m) for m in range(1, month + 1)]
    labels = [f"{MONTH_NAMES[m - 1]} {y}" for y, m in month_keys]
    is_current = (today.year, today.month) == (year, month)
    cutoff_day = today.day if is_current else calendar.monthrange(year, month)[1]

    by_month: dict[tuple[int, int], list[ServiceRecord]] = defaultdict(list)
    for r in records:
        by_month[_month_key(r.service_date)].append(r)

    cur = _totals(by_month[(year, month)])
    prev = _totals(by_month[(prev_y, prev_m)])
    ytd = _totals(scope)
    months_with_data = max(1, month)
    avg_monthly = ytd["invoiced"] / months_with_data

    open_recs = open_pool
    new_since_sync = 0
    closed_since_sync = 0
    if previous_sync_at is not None:
        new_since_sync = sum(1 for r in open_recs if r.entered_at is not None and r.entered_at > previous_sync_at)
        closed_since_sync = sum(
            1
            for r in scope
            if r.stage in {"invoiced", "canceled"}
            and r.entered_at is not None
            and r.entered_at > previous_sync_at
        )

    overall = {
        "invoiced": ytd["invoiced"],
        "services": ytd["services"],
        "avgMonthly": avg_monthly,
        "avgAmount": ytd["avgAmount"],
        "gpPct": ytd["gpPct"],
        "gpUsd": ytd["gpUsd"],
        "openPipeline": sum(r.revenue for r in open_recs),
        "openServices": len(open_recs),
        "newSinceSync": new_since_sync,
        # Signed: new open entries minus exits since last sync (for ▲ / = / ▼).
        "pipelineDeltaSinceSync": new_since_sync - closed_since_sync,
        "month": cur,
        "previousMonth": prev,
        "growth": {
            "invoiced": _ratio(cur["invoiced"], prev["invoiced"]),
            "services": _ratio(cur["services"], prev["services"]),
            # Avg Monthly card still shows Year Avg as the hero; its % compares the
            # selected month with the prior month (same as Invoiced growth).
            "avgMonthly": _ratio(cur["invoiced"], prev["invoiced"]),
            "avgAmount": _ratio(cur["avgAmount"], prev["avgAmount"]),
            "gpPp": (cur["gpPct"] - prev["gpPct"]) if cur["gpPct"] is not None and prev["gpPct"] is not None else None,
        },
        "yearAvg": {
            "invoiced": avg_monthly,
            "services": ytd["services"] / months_with_data,
            "avgAmount": ytd["avgAmount"],
            "gpPct": ytd["gpPct"],
        },
    }
    from qct.modules.transport.api import status_map, variation_status

    overall["growthStatus"] = status_map(overall["growth"])

    # Services By Stage: open = still open any booked month; invoiced / canceled = selected month only.
    stages = []
    for line in LINES:
        source = LINE_SOURCE[line]
        line_open = [r for r in open_pool if r.line == line]
        line_month = [r for r in by_month[(year, month)] if r.line == line]
        rows = []
        for stage in STAGES:
            items = [r for r in (line_month if stage in {"invoiced", "canceled"} else line_open) if r.stage == stage]
            note = None
            if stage == "pending" and items:
                note = {"kind": "oldestDays", "value": max(r.days_pending for r in items)}
            elif stage == "transit" and source == "Primus" and previous_sync_at is not None:
                note = {"kind": "newSinceSync", "value": sum(1 for r in items if r.entered_at and r.entered_at > previous_sync_at)}
            elif stage == "delivered" and items and source == "Primus":
                now = datetime.now(timezone.utc)
                ages = [(now - r.entered_at).total_seconds() / 86400 for r in items if r.entered_at]
                if ages:
                    note = {"kind": "avgDays", "value": round(sum(ages) / len(ages), 1)}
            elif stage == "delivered" and source == "QuickApp":
                note = {"kind": "toBeInvoiced", "value": sum(1 for r in items if r.to_be_invoiced)}
            rows.append(
                {
                    "stage": stage,
                    "label": STAGE_LABELS[source][stage],
                    "count": len(items),
                    "amount": sum(r.revenue for r in items),
                    "note": note,
                }
            )
        open_rows = [x for x in rows if x["stage"] in OPEN_STAGES]
        waiting = sum(1 for r in line_open if r.stage == "pending" and r.days_pending > WAITING_DAYS)
        stages.append(
            {
                "line": line,
                "source": source,
                "openAmount": sum(x["amount"] for x in open_rows),
                "openCount": sum(x["count"] for x in open_rows),
                "waitingOverDays": WAITING_DAYS,
                "waitingCount": waiting,
                "stages": rows,
            }
        )

    # Service Lines + day by day for the selected month vs the month before.
    days_cur = calendar.monthrange(year, month)[1]
    days_prev = calendar.monthrange(prev_y, prev_m)[1]

    def cumulative(items: list[ServiceRecord], days: int) -> list[float]:
        per_day = [0.0] * days
        for r in items:
            if r.stage != "canceled":
                per_day[r.service_date.day - 1] += r.revenue
        total, out = 0.0, []
        for value in per_day:
            total += value
            out.append(round(total, 2))
        return out

    line_rows = []
    for line in LINES:
        items = [r for r in scope if r.line == line]
        totals = _totals(items)
        cur_line = [r for r in by_month[(year, month)] if r.line == line]
        prev_line = [r for r in by_month[(prev_y, prev_m)] if r.line == line]
        cur_cum = cumulative(cur_line, days_cur)[:cutoff_day]
        prev_cum = cumulative(prev_line, days_prev)
        prev_same = prev_cum[min(cutoff_day, days_prev) - 1] if prev_cum else 0.0
        line_rows.append(
            {
                "line": line,
                "source": LINE_SOURCE[line],
                "invoiced": totals["invoiced"],
                "share": (totals["invoiced"] / ytd["invoiced"]) if ytd["invoiced"] else 0.0,
                "services": totals["services"],
                "avgMonthly": totals["invoiced"] / months_with_data,
                "avgAmount": totals["avgAmount"],
                "gpUsd": totals["gpUsd"],
                "gpPct": totals["gpPct"],
                "gpStatus": _summary_gp_status(totals["gpPct"], has_cost=totals["gpUsd"] is not None),
                "hasCost": totals["gpUsd"] is not None,
                "monthGrowth": _ratio(_totals(cur_line)["invoiced"], _totals(prev_line)["invoiced"]),
                "daily": {
                    "current": cur_cum,
                    "previous": prev_cum,
                    "total": cur_cum[-1] if cur_cum else 0.0,
                    "previousSameDay": prev_same,
                    "pace": _ratio(cur_cum[-1] if cur_cum else 0.0, prev_same),
                },
            }
        )
        line_rows[-1]["shareStatus"] = _summary_share_status(line_rows[-1]["share"])
        line_rows[-1]["monthGrowthStatus"] = variation_status(line_rows[-1]["monthGrowth"])
        line_rows[-1]["daily"]["paceStatus"] = variation_status(line_rows[-1]["daily"]["pace"])
    total_cur = sum(x["daily"]["total"] for x in line_rows)
    total_prev_same = sum(x["daily"]["previousSameDay"] for x in line_rows)
    lines_total = {
        "invoiced": ytd["invoiced"],
        "services": ytd["services"],
        "avgMonthly": avg_monthly,
        "avgAmount": ytd["avgAmount"],
        "gpUsd": ytd["gpUsd"],
        "gpPct": ytd["gpPct"],
        "monthGrowth": overall["growth"]["invoiced"],
        "monthGrowthStatus": variation_status(overall["growth"]["invoiced"]),
        "dailyTotal": total_cur,
        "dailyPace": _ratio(total_cur, total_prev_same),
    }
    lines_total["dailyPaceStatus"] = variation_status(lines_total["dailyPace"])

    # Revenue & GP By Month and Month Over Month.
    monthly_revenue, monthly_services, monthly_gp = [], [], []
    mom: dict[str, dict[str, list[float | None]]] = {line: {"revenue": [], "gp": [], "services": []} for line in LINES}
    for key in month_keys:
        totals = _totals(by_month[key])
        monthly_revenue.append(totals["invoiced"])
        monthly_services.append(totals["services"])
        monthly_gp.append(totals["gpPct"])
        for line in LINES:
            lt = _totals([r for r in by_month[key] if r.line == line])
            mom[line]["revenue"].append(lt["invoiced"])
            mom[line]["services"].append(lt["services"])
            mom[line]["gp"].append(lt["gpUsd"])

    def tops_block(recs: list[ServiceRecord]) -> dict[str, Any]:
        return {
            "clients": _rank(recs, "client", empty_label="—"),
            "lanes": _rank([r for r in recs if r.source == "Primus"], "lane", empty_label="—", by_count=True),
            "bdms": _rank(recs, "bdm", empty_label="Unassigned"),
            "assignedBdms": _rank(recs, "assigned_bdm", empty_label="Unassigned"),
        }

    tops_all = tops_block(scope)
    tops_by_line: dict[str, Any] = {"ALL": tops_all}
    for line in LINES:
        tops_by_line[line] = tops_block([r for r in scope if r.line == line])

    from qct.modules.transport.api import month_over_month_extras, monthly_trend

    mom_extras = month_over_month_extras(mom)
    return {
        "period": {
            "year": year,
            "month": month,
            "monthLabel": f"{MONTH_NAMES[month - 1]} {year}",
            "previousMonthLabel": f"{MONTH_NAMES[prev_m - 1]} {prev_y}",
            "ytdLabel": f"Jan to {MONTH_NAMES[month - 1]} {year}",
            "isCurrentMonth": is_current,
            "dayCutoff": cutoff_day,
        },
        "overall": overall,
        "stages": stages,
        "lines": {"rows": line_rows, "total": lines_total},
        "monthly": {
            "labels": labels,
            "revenue": monthly_revenue,
            "services": monthly_services,
            "gpPct": monthly_gp,
            "partialLast": is_current,
            "trendRevenue": monthly_trend(monthly_revenue, month_keys, today=today),
            "trendServices": monthly_trend([float(value) for value in monthly_services], month_keys, today=today),
        },
        "tops": tops_all,
        "topsByLine": tops_by_line,
        "monthOverMonth": {"labels": labels, "lines": mom, **mom_extras},
    }


def build_transport_summary_panel(
    primus_df: pd.DataFrame,
    *,
    year: int,
    month: int,
    mode: str = "ALL",
    comercial: str = "ALL",
    bdm: str = "ALL",
    assigned_bdm: str = "ALL",
    client: str = "ALL",
    today: date | None = None,
) -> dict[str, Any]:
    """Load QuickApp rows, merge with the cached Primus frame and build the Summary payload."""
    from services.brokerage_analysis import get_previous_sync_at
    from services.finance_customer_quickbooks import (
        load_customer_assigned_bdm_lookup,
        load_customer_bdm_lookup,
        load_customer_name_spelling_lookup,
    )

    today = today or date.today()
    try:
        name_lookup = load_customer_name_spelling_lookup()
        bdm_lookup = load_customer_bdm_lookup()
        assigned_lookup = load_customer_assigned_bdm_lookup()
    except Exception:
        name_lookup, bdm_lookup, assigned_lookup = {}, {}, {}

    # Prior calendar year catches lingering open loads; Dec prior year covers January growth.
    range_from = date(year - 1, 1, 1)
    range_to = date(year, month, calendar.monthrange(year, month)[1])

    records = primus_records(primus_df, today=today, name_lookup=name_lookup)
    records += quickapp_records(
        load_quickapp_rows(range_from, range_to),
        today=today,
        name_lookup=name_lookup,
        bdm_lookup=bdm_lookup,
        assigned_lookup=assigned_lookup,
    )
    records = [r for r in records if range_from <= r.service_date <= range_to]
    records = filter_records(records, mode=mode, comercial=comercial, bdm=bdm, assigned_bdm=assigned_bdm, client=client)

    previous_sync = get_previous_sync_at()
    if previous_sync is not None and previous_sync.tzinfo is None:
        previous_sync = previous_sync.replace(tzinfo=timezone.utc)
    payload = build_summary_from_records(records, year=year, month=month, today=today, previous_sync_at=previous_sync)
    payload["generatedAt"] = datetime.now(timezone.utc).isoformat()
    return payload
