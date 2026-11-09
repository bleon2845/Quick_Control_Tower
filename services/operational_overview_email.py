"""Warehouse hourly status email: indicator picture + what to work on next.

Everything is computed by code (no AI): the numbers come from the hour-by-hour view and the
advice from ``operational_overview_recommendations``.

Config (env / .env):
- ``QCT_WAREHOUSE_EMAIL_ENABLED``  true to let the scheduler send it (default false).
- ``QCT_WAREHOUSE_EMAIL_TO``       comma separated recipients.
- ``QCT_WAREHOUSE_EMAIL_CLIENT``   client short name, or All (default).
- ``QCT_PUBLIC_APP_URL``           optional, adds a link to the Warehouse view.
"""

from __future__ import annotations

import html
import random
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import make_msgid
from typing import Any

from services.operational_overview_metrics import OPERATIONAL_TZ
from services.operational_overview_recommendations import (
    STATUS_LABELS,
    build_recommendations,
    format_duration,
    format_packed_wait,
)
from services.secrets_env import get_config_value

PLATFORM_PATH = "/platform/operational-overview"

_SEVERITY_COLOR = {"high": "#A8332B", "medium": "#C98A5A", "info": "#8A857A"}
_SEVERITY_LABEL = {"high": "Now", "medium": "Next", "info": "FYI"}
_PRIORITY_COLOR = {"Urgent": "#A8332B", "P1": "#A8332B", "P2": "#8A6D00", "P3": "#1F6F4A"}


# --- config -----------------------------------------------------------------------


def _truthy(raw: str | None) -> bool:
    return str(raw or "").strip().lower() in ("1", "true", "yes", "on")


def email_enabled() -> bool:
    return _truthy(get_config_value("QCT_WAREHOUSE_EMAIL_ENABLED"))


def parse_recipients(raw: str | None) -> list[str]:
    seen: list[str] = []
    for part in str(raw or "").replace(";", ",").split(","):
        address = part.strip()
        if address and "@" in address and address.lower() not in (a.lower() for a in seen):
            seen.append(address)
    return seen


def configured_recipients() -> list[str]:
    return parse_recipients(get_config_value("QCT_WAREHOUSE_EMAIL_TO"))


def configured_client() -> str:
    return (get_config_value("QCT_WAREHOUSE_EMAIL_CLIENT") or "All").strip() or "All"


def _platform_url() -> str | None:
    base = (get_config_value("QCT_PUBLIC_APP_URL") or "").strip().rstrip("/")
    return f"{base}{PLATFORM_PATH}" if base else None


# --- report -----------------------------------------------------------------------


def build_report(inputs: dict[str, Any], *, sample: bool = False) -> dict[str, Any]:
    """Numbers, advice, picture and texts for one email."""
    from services.operational_overview_hourly import view_from_inputs
    from services.operational_overview_report_image import render_report_png

    view = view_from_inputs(inputs)
    recs = build_recommendations(inputs["raw_rows"], view, as_of=inputs["as_of"])
    png = render_report_png(view, recs, sample=sample)
    subject = build_subject(view, sample=sample)
    return {
        "view": view,
        "recommendations": recs,
        "png": png,
        "subject": subject,
        "text": build_text(view, recs, sample=sample),
        "html": build_html(view, recs, image_cid=None, sample=sample),
        "sample": sample,
    }


def build_subject(view: dict[str, Any], *, sample: bool = False) -> str:
    as_of = datetime.fromisoformat(view["asOf"])
    open_orders = view["totals"]["openOrders"]
    must = view["priority"]["mustShipToday"]
    client = view.get("selectedClient") or "All"
    scope = "" if client == "All" else f" {client}"
    prefix = "[Sample] " if sample else ""
    return f"{prefix}Warehouse{scope} {as_of:%H:%M}: {open_orders:,} open, {must:,} must ship today"


def _due_label(iso: str | None, today: date) -> str:
    if not iso:
        return "-"
    due = date.fromisoformat(iso)
    if due < today:
        return f"Overdue ({due:%b} {due.day})"
    if due == today:
        return "Today"
    return f"{due:%b} {due.day}"


_BOARD_TIER_LABEL = {
    "Priority Urgent": "Urgent",
    "Priority 1": "Priority 1",
    "Priority 2": "Priority 2",
    "Priority 3": "Priority 3",
}
_BOARD_STAGE_LABEL = {
    "unprocessed": "unprocessed",
    "in_process": "in process",
    "ready_to_ship": "ready",
}
_BOARD_MUST = {"Priority Urgent", "Priority 1"}


def _priority_board_lines(view: dict[str, Any]) -> list[str]:
    """Plain-text Orders By Priority, for clients that do not show the picture."""
    board = view.get("priorityBoard") or {}
    clients = board.get("clients") or []
    lines = ["Orders by priority"]
    if not clients:
        lines.append("No open orders.")
        return lines
    priority = view.get("priority") or {}
    lines.append(
        f"Must ship today {int(priority.get('mustShipToday') or 0):,} still open. "
        f"{int(board.get('mustShipShippedToday') or 0):,} already shipped."
    )
    for client in clients:
        lines.append(f"{client.get('client')}  must ship {int(client.get('mustShipToday') or 0):,}")
        for tier in client.get("tiers") or []:
            parts: list[str] = []
            for stage in tier.get("stages") or []:
                count = int(stage.get("count") or 0)
                if count <= 0:
                    continue
                piece = f"{_BOARD_STAGE_LABEL.get(stage.get('stage'), stage.get('stage'))} {count:,}"
                delta = stage.get("syncDelta")
                if delta is not None:
                    piece += " =" if delta == 0 else f" {'▲' if delta > 0 else '▼'}{abs(int(delta))}"
                age = stage.get("oldestPackedMinutes")
                if stage.get("stage") == "ready_to_ship" and tier.get("key") in _BOARD_MUST and age:
                    piece += f" ({format_packed_wait(age)})"
                parts.append(piece)
            if parts:
                label = _BOARD_TIER_LABEL.get(tier.get("key"), tier.get("key"))
                lines.append(f"  {label}: " + " · ".join(parts))
    return lines


def build_text(view: dict[str, Any], recs: dict[str, Any], *, sample: bool = False) -> str:
    today = date.fromisoformat(view["date"])
    lines = [build_subject(view, sample=sample), ""]
    if sample:
        lines += ["Sample data, not real orders.", ""]
    lines.append("Must ship today by status")
    flow_lines = [
        item for item in view.get("statusFlow") or [] if item.get("status") != "DESPATCHED" and item.get("mustShipToday")
    ]
    if not flow_lines:
        lines.append("No open orders must ship today.")
    for item in flow_lines:
        label = STATUS_LABELS.get(item["status"], item["status"])
        packed_note = " — packed, only despatch left" if item["status"] == "PACKED" else ""
        lines.append(f"- {label}: {item['mustShipToday']:,}{packed_note}")
    priority = view.get("priority") or {}
    lines.append(
        f"Unprocessed {priority.get('mustShipUnprocessed', 0):,}. "
        f"In process {priority.get('mustShipInProcess', 0):,}. "
        f"Invalid picking {priority.get('invalidPicking', 0):,} "
        f"({priority.get('mustShipInvalidPicking', 0):,} must ship today)."
    )
    lines += ["", *_priority_board_lines(view), "", "What to do now"]
    for action in recs["actions"]:
        lines.append(f"- [{_SEVERITY_LABEL[action['severity']]}] {action['title']}. {action['detail']}")
    lines += ["", "Start with these orders"]
    if not recs["startList"]:
        lines.append("No orders are waiting to be picked.")
    for row in recs["startList"]:
        lines.append(
            f"{row['rank']:>2}. {row['orderNumber']}  {row['client']}  {row['priorityShort']}  "
            f"{row['statusLabel']}  waiting {format_duration(row['waitingMinutes'])}  "
            f"due {_due_label(row['dueDate'], today)}"
        )
    url = _platform_url()
    if url:
        lines += ["", f"Open the Warehouse view: {url}"]
    return "\n".join(lines) + "\n"


def build_html(
    view: dict[str, Any],
    recs: dict[str, Any],
    *,
    image_cid: str | None,
    sample: bool = False,
    image_src: str | None = None,
) -> str:
    """Table layout with inline styles, the only thing Outlook renders reliably."""
    esc = html.escape
    today = date.fromisoformat(view["date"])
    src = f"cid:{image_cid}" if image_cid else (image_src or "")
    font = "font-family:Segoe UI,Arial,Helvetica,sans-serif;"
    preheader = (
        f"{recs['mustShipWaiting']} must-ship orders waiting. "
        + (recs["actions"][0]["title"] if recs["actions"] else "")
    )

    action_rows = []
    for action in recs["actions"]:
        color = _SEVERITY_COLOR[action["severity"]]
        action_rows.append(
            f"""<tr><td style="padding:0 0 10px 0;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
<tr><td width="4" style="background:{color};"></td>
<td style="padding:8px 12px;background:#FAF8F3;{font}">
<div style="font-size:11px;font-weight:700;color:{color};">{_SEVERITY_LABEL[action['severity']]}</div>
<div style="font-size:14px;font-weight:700;color:#141414;line-height:1.35;">{esc(action['title'])}</div>
<div style="font-size:13px;color:#4A4740;line-height:1.45;">{esc(action['detail'])}</div>
</td></tr></table></td></tr>"""
        )

    order_rows = []
    for index, row in enumerate(recs["startList"]):
        shade = "#FFFFFF" if index % 2 == 0 else "#FAF8F3"
        pcolor = _PRIORITY_COLOR.get(row["priorityShort"], "#4A4740")
        due = _due_label(row["dueDate"], today)
        due_color = "#A8332B" if due.startswith("Overdue") or due == "Today" else "#4A4740"
        cell = f"padding:7px 8px;border-bottom:1px solid #EFEBE2;{font}font-size:12.5px;color:#141414;"
        order_rows.append(
            f"""<tr style="background:{shade};">
<td style="{cell}color:#8A857A;">{row['rank']}</td>
<td style="{cell}font-weight:700;">{esc(row['orderNumber'])}</td>
<td style="{cell}">{esc(row['client'])}</td>
<td style="{cell}font-weight:700;color:{pcolor};">{esc(row['priorityShort'])}</td>
<td style="{cell}">{esc(row['statusLabel'])}</td>
<td style="{cell}text-align:right;">{esc(format_duration(row['waitingMinutes']))}</td>
<td style="{cell}color:{due_color};">{esc(due)}</td>
</tr>"""
        )
    if not order_rows:
        order_rows.append(
            f'<tr><td colspan="7" style="padding:10px 8px;{font}font-size:13px;color:#8A857A;">'
            "No orders are waiting to be picked.</td></tr>"
        )
    head = f"padding:6px 8px;border-bottom:1.5px solid #141414;{font}font-size:11px;color:#4A4740;text-align:left;"
    remaining = recs["workableCount"] - len(recs["startList"])
    more = (
        f'<div style="{font}font-size:12px;color:#8A857A;padding-top:8px;">'
        f"{remaining:,} more orders are ready to start in the Warehouse view.</div>"
        if remaining > 0
        else ""
    )
    url = _platform_url()
    button = (
        f'<a href="{esc(url)}" style="display:inline-block;background:#141414;color:#FFFFFF;'
        f'{font}font-size:13px;font-weight:700;text-decoration:none;padding:10px 18px;border-radius:6px;">'
        "Open the Warehouse view</a>"
        if url
        else ""
    )
    sample_note = (
        f'<div style="{font}font-size:12px;color:#141414;background:#FDD402;padding:6px 10px;'
        'border-radius:4px;margin-bottom:12px;">Sample data, not real orders.</div>'
        if sample
        else ""
    )

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{esc(build_subject(view, sample=sample))}</title></head>
<body style="margin:0;padding:0;background:#F1EEE6;">
<div style="display:none;max-height:0;overflow:hidden;">{esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F1EEE6;">
<tr><td align="center" style="padding:20px 10px;">
<table role="presentation" width="640" cellpadding="0" cellspacing="0" style="width:100%;max-width:640px;background:#FFFFFF;border-collapse:collapse;">
<tr><td style="padding:0;"><img src="{src}" width="640" alt="Warehouse status at {esc(datetime.fromisoformat(view['asOf']).strftime('%H:%M'))}" style="display:block;width:100%;max-width:640px;height:auto;border:0;"></td></tr>
<tr><td style="padding:22px 24px 6px 24px;">
{sample_note}
<div style="{font}font-size:18px;font-weight:700;color:#141414;padding-bottom:12px;border-bottom:1.5px solid #141414;margin-bottom:12px;">What to do now</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{''.join(action_rows)}</table>
</td></tr>
<tr><td style="padding:12px 24px 8px 24px;">
<div style="{font}font-size:18px;font-weight:700;color:#141414;padding-bottom:4px;">Start with these orders</div>
<div style="{font}font-size:12.5px;color:#4A4740;padding-bottom:10px;">Ready to pick, sorted by priority, due date and age.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
<tr><th style="{head}">#</th><th style="{head}">Order</th><th style="{head}">Client</th><th style="{head}">Priority</th><th style="{head}">Status</th><th style="{head}text-align:right;">Waiting</th><th style="{head}">Due</th></tr>
{''.join(order_rows)}
</table>
{more}
</td></tr>
<tr><td style="padding:18px 24px 24px 24px;">{button}
<div style="{font}font-size:11px;color:#8A857A;padding-top:14px;line-height:1.5;">Sent every hour after the Mintsoft sync by Quick Control Tower. Times are Miami time.</div>
</td></tr>
</table></td></tr></table></body></html>"""


def compose_message(report: dict[str, Any], recipients: list[str]) -> EmailMessage:
    """Plain text + HTML with the picture embedded (cid), not attached."""
    if not recipients:
        raise ValueError("No recipients for the warehouse email")
    message = EmailMessage()
    message["Subject"] = report["subject"]
    message["To"] = ", ".join(recipients)
    sender = get_config_value("QCT_WAREHOUSE_EMAIL_FROM")
    if sender:
        message["From"] = sender.strip()
    message.set_content(report["text"])
    cid = make_msgid(domain="quickcontroltower")
    html_body = build_html(
        report["view"], report["recommendations"], image_cid=cid[1:-1], sample=report["sample"]
    )
    message.add_alternative(html_body, subtype="html")
    message.get_payload()[1].add_related(
        report["png"],
        maintype="image",
        subtype="png",
        cid=cid,
        disposition="inline",
        filename="warehouse-status.png",
    )
    return message


# --- sample data (for previews and test sends without a database) -------------------------


def sample_inputs(now: datetime | None = None, *, seed: int = 7) -> dict[str, Any]:
    """A believable shift at 14:20 Miami time. Marked as sample wherever it is shown."""
    rng = random.Random(seed)
    clock = (now or datetime.now(OPERATIONAL_TZ)).astimezone(OPERATIONAL_TZ)
    as_of = clock.replace(hour=14, minute=20, second=0, microsecond=0)
    day = as_of.replace(hour=0, minute=0)
    users = ["carlos.r@quick.us", "diana.m@quick.us", "luis.p@quick.us", "ana.g@quick.us",
             "paola.v@quick.us", "mario.s@quick.us", "jorge.t@quick.us"]
    clients = ["ACME", "BENECASA", "NORTHWIND", "LANDERS"]
    arrivals = [6, 19, 38, 44, 36, 29, 24, 31, 14]

    def at(hour: int, minute: int) -> datetime:
        return day + timedelta(hours=hour, minutes=minute)

    def duration(seconds: int) -> str:
        return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:00"

    rows: list[dict[str, Any]] = []
    number = 0
    for index, count in enumerate(arrivals):
        hour = 6 + index
        for _ in range(count):
            number += 1
            order_dt = min(at(hour, rng.randint(0, 59)), as_of - timedelta(minutes=rng.randint(1, 15)))
            roll = rng.random()
            user = rng.choice(users[:5] if hour >= 12 else users)
            start = order_dt + timedelta(minutes=rng.randint(20, 120))
            finish = start + timedelta(minutes=rng.randint(8, 25))
            shipped = finish + timedelta(minutes=rng.randint(30, 140))
            required = (day + timedelta(days=rng.choice([-1, 0, 0, 1, 3]))).replace(tzinfo=None) + timedelta(hours=12)
            base = {
                "order_number": f"SO-{220000 + number}",
                "client_shortname": rng.choice(clients),
                "order_date": order_dt,
                "required_delivery_date": required,
                "required_despatch_date": required if rng.random() > 0.15 else None,
            }
            if shipped <= as_of and roll < 0.78:
                rows.append({**base, "status_name": "DESPATCHED", "picking_start_time": start,
                             "picking_finish_time": finish, "picking_user": user, "despatch_date": shipped})
            elif finish <= as_of and roll < 0.9:
                status = rng.choice(["PICKED", "PICKED", "PACKED"])
                rows.append({**base, "status_name": status, "picking_start_time": start,
                             "picking_finish_time": finish, "picking_user": user,
                             "last_updated": finish + timedelta(minutes=10),
                             "packingtime": duration(int((as_of - finish).total_seconds()))})
            else:
                status = rng.choice(["NEW", "PRINTED", "AWAITINGPICKING", "AWAITINGPICKING", "ONBACKORDER", "NEW"])
                rows.append({**base, "status_name": status,
                             "waitingtime": duration(int((as_of - order_dt).total_seconds()))})
    for index, user in enumerate(users[:4]):
        started = as_of - timedelta(minutes=4 + 6 * index + (52 if index == 3 else 0))
        rows.append({"order_number": f"SO-21990{index}", "client_shortname": "ACME",
                     "order_date": started - timedelta(hours=2), "status_name": "PICKINGSTARTED",
                     "picking_start_time": started, "picking_user": user, "waitingtime": "02:00:00"})
    for index in range(2):
        rows.append({"order_number": f"SO-21980{index}", "client_shortname": "NORTHWIND",
                     "order_date": at(9, 0), "status_name": "FRAUDRISK",
                     "required_despatch_date": day.replace(tzinfo=None) + timedelta(hours=12),
                     "waitingtime": "05:10:00"})

    picked_history = [0, 4, 9, 14, 17, 18, 19, 20]
    snapshots: list[dict[str, Any]] = []
    for index in range(1, 9):
        captured = at(6 + index, 5)
        for status, base in (("NEW", 70), ("PRINTED", 10), ("AWAITINGPICKING", 7), ("FRAUDRISK", 1),
                             ("ONBACKORDER", 8), ("PICKINGSTARTED", 2), ("PACKED", 0)):
            drift = rng.randint(-6, 30) * (-1 if status == "NEW" else 1)
            snapshots.append({"captured_at": captured, "status": status, "order_count": max(0, base + drift)})
        snapshots.append({"captured_at": captured, "status": "PICKED", "order_count": picked_history[index - 1]})
    last_week = dict(zip(range(6, 23), [8, 21, 35, 47, 40, 31, 27, 29, 26, 24, 18, 11, 7, 4, 2, 1, 0]))
    return {
        "client": "",
        "raw_rows": rows,
        "as_of": as_of,
        "snapshots": snapshots,
        "last_week": last_week,
        "last_sync": as_of,
    }
