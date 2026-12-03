"""Operational Overview — hour by hour view of today's warehouse shift (Miami time).

Sources:
- ``analytics.overview_order_line``: current status per order plus ORDER / PICKING / DESPATCH times.
- ``analytics.overview_snapshot_status``: order count per status at each hourly ETL cut
  (status evolution and the Picked queue per hour).
- ``staging.mintsoft_order_line`` + ``analytics.overview_order_line``: arrivals on the same weekday last week.

Mintsoft does not send a Packed timestamp. Orders still in PACKED use
LASTUPDATED (last status change) as the packed hour. Printed has no event time.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.modules.warehouse.api import (
    board_totals,
    combined_delta,
    merge_status_deltas,
    must_ship_not_started_flag,
    series_peaks,
)
from services.database import engine
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ORDERS_NEW
from services.operational_overview_metrics import (
    OPERATIONAL_OVERVIEW_STATUS_ORDER,
    OPERATIONAL_TZ,
    PRIORITY_TIER_ORDER,
    _STATUS_AVG_METRIC,
    _as_operational_datetime,
    compute_priority,
    parse_duration_text,
    shift_to_operational_time,
)

SHIFT_START_HOUR = 6
SHIFT_END_HOUR = 22
IDLE_THRESHOLD_MINUTES = 30

_UNPROCESSED = ("FRAUDRISK", "ONBACKORDER", "NEW", "PRINTED", "AWAITINGPICKING")
_IN_PROCESS = ("PICKINGSTARTED", "PICKED")
_READY_TO_SHIP = ("PACKED",)
_FINISHED = ("DESPATCHED",)
_TRACKED = frozenset(OPERATIONAL_OVERVIEW_STATUS_ORDER)
_MUST_SHIP_TODAY = frozenset({"Priority Urgent", "Priority 1"})

# Queues that can hold orders back, and the step that clears each one.
_QUEUE_NEXT_STEP: dict[str, str] = {
    "AWAITINGPICKING": "PICKINGSTARTED",
    "PICKED": "PACKED",
    "PACKED": "DESPATCHED",
}

_ORDERS_SQL = text(
    """
    SELECT
        UPPER(TRIM("ORDER_STATUS_NAME")) AS status_name,
        UPPER(TRIM(COALESCE("CLIENTSHORTNAME", ''))) AS client_shortname,
        TRIM("ORDERNUMBER") AS order_number,
        "ORDERDATE" AS order_date,
        "REQUIREDDELIVERYDATE" AS required_delivery_date,
        "REQUIREDDESPATCHDATE" AS required_despatch_date,
        "WAITINGTIME" AS waitingtime,
        "PICKINGTIME" AS pickingtime,
        "PACKINGTIME" AS packingtime,
        "PICKINGSTARTTIME" AS picking_start_time,
        "PICKINGFINISHTIME" AS picking_finish_time,
        "PICKINGUSER" AS picking_user,
        "DESPATCHDATE" AS despatch_date,
        "LASTUPDATED" AS last_updated
    FROM analytics.overview_order_line
    WHERE "ORDER_STATUS_NAME" IS NOT NULL
      AND TRIM("ORDER_STATUS_NAME") <> ''
      AND "ORDERNUMBER" IS NOT NULL
      AND TRIM("ORDERNUMBER") <> ''
    """
)

_STATUS_SNAPSHOTS_BY_CLIENT_SQL = text(
    """
    SELECT r.captured_at,
           UPPER(TRIM(COALESCE(s.client_shortname, ''))) AS client_shortname,
           UPPER(TRIM(s.status)) AS status,
           SUM(s.order_count)::int AS order_count
    FROM analytics.overview_snapshot_run r
    JOIN analytics.overview_snapshot_status s ON s.snapshot_run_id = r.id
    WHERE r.captured_at >= :start_utc
      AND r.captured_at < :end_utc
      AND (:client = '' OR UPPER(TRIM(COALESCE(s.client_shortname, ''))) = :client)
    GROUP BY r.captured_at, 2, 3
    ORDER BY r.captured_at
    """
)

_STATUS_SNAPSHOTS_SQL = text(
    """
    SELECT r.captured_at, s.status, SUM(s.order_count)::int AS order_count
    FROM analytics.overview_snapshot_run r
    JOIN analytics.overview_snapshot_status s ON s.snapshot_run_id = r.id
    WHERE r.captured_at >= :start_utc
      AND r.captured_at < :end_utc
      AND (:client = '' OR s.client_shortname = :client)
    GROUP BY r.captured_at, s.status
    ORDER BY r.captured_at
    """
)

# Orders move from analytics.overview_order_line to staging.mintsoft_order_line once synced there,
# so last week's arrivals are read from both tables (distinct order numbers).
_LAST_WEEK_LIST_SQL = text(
    """
    SELECT DISTINCT TRIM(order_number) AS order_number, order_date
    FROM staging.mintsoft_order_line
    WHERE order_date >= :start_raw
      AND order_date < :end_raw
      AND order_number IS NOT NULL
      AND (:client = '' OR UPPER(TRIM(COALESCE(client_short_name, ''))) = :client)
    """
)

_LAST_SYNC_SQL = text(
    """
    SELECT finished_at
    FROM etl_sync_run
    WHERE pipeline = :pipeline AND status = 'success'
    ORDER BY finished_at DESC NULLS LAST
    LIMIT 1
    """
)


# --- helpers -----------------------------------------------------------------


def _ops(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return _as_operational_datetime(value)
    return None


def _group_of(status: str) -> str:
    if status in _UNPROCESSED:
        return "unprocessed"
    if status in _IN_PROCESS:
        return "in_process"
    if status in _READY_TO_SHIP:
        return "ready_to_ship"
    return "finished"


def _priority_of(raw: dict[str, Any], *, today: date | None = None) -> str:
    from services.operational_overview_metrics import parse_mintsoft_timestamp

    req_delivery = raw.get("required_delivery_date")
    req_despatch = raw.get("required_despatch_date")
    return compute_priority(
        {
            "client_shortname": raw.get("client_shortname"),
            "requireddeliverydate": (
                parse_mintsoft_timestamp(req_delivery) if isinstance(req_delivery, datetime) else None
            ),
            "requireddespatchdate": (
                parse_mintsoft_timestamp(req_despatch) if isinstance(req_despatch, datetime) else None
            ),
        },
        today=today,
    )


def _invalid_picking_counts(raw_rows: list[dict[str, Any]], *, today: date) -> tuple[int, int]:
    """Despatched orders missing a picking start or finish, and how many of those must ship today.

    An order counts once. Any line without both picking times makes the order invalid,
    matching the finished-section card.
    """
    priority_by_order: dict[str, str] = {}
    invalid: set[str] = set()
    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        number = str(raw.get("order_number") or "").strip()
        if status != "DESPATCHED" or not number:
            continue
        priority_by_order.setdefault(number, _priority_of(raw, today=today))
        if not raw.get("picking_start_time") or not raw.get("picking_finish_time"):
            invalid.add(number)
    must_ship = sum(1 for number in invalid if priority_by_order.get(number) in _MUST_SHIP_TODAY)
    return len(invalid), must_ship


def _dedupe_orders(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per order number (first row wins), tracked statuses only."""
    seen: set[str] = set()
    orders: list[dict[str, Any]] = []
    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        number = str(raw.get("order_number") or "").strip()
        if status not in _TRACKED or not number or number in seen:
            continue
        seen.add(number)
        orders.append({**raw, "status_name": status, "order_number": number})
    return orders


def _avg_hours(rows: list[dict[str, Any]], field: str) -> float | None:
    values = [parse_duration_text(row.get(field)) for row in rows]
    valid = [value for value in values if value is not None]
    return round(sum(valid) / len(valid), 3) if valid else None


def _hour_label(hour: int) -> str:
    return f"{hour:02d}:00"


# --- pure computation ---------------------------------------------------------


_STAGE_ORDER = ("unprocessed", "in_process", "ready_to_ship")


def _stage_of(status: str) -> str | None:
    if status in _UNPROCESSED:
        return "unprocessed"
    if status in _IN_PROCESS:
        return "in_process"
    if status in _READY_TO_SHIP:
        return "ready_to_ship"
    return None


def _cut_key(value: datetime) -> str:
    return value.astimezone(OPERATIONAL_TZ).replace(microsecond=0).isoformat()


def _oldest_packed_minutes(rows: list[dict[str, Any]], as_of: datetime) -> int | None:
    """Longest time a still-packed order has been in Packed.

    Mintsoft has no packed timestamp. LASTUPDATED is the last status change
    and stands in for the moment the order became Packed.
    """
    ages: list[int] = []
    for order in rows:
        if order.get("status_name") != "PACKED":
            continue
        moment = _ops(order.get("last_updated"))
        if moment is None:
            continue
        ages.append(max(0, int((as_of - moment).total_seconds() // 60)))
    return max(ages) if ages else None


def _status_deltas_by_tier(
    orders_by_tier: dict[str, list[dict[str, Any]]],
    *,
    previous_count: int | None,
    previous_cut: datetime | None,
) -> dict[str, int | None]:
    """How the count of one status moved inside each priority since the last cut.

    The snapshot is client + status, not priority. When the status sits in one
    priority the delta is exact. When it is split, orders still here whose
    LASTUPDATED is at or before the cut stayed in that priority, and orders
    touched after the cut are the ones that entered it.
    """
    tiers = list(orders_by_tier)
    if previous_count is None or previous_cut is None:
        return {tier: None for tier in tiers}

    current_total = sum(len(rows) for rows in orders_by_tier.values())
    client_delta = current_total - previous_count
    if len(tiers) == 1:
        return {tiers[0]: client_delta}

    def entered(order: dict[str, Any]) -> bool:
        moment = _ops(order.get("last_updated"))
        return moment is not None and moment > previous_cut

    entrants = {
        tier: sum(1 for order in rows if entered(order)) for tier, rows in orders_by_tier.items()
    }
    stayers = {tier: len(orders_by_tier[tier]) - entrants[tier] for tier in tiers}
    stayers_all = sum(stayers.values())
    left = previous_count - stayers_all
    if left < 0 or stayers_all == 0:
        # LASTUPDATED moved without a reliable status change, or every order
        # currently here is new. Keep the client movement on one card so the
        # pieces still add up to the real change.
        if client_delta == 0:
            return {tier: 0 for tier in tiers}
        fullest = max(tiers, key=lambda tier: (len(orders_by_tier[tier]), tier))
        return {tier: client_delta if tier == fullest else 0 for tier in tiers}
    if left == 0:
        return entrants

    raw = {tier: left * (stayers[tier] / stayers_all) for tier in tiers}
    floors = {tier: int(raw[tier]) for tier in tiers}
    remainder = left - sum(floors.values())
    by_fraction = sorted(tiers, key=lambda tier: (raw[tier] - floors[tier], stayers[tier]), reverse=True)
    for tier in by_fraction[:remainder]:
        floors[tier] += 1
    return {tier: entrants[tier] - floors[tier] for tier in tiers}


def _priority_board(
    orders: list[dict[str, Any]],
    *,
    today: date,
    as_of: datetime,
    previous_cut: datetime | None,
    snapshots_by_client: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Clients × priority × stage, with the Mintsoft statuses inside each cell.

    ``syncDelta`` is how many orders entered (positive) or left (negative) that
    cell since the previous cut. ``oldestPackedMinutes`` is the longest a
    Packed order in the cell has been ready.
    """
    previous: dict[tuple[str, str], int] | None = None
    if previous_cut is not None and snapshots_by_client is not None:
        previous = {}
        wanted = _cut_key(previous_cut)
        for row in snapshots_by_client:
            captured = _ops(row.get("captured_at"))
            if captured is None or _cut_key(captured) != wanted:
                continue
            client = str(row.get("client_shortname") or "").strip().upper()
            status = str(row.get("status") or "").strip().upper()
            previous[(client, status)] = int(row.get("order_count") or 0)

    by_client: dict[str, list[dict[str, Any]]] = {}
    shipped: dict[tuple[str, str], int] = {}
    for order in orders:
        client = str(order.get("client_shortname") or "").strip().upper()
        if not client:
            continue
        status = order["status_name"]
        tier = _priority_of(order, today=today)
        if status == "DESPATCHED":
            despatch_dt = _ops(order.get("despatch_date"))
            if despatch_dt is not None and despatch_dt.date() == today:
                shipped[(client, tier)] = shipped.get((client, tier), 0) + 1
            continue
        by_client.setdefault(client, []).append(order)

    clients: list[dict[str, Any]] = []
    for client, client_orders in by_client.items():
        orders_by_tier: dict[str, list[dict[str, Any]]] = {tier: [] for tier in PRIORITY_TIER_ORDER}
        for order in client_orders:
            orders_by_tier[_priority_of(order, today=today)].append(order)
        status_tiers: dict[str, dict[str, list[dict[str, Any]]]] = {}
        for tier, tier_rows in orders_by_tier.items():
            for order in tier_rows:
                status_tiers.setdefault(order["status_name"], {}).setdefault(tier, []).append(order)
        status_delta: dict[tuple[str, str], int | None] = {}
        for status, by_tier in status_tiers.items():
            previous_count = None if previous is None else previous.get((client, status), 0)
            for tier, delta in _status_deltas_by_tier(
                by_tier, previous_count=previous_count, previous_cut=previous_cut
            ).items():
                status_delta[(tier, status)] = delta

        tiers_out = []
        must_ship = 0
        not_started = 0
        for tier in PRIORITY_TIER_ORDER:
            tier_orders = orders_by_tier[tier]
            if tier in _MUST_SHIP_TODAY:
                must_ship += len(tier_orders)
                not_started += sum(1 for order in tier_orders if order["status_name"] in _UNPROCESSED)
            stages = []
            for stage in _STAGE_ORDER:
                stage_statuses = [status for status in OPERATIONAL_OVERVIEW_STATUS_ORDER if _stage_of(status) == stage]
                statuses = []
                stage_count = 0
                for status in stage_statuses:
                    count = sum(1 for order in tier_orders if order["status_name"] == status)
                    if not count:
                        continue
                    stage_count += count
                    statuses.append(
                        {
                            "status": status,
                            "count": count,
                            "syncDelta": status_delta.get((tier, status)),
                        }
                    )
                stage_deltas = [row["syncDelta"] for row in statuses]
                stages.append(
                    {
                        "stage": stage,
                        "count": stage_count,
                        "syncDelta": (
                            None
                            if not stage_deltas or any(item is None for item in stage_deltas)
                            else sum(stage_deltas)
                        ),
                        "oldestPackedMinutes": _oldest_packed_minutes(tier_orders, as_of)
                        if stage == "ready_to_ship"
                        else None,
                        "statuses": statuses,
                    }
                )
            tiers_out.append(
                {
                    "key": tier,
                    "count": len(tier_orders),
                    "shippedToday": shipped.get((client, tier), 0),
                    "stages": stages,
                }
            )
        must_rows = [
            row
            for tier in tiers_out
            if tier["key"] in _MUST_SHIP_TODAY
            for stage in tier["stages"]
            for row in stage["statuses"]
        ]
        must_statuses = merge_status_deltas(must_rows)
        clients.append(
            {
                "client": client,
                "openOrders": len(client_orders),
                "mustShipToday": must_ship,
                "mustShipNotStarted": not_started,
                "mustShipNotStartedFlag": must_ship_not_started_flag(not_started),
                "mustShipSyncDelta": combined_delta([row["syncDelta"] for row in must_statuses]),
                "mustShipStatuses": must_statuses,
                "tiers": tiers_out,
            }
        )
    clients.sort(key=lambda row: (-row["mustShipToday"], -row["openOrders"], row["client"]))
    must_ship_shipped = sum(
        count for ( _client, tier), count in shipped.items() if tier in _MUST_SHIP_TODAY
    )
    return {
        "previousCut": previous_cut.astimezone(OPERATIONAL_TZ).strftime("%H:%M") if previous_cut else None,
        "mustShipShippedToday": must_ship_shipped,
        "clients": clients,
        "boardTotals": board_totals(clients),
    }


def compute_hourly_view(
    raw_rows: list[dict[str, Any]],
    *,
    as_of: datetime,
    status_snapshots: list[dict[str, Any]] | None = None,
    status_snapshots_by_client: list[dict[str, Any]] | None = None,
    last_week_arrivals: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Build the hour-by-hour payload from current orders and today's snapshots.

    ``as_of`` is the time the data reflects (last successful sync), in Miami time.
    ``status_snapshots`` rows: ``{"captured_at": datetime, "status": str, "order_count": int}``.
    """
    as_of = as_of.astimezone(OPERATIONAL_TZ)
    today: date = as_of.date()
    current_hour = as_of.hour
    orders = _dedupe_orders(raw_rows)

    arrived = {hour: 0 for hour in range(24)}
    picking_started = {hour: 0 for hour in range(24)}
    picking_finished = {hour: 0 for hour in range(24)}
    despatched = {hour: 0 for hour in range(24)}
    packed = {hour: 0 for hour in range(24)}
    users_by_hour: dict[int, set[str]] = {hour: set() for hour in range(24)}

    pickers: dict[str, dict[str, Any]] = {}

    def picker(name: str) -> dict[str, Any]:
        return pickers.setdefault(
            name,
            {"user": name, "ordersToday": 0, "lastActivity": None, "current": None},
        )

    for order in orders:
        order_dt = _ops(order.get("order_date"))
        start_dt = _ops(order.get("picking_start_time"))
        finish_dt = _ops(order.get("picking_finish_time"))
        despatch_dt = _ops(order.get("despatch_date"))
        packed_dt = _ops(order.get("last_updated"))
        user = str(order.get("picking_user") or "").strip()
        status = order["status_name"]

        if order_dt and order_dt.date() == today:
            arrived[order_dt.hour] += 1
        if despatch_dt and despatch_dt.date() == today:
            despatched[despatch_dt.hour] += 1
        # Mintsoft has no packed timestamp. While the order is still PACKED,
        # LASTUPDATED is the last status change and stands in for that hour.
        if status == "PACKED" and packed_dt and packed_dt.date() == today:
            packed[packed_dt.hour] += 1
        if start_dt and start_dt.date() == today:
            picking_started[start_dt.hour] += 1
            if user:
                users_by_hour[start_dt.hour].add(user)
        if finish_dt and finish_dt.date() == today:
            picking_finished[finish_dt.hour] += 1
            if user:
                users_by_hour[finish_dt.hour].add(user)

        if not user:
            continue
        touched_today = any(dt and dt.date() == today for dt in (start_dt, finish_dt))
        if status == "PICKINGSTARTED" and start_dt:
            entry = picker(user)
            current = entry["current"]
            if current is None or start_dt > current["startedAt"]:
                entry["current"] = {"orderNumber": order["order_number"], "startedAt": start_dt}
        elif touched_today:
            entry = picker(user)
        else:
            continue
        if finish_dt and finish_dt.date() == today:
            entry["ordersToday"] += 1
        for dt in (start_dt, finish_dt):
            if dt and dt.date() == today and (entry["lastActivity"] is None or dt > entry["lastActivity"]):
                entry["lastActivity"] = dt

    # Status flow ----------------------------------------------------------------
    by_status: dict[str, list[dict[str, Any]]] = {status: [] for status in OPERATIONAL_OVERVIEW_STATUS_ORDER}
    for order in orders:
        by_status[order["status_name"]].append(order)

    snapshots_by_status: dict[str, list[tuple[datetime, int]]] = {}
    cut_times: list[datetime] = []
    for snap in status_snapshots or []:
        captured = _ops(snap.get("captured_at"))
        if captured is None or captured.date() != today:
            continue
        snapshots_by_status.setdefault(str(snap["status"]).upper(), []).append(
            (captured, int(snap.get("order_count") or 0))
        )
        if captured not in cut_times:
            cut_times.append(captured)
    cut_times.sort()

    def status_history(status: str) -> list[dict[str, Any]]:
        counts = dict(snapshots_by_status.get(status, []))
        return [{"at": cut.strftime("%H:%M"), "count": counts.get(cut, 0)} for cut in cut_times]

    active_hours = [
        hour
        for counter in (arrived, picking_started, picking_finished, packed, despatched)
        for hour, count in counter.items()
        if count
    ]
    start_hour = min([SHIFT_START_HOUR, *active_hours]) if active_hours else SHIFT_START_HOUR
    hours = list(range(start_hour, SHIFT_END_HOUR + 1))

    despatched_today = sum(despatched.values())
    cumulative = 0
    despatch_history = []
    for hour in hours:
        if hour > current_hour:
            break
        cumulative += despatched[hour]
        despatch_history.append({"at": _hour_label(hour), "count": cumulative})

    status_flow = []
    for status in OPERATIONAL_OVERVIEW_STATUS_ORDER:
        rows = by_status[status]
        if status == "DESPATCHED":
            count = despatched_today
            history = despatch_history
            previous = history[-2]["count"] if len(history) >= 2 else None
            # Already despatched: they are not part of the open must-ship-today set.
            must_ship = 0
        else:
            count = len(rows)
            history = status_history(status)
            previous = history[-2]["count"] if len(history) >= 2 else None
            must_ship = sum(
                1 for row in rows if _priority_of(row, today=today) in _MUST_SHIP_TODAY
            )
        metric = _STATUS_AVG_METRIC.get(status)
        status_flow.append(
            {
                "status": status,
                "group": _group_of(status),
                "count": count,
                "previousCount": previous,
                "history": history,
                "avgHours": _avg_hours(rows, metric) if metric else None,
                "avgMetric": metric,
                "mustShipToday": must_ship,
            }
        )

    # Priority of open orders ------------------------------------------------------
    open_orders = [order for order in orders if order["status_name"] != "DESPATCHED"]
    open_statuses = [status for status in OPERATIONAL_OVERVIEW_STATUS_ORDER if status != "DESPATCHED"]
    tiers = {tier: 0 for tier in PRIORITY_TIER_ORDER}
    status_by_tier = {tier: {status: 0 for status in open_statuses} for tier in PRIORITY_TIER_ORDER}
    must_unprocessed = 0
    must_in_process = 0
    for order in open_orders:
        tier = _priority_of(order, today=today)
        tiers[tier] = tiers.get(tier, 0) + 1
        status_by_tier.setdefault(tier, {})
        status_name = order["status_name"]
        status_by_tier[tier][status_name] = status_by_tier[tier].get(status_name, 0) + 1
        if tier in _MUST_SHIP_TODAY:
            if status_name in _UNPROCESSED:
                must_unprocessed += 1
            else:
                must_in_process += 1
    for order in orders:
        if order["status_name"] != "DESPATCHED":
            continue
        despatch_dt = _ops(order.get("despatch_date"))
        if despatch_dt is None or despatch_dt.date() != today:
            continue
        tier = _priority_of(order, today=today)
        counts = status_by_tier.setdefault(tier, {})
        counts["DESPATCHED"] = counts.get("DESPATCHED", 0) + 1
    invalid_picking, must_ship_invalid = _invalid_picking_counts(raw_rows, today=today)

    # Hour book ------------------------------------------------------------------
    picked_by_hour: dict[int, int] = {}
    for captured, count in sorted(snapshots_by_status.get("PICKED", [])):
        picked_by_hour[captured.hour] = count  # last cut inside the hour wins

    hour_rows = []
    for hour in hours:
        is_future = hour > current_hour
        hour_end = datetime(today.year, today.month, today.day, hour, tzinfo=OPERATIONAL_TZ) + timedelta(hours=1)
        open_at_end = None
        if not is_future:
            limit = min(hour_end, as_of)
            open_at_end = 0
            for order in orders:
                order_dt = _ops(order.get("order_date"))
                if order_dt is None or order_dt >= limit:
                    continue
                despatch_dt = _ops(order.get("despatch_date"))
                if order["status_name"] == "DESPATCHED" and (despatch_dt is None or despatch_dt < limit):
                    continue
                open_at_end += 1
        hour_rows.append(
            {
                "hour": hour,
                "label": _hour_label(hour),
                "isCurrent": hour == current_hour,
                "isFuture": is_future,
                "arrived": None if is_future else arrived[hour],
                "arrivedLastWeek": (
                    last_week_arrivals.get(hour, 0) if last_week_arrivals is not None else None
                ),
                "pickingStarted": None if is_future else picking_started[hour],
                "pickingFinished": None if is_future else picking_finished[hour],
                "despatched": None if is_future else despatched[hour],
                "packed": None if is_future else packed[hour],
                "net": None if is_future else arrived[hour] - despatched[hour],
                "openOrders": open_at_end,
                "inPicked": None if is_future else picked_by_hour.get(hour),
                "activePickers": None if is_future else len(users_by_hour[hour]),
            }
        )

    past_rows = [row for row in hour_rows if not row["isFuture"]]
    most_productive = None
    if past_rows and any(row["pickingFinished"] for row in past_rows):
        best = max(past_rows, key=lambda row: row["pickingFinished"] or 0)
        peak = max(past_rows, key=lambda row: row["despatched"] or 0)
        most_productive = {
            "hour": best["label"],
            "pickingFinished": best["pickingFinished"],
            "pickers": best["activePickers"],
            "perPicker": (
                round(best["pickingFinished"] / best["activePickers"], 1) if best["activePickers"] else None
            ),
            "peakDespatchHour": peak["label"] if peak["despatched"] else None,
            "peakDespatch": peak["despatched"] or 0,
            "series": [{"label": row["label"], "value": row["pickingFinished"] or 0} for row in past_rows],
        }

    # Bottleneck: queue holding the most order-hours right now ---------------------
    bottleneck = None
    best_score = 0.0
    for status, next_status in _QUEUE_NEXT_STEP.items():
        entry = next(item for item in status_flow if item["status"] == status)
        score = entry["count"] * (entry["avgHours"] or 0)
        if entry["count"] > 0 and score > best_score:
            best_score = score
            history = entry["history"]
            growth = entry["count"] - history[0]["count"] if history else None
            bottleneck = {
                "status": status,
                "nextStatus": next_status,
                "count": entry["count"],
                "avgHours": entry["avgHours"],
                "growthToday": growth,
                "sinceLabel": history[0]["at"] if history else None,
                "history": history,
            }

    # Pickers ----------------------------------------------------------------------
    picker_rows = []
    for entry in pickers.values():
        current = entry["current"]
        last = entry["lastActivity"]
        idle_minutes = None
        if current is not None:
            state = "active"
        else:
            idle_minutes = int((as_of - last).total_seconds() // 60) if last else None
            state = "idle" if idle_minutes is None or idle_minutes > IDLE_THRESHOLD_MINUTES else "recent"
        picker_rows.append(
            {
                "user": entry["user"],
                "state": state,
                "ordersToday": entry["ordersToday"],
                "currentOrder": current["orderNumber"] if current else None,
                "currentMinutes": (
                    max(int((as_of - current["startedAt"]).total_seconds() // 60), 0) if current else None
                ),
                "lastActivityAt": last.strftime("%H:%M") if last else None,
                "idleMinutes": idle_minutes,
            }
        )
    picker_rows.sort(key=lambda row: (-(row["ordersToday"] or 0), row["user"]))
    for index, row in enumerate(picker_rows, start=1):
        row["rank"] = index

    return {
        "date": today.isoformat(),
        "asOf": as_of.isoformat(),
        "currentHour": current_hour,
        "shift": {"startHour": start_hour, "endHour": SHIFT_END_HOUR},
        "idleThresholdMinutes": IDLE_THRESHOLD_MINUTES,
        "totals": {
            "arrivedToday": sum(arrived.values()),
            "openOrders": len(open_orders),
            "despatchedToday": despatched_today,
        },
        "statusFlow": status_flow,
        "cuts": [cut.strftime("%H:%M") for cut in cut_times],
        "priority": {
            "total": len(open_orders),
            "tiers": [
                {
                    "key": tier,
                    "count": tiers.get(tier, 0),
                    "statuses": [
                        {"status": status, "count": status_by_tier[tier].get(status, 0)}
                        for status in (*open_statuses, "DESPATCHED")
                        if status_by_tier[tier].get(status, 0) > 0
                    ],
                }
                for tier in PRIORITY_TIER_ORDER
            ],
            "mustShipToday": must_unprocessed + must_in_process,
            "mustShipUnprocessed": must_unprocessed,
            "mustShipInProcess": must_in_process,
            "invalidPicking": invalid_picking,
            "mustShipInvalidPicking": must_ship_invalid,
        },
        "priorityBoard": _priority_board(
            orders,
            today=today,
            as_of=as_of,
            previous_cut=cut_times[-2] if len(cut_times) >= 2 else None,
            snapshots_by_client=status_snapshots_by_client,
        ),
        "hours": hour_rows,
        "peaks": series_peaks(hour_rows),
        "mostProductive": most_productive,
        "bottleneck": bottleneck,
        "pickers": picker_rows,
    }


# --- DB loaders ----------------------------------------------------------------


def _day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day, tzinfo=OPERATIONAL_TZ)
    return start, start + timedelta(days=1)


def _load_last_week_arrivals(
    conn: Any,
    *,
    day: date,
    client: str,
    current_rows: list[dict[str, Any]],
) -> dict[int, int] | None:
    target = day - timedelta(days=7)
    start, end = _day_bounds_utc(target)
    by_order: dict[str, datetime] = {}
    try:
        # staging.mintsoft_order_line keeps Mintsoft wall-clock times (Miami + 5 h): read a
        # wide window and keep the exact day after shifting to Miami time below.
        list_rows = conn.execute(
            _LAST_WEEK_LIST_SQL,
            {
                "start_raw": start.replace(tzinfo=None) - timedelta(days=1),
                "end_raw": end.replace(tzinfo=None) + timedelta(days=1),
                "client": client,
            },
        ).mappings().all()
    except Exception:
        return None
    for row in list_rows:
        shifted = shift_to_operational_time(row["order_date"])
        if shifted and shifted.date() == target:
            by_order.setdefault(str(row["order_number"]), shifted)
    for row in current_rows:
        order_dt = _ops(row.get("order_date"))
        number = str(row.get("order_number") or "").strip()
        if order_dt and order_dt.date() == target and number:
            by_order.setdefault(number, order_dt)
    counts: dict[int, int] = {}
    for moment in by_order.values():
        counts[moment.hour] = counts.get(moment.hour, 0) + 1
    return counts


def build_operational_overview_hourly(
    *,
    client: str | None = None,
    eng: Engine | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    inputs = load_hourly_inputs(client=client, eng=eng, now=now)
    return view_from_inputs(inputs)


def view_from_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """Hour-by-hour payload from ``load_hourly_inputs`` (shared by the API and the email)."""
    payload = compute_hourly_view(
        inputs["raw_rows"],
        as_of=inputs["as_of"],
        status_snapshots=inputs["snapshots"],
        status_snapshots_by_client=inputs.get("status_snapshots_by_client"),
        last_week_arrivals=inputs["last_week"],
    )
    last_sync = inputs["last_sync"]
    payload["selectedClient"] = inputs["client"] or "All"
    payload["lastSyncAt"] = last_sync.isoformat() if isinstance(last_sync, datetime) else None
    return payload


def load_hourly_inputs(
    *,
    client: str | None = None,
    eng: Engine | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Read orders, today's status cuts and last week's arrivals for one client (or all)."""
    from services.warehouse_schema_requirements import (
        OPERATIONAL_OVERVIEW_SNAPSHOT,
        require_warehouse_relations,
    )

    db = eng or engine
    client_key = (client or "").strip().upper()
    if client_key == "ALL":
        client_key = ""
    require_warehouse_relations(db, OPERATIONAL_OVERVIEW_SNAPSHOT)

    with db.connect() as conn:
        raw_rows = [dict(row) for row in conn.execute(_ORDERS_SQL).mappings().all()]
        last_sync = conn.execute(_LAST_SYNC_SQL, {"pipeline": PIPELINE_MINTSOFT_ORDERS_NEW}).scalar()

        current = now or datetime.now(OPERATIONAL_TZ)
        as_of = _ops(last_sync) if isinstance(last_sync, datetime) else None
        if as_of is None or as_of.date() != current.astimezone(OPERATIONAL_TZ).date():
            as_of = current.astimezone(OPERATIONAL_TZ)
        day = as_of.date()

        if client_key:
            raw_rows = [row for row in raw_rows if row.get("client_shortname") == client_key]

        start, end = _day_bounds_utc(day)
        snapshots = [
            dict(row)
            for row in conn.execute(
                _STATUS_SNAPSHOTS_SQL,
                {"start_utc": start, "end_utc": end, "client": client_key},
            ).mappings().all()
        ]
        snapshots_by_client = [
            dict(row)
            for row in conn.execute(
                _STATUS_SNAPSHOTS_BY_CLIENT_SQL,
                {"start_utc": start, "end_utc": end, "client": client_key},
            ).mappings().all()
        ]
        last_week = _load_last_week_arrivals(conn, day=day, client=client_key, current_rows=raw_rows)

    return {
        "client": client_key,
        "raw_rows": raw_rows,
        "as_of": as_of,
        "snapshots": snapshots,
        "status_snapshots_by_client": snapshots_by_client,
        "last_week": last_week,
        "last_sync": last_sync,
    }
