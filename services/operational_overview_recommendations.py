"""Warehouse — what to work on next, from fixed rules (no AI).

Input: the raw order rows and the hour-by-hour view from ``operational_overview_hourly``.
Output: a short list of actions (worst first) and the orders to start with.

Rules:
- Only NEW, PRINTED and AWAITINGPICKING orders can be started. FRAUDRISK and ONBACKORDER
  are blocked until customer service clears them.
- Start order: priority (Urgent, P1, P2, P3), then the earliest required date, then the
  oldest order.
- The bottleneck is the queue holding the most order-hours (count × average time), as
  computed by the hourly view.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from services.operational_overview_hourly import (
    IDLE_THRESHOLD_MINUTES,
    _dedupe_orders,
    _ops,
    _priority_of,
)
from services.operational_overview_metrics import (
    OPERATIONAL_TZ,
    PRIORITY_TIER_ORDER,
    _date_in_operational_tz,
    _priority_reference_date,
    parse_mintsoft_timestamp,
)

START_LIST_SIZE = 10
LONG_PICK_MINUTES = 45

WORKABLE_STATUSES = ("AWAITINGPICKING", "PRINTED", "NEW")
BLOCKED_STATUSES = ("FRAUDRISK", "ONBACKORDER")
_MUST_SHIP_TODAY = frozenset({"Priority Urgent", "Priority 1"})
_TIER_RANK = {tier: index for index, tier in enumerate(PRIORITY_TIER_ORDER)}
_SEVERITY_RANK = {"high": 0, "medium": 1, "info": 2}

PRIORITY_SHORT = {
    "Priority Urgent": "Urgent",
    "Priority 1": "P1",
    "Priority 2": "P2",
    "Priority 3": "P3",
}

STATUS_LABELS = {
    "FRAUDRISK": "Fraud Risk",
    "ONBACKORDER": "On Backorder",
    "NEW": "New",
    "PRINTED": "Printed",
    "AWAITINGPICKING": "Awaiting Picking",
    "PICKINGSTARTED": "Picking Started",
    "PICKED": "Picked",
    "PACKED": "Packed",
    "DESPATCHED": "Despatched",
}


def format_duration(minutes: int | float | None) -> str:
    if minutes is None:
        return "-"
    total = max(int(round(minutes)), 0)
    if total < 60:
        return f"{total} min"
    hours, rest = divmod(total, 60)
    if hours >= 48:
        return f"{hours // 24} d {hours % 24} h"
    return f"{hours} h {rest:02d} min"


def format_hours(hours: float | None) -> str:
    return "-" if hours is None else format_duration(hours * 60)


def format_packed_wait(minutes: int | float | None) -> str:
    """Compact Packed wait, same shape as the Orders By Priority cards (8d 23h, 21h 25m)."""
    if minutes is None:
        return "-"
    total = max(int(minutes), 0)
    if total < 60:
        return f"{total}m"
    days, remainder = divmod(total, 1440)
    hours, mins = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {mins:02d}m" if mins else f"{hours}h"


def picker_name(user: str) -> str:
    """Email logins show only the part before @."""
    at = user.find("@")
    return user[:at] if at > 0 else user


def _due_date(order: dict[str, Any]) -> date | None:
    """REQ. DELIVERY for BENECASA, REQ. DESPATCH for everyone else (same rule as priority)."""
    record = {
        "client_shortname": order.get("client_shortname"),
        "requireddeliverydate": order.get("required_delivery_date"),
        "requireddespatchdate": order.get("required_despatch_date"),
    }
    reference = _priority_reference_date(record)
    if not isinstance(reference, datetime):
        return None
    return _date_in_operational_tz(parse_mintsoft_timestamp(reference))


def _waiting_minutes(order: dict[str, Any], as_of: datetime) -> int | None:
    order_dt = _ops(order.get("order_date"))
    if order_dt is None:
        return None
    return max(int((as_of - order_dt).total_seconds() // 60), 0)


def _plural(count: int, word: str, plural: str | None = None) -> str:
    return f"{count} {word if count == 1 else (plural or word + 's')}"


def _join_names(names: list[str], limit: int = 4) -> str:
    shown = names[:limit]
    text = ", ".join(shown)
    if len(names) > limit:
        text += f" and {len(names) - limit} more"
    return text


def build_recommendations(
    raw_rows: list[dict[str, Any]],
    view: dict[str, Any],
    *,
    as_of: datetime,
    limit: int = START_LIST_SIZE,
) -> dict[str, Any]:
    as_of = as_of.astimezone(OPERATIONAL_TZ)
    orders = _dedupe_orders(raw_rows)

    queue: list[dict[str, Any]] = []
    blocked_must: dict[str, int] = {status: 0 for status in BLOCKED_STATUSES}
    for order in orders:
        status = order["status_name"]
        if status not in WORKABLE_STATUSES and status not in BLOCKED_STATUSES:
            continue
        tier = _priority_of(order)
        if status in BLOCKED_STATUSES:
            if tier in _MUST_SHIP_TODAY:
                blocked_must[status] += 1
            continue
        order_dt = _ops(order.get("order_date"))
        due = _due_date(order)
        queue.append(
            {
                "orderNumber": order["order_number"],
                "client": order.get("client_shortname") or "",
                "priority": tier,
                "priorityShort": PRIORITY_SHORT.get(tier, tier),
                "status": status,
                "statusLabel": STATUS_LABELS.get(status, status),
                "waitingMinutes": _waiting_minutes(order, as_of),
                "dueDate": due.isoformat() if due else None,
                "_sort": (
                    _TIER_RANK.get(tier, len(_TIER_RANK)),
                    due or date.max,
                    order_dt or as_of,
                    order["order_number"],
                ),
            }
        )
    queue.sort(key=lambda row: row["_sort"])
    start_list = []
    for rank, row in enumerate(queue[:limit], start=1):
        start_list.append({**{k: v for k, v in row.items() if k != "_sort"}, "rank": rank})

    must_waiting = [row for row in queue if row["priority"] in _MUST_SHIP_TODAY]
    actions: list[dict[str, Any]] = []

    # 1. Orders that must ship today and nobody has started.
    if must_waiting:
        oldest = max((row["waitingMinutes"] or 0) for row in must_waiting)
        shown = min(len(must_waiting), limit)
        actions.append(
            {
                "kind": "must_ship",
                "severity": "high",
                "title": f"Start the {_plural(len(must_waiting), 'Urgent or P1 order')} not yet picked",
                "detail": (
                    f"They must ship today. The oldest has waited {format_duration(oldest)}. "
                    f"The first {shown} are at the top of the list below."
                ),
            }
        )

    # 2. Packed orders that must leave today only need despatch.
    packed_must = next(
        (int(item.get("mustShipToday") or 0) for item in view.get("statusFlow") or [] if item.get("status") == "PACKED"),
        0,
    )
    if packed_must:
        actions.append(
            {
                "kind": "packed_must_ship",
                "severity": "high",
                "title": f"Despatch the {_plural(packed_must, 'packed order')} that must ship today",
                "detail": "They are already packed. Only despatch is left.",
            }
        )

    # 3. Bottleneck queue.
    bottleneck = view.get("bottleneck")
    if bottleneck:
        count = int(bottleneck["count"])
        avg = format_hours(bottleneck.get("avgHours"))
        growth = bottleneck.get("growthToday")
        since = bottleneck.get("sinceLabel")
        growth_text = (
            f" The queue grew by {growth} since {since}." if growth and growth > 0 and since else ""
        )
        status = bottleneck["status"]
        if status == "PICKED":
            title = "Pack before opening new picks"
            detail = f"{_plural(count, 'order is', 'orders are')} picked and waiting for packing, {avg} on average."
        elif status == "PACKED":
            title = "Ship the packed orders"
            detail = f"{_plural(count, 'order is', 'orders are')} packed and waiting to be despatched, {avg} on average."
        else:
            title = "Picking is the constraint"
            detail = (
                f"{_plural(count, 'order is', 'orders are')} waiting to be picked, {avg} on average. "
                "Put more pickers on this queue."
            )
        actions.append(
            {
                "kind": "bottleneck",
                "severity": "high" if growth and growth > 0 else "medium",
                "title": title,
                "detail": detail + growth_text,
            }
        )

    # 4. Urgent work that cannot be picked yet.
    blocked_total = sum(blocked_must.values())
    if blocked_total:
        parts = []
        if blocked_must["ONBACKORDER"]:
            parts.append(f"{blocked_must['ONBACKORDER']} on backorder")
        if blocked_must["FRAUDRISK"]:
            parts.append(f"{blocked_must['FRAUDRISK']} under fraud review")
        actions.append(
            {
                "kind": "blocked",
                "severity": "high",
                "title": f"{_plural(blocked_total, 'Urgent or P1 order is', 'Urgent or P1 orders are')} blocked",
                "detail": f"{' and '.join(parts).capitalize()}. Customer service needs to clear them before picking.",
            }
        )

    # 5. Idle pickers.
    pickers = view.get("pickers") or []
    idle = [p for p in pickers if p.get("state") == "idle"]
    if idle and queue:
        idle.sort(key=lambda p: -(p.get("idleMinutes") or 0))
        names = [
            f"{picker_name(p['user'])} ({format_duration(p['idleMinutes'])})" if p.get("idleMinutes") is not None
            else picker_name(p["user"])
            for p in idle
        ]
        actions.append(
            {
                "kind": "idle_pickers",
                "severity": "medium",
                "title": f"{_plural(len(idle), 'picker')} idle for over {IDLE_THRESHOLD_MINUTES} min",
                "detail": f"{_join_names(names)}. Assign them orders from the list below.",
            }
        )

    # 6. Picks running too long (stock or location problem).
    long_picks = [
        p for p in pickers if p.get("state") == "active" and (p.get("currentMinutes") or 0) > LONG_PICK_MINUTES
    ]
    if long_picks:
        long_picks.sort(key=lambda p: -(p.get("currentMinutes") or 0))
        names = [
            f"{p.get('currentOrder') or '?'} with {picker_name(p['user'])} ({format_duration(p['currentMinutes'])})"
            for p in long_picks
        ]
        actions.append(
            {
                "kind": "long_picks",
                "severity": "medium",
                "title": f"Check {_plural(len(long_picks), 'pick')} running over {LONG_PICK_MINUTES} min",
                "detail": f"{_join_names(names, 3)}. It may be a stock or location problem.",
            }
        )

    # 7. Last full hour: did the backlog grow or shrink?
    rows = view.get("hours") or []
    current_index = next((i for i, row in enumerate(rows) if row.get("isCurrent")), None)
    if current_index:
        last = rows[current_index - 1]
        arrived = last.get("arrived") or 0
        despatched = last.get("despatched") or 0
        net = arrived - despatched
        if arrived or despatched:
            end_label = rows[current_index]["label"]
            trend = "grew" if net > 0 else "fell" if net < 0 else "held steady"
            amount = f" by {abs(net)}" if net else ""
            actions.append(
                {
                    "kind": "trend",
                    "severity": "info",
                    "title": f"Open orders {trend}{amount} in the last hour",
                    "detail": f"{arrived} arrived and {despatched} shipped between {last['label']} and {end_label}.",
                }
            )

    if not any(action["severity"] != "info" for action in actions):
        actions.insert(
            0,
            {
                "kind": "clear",
                "severity": "info",
                "title": "Queues are under control",
                "detail": "No urgent orders waiting, no growing queue and no idle pickers.",
            },
        )

    actions.sort(key=lambda action: _SEVERITY_RANK[action["severity"]])
    return {
        "actions": actions,
        "startList": start_list,
        "workableCount": len(queue),
        "mustShipWaiting": len(must_waiting),
        "blockedMustShip": blocked_total,
    }
