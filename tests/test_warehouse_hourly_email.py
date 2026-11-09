from datetime import datetime, timedelta, timezone

from services.etl.send_warehouse_hourly_email import email_needed
from services.operational_overview_email import (
    build_report,
    build_text,
    compose_message,
    parse_recipients,
    sample_inputs,
)
from services.operational_overview_hourly import compute_hourly_view
from services.operational_overview_metrics import OPERATIONAL_TZ
from services.operational_overview_recommendations import build_recommendations, format_duration

AS_OF = datetime.now(OPERATIONAL_TZ).replace(hour=12, minute=10, second=0, microsecond=0)
DAY = AS_OF.replace(hour=0, minute=0)
TODAY_NOON = DAY.replace(tzinfo=None) + timedelta(hours=12)


def _order(number, status, *, hours_ago=1.0, due_days=0, client="ACME", **extra):
    return {
        "order_number": number,
        "status_name": status,
        "client_shortname": client,
        "order_date": AS_OF - timedelta(hours=hours_ago),
        "required_despatch_date": TODAY_NOON + timedelta(days=due_days),
        "required_delivery_date": None,
        **extra,
    }


def _recs(rows):
    view = compute_hourly_view(rows, as_of=AS_OF)
    return view, build_recommendations(rows, view, as_of=AS_OF)


def test_start_list_sorted_by_priority_due_and_age_and_skips_blocked():
    rows = [
        _order("P3-OLD", "NEW", hours_ago=9, due_days=3),
        _order("P1-NEW", "AWAITINGPICKING", hours_ago=1, due_days=0),
        _order("P1-OLD", "PRINTED", hours_ago=4, due_days=0),
        _order("URG", "NEW", hours_ago=0.5, due_days=-1),
        _order("BLOCKED", "ONBACKORDER", hours_ago=8, due_days=-1),
        _order("PICKING", "PICKINGSTARTED", hours_ago=2, picking_start_time=AS_OF - timedelta(minutes=5),
               picking_user="ana@quick.us"),
    ]
    _, recs = _recs(rows)
    assert [r["orderNumber"] for r in recs["startList"]] == ["URG", "P1-OLD", "P1-NEW", "P3-OLD"]
    assert recs["startList"][0]["priorityShort"] == "Urgent"
    assert recs["startList"][1]["waitingMinutes"] == 240
    assert recs["workableCount"] == 4
    kinds = [a["kind"] for a in recs["actions"]]
    assert kinds[0] == "must_ship"
    assert "blocked" in kinds
    assert recs["blockedMustShip"] == 1


def test_idle_and_long_picks_become_actions():
    rows = [
        _order("WAIT", "NEW", due_days=0),
        _order("DONE", "PICKED", hours_ago=3, picking_start_time=AS_OF - timedelta(minutes=100),
               picking_finish_time=AS_OF - timedelta(minutes=90), picking_user="idle@quick.us"),
        _order("SLOW", "PICKINGSTARTED", hours_ago=3, picking_start_time=AS_OF - timedelta(minutes=70),
               picking_user="slow@quick.us"),
    ]
    _, recs = _recs(rows)
    by_kind = {a["kind"]: a for a in recs["actions"]}
    assert "idle (1 h 30 min)" in by_kind["idle_pickers"]["detail"]
    assert "SLOW with slow" in by_kind["long_picks"]["detail"]


def test_packed_orders_that_must_ship_today_are_called_out():
    rows = [
        _order("PACKED-DUE", "PACKED", due_days=0, picking_start_time=AS_OF - timedelta(hours=2),
               picking_finish_time=AS_OF - timedelta(hours=1), picking_user="ana@quick.us"),
        _order("LATER", "NEW", due_days=4),
    ]
    view, recs = _recs(rows)
    flow = {item["status"]: item for item in view["statusFlow"]}
    assert flow["PACKED"]["mustShipToday"] == 1
    assert any(action["kind"] == "packed_must_ship" for action in recs["actions"])
    text = build_text(view, recs)
    assert "Packed: 1 — packed, only despatch left" in text
    assert "Unprocessed 0. In process 1." in text


def test_email_includes_the_orders_by_priority_panel():
    rows = [
        _order(
            "U-PACK",
            "PACKED",
            client="KERAMER",
            due_days=-1,
            last_updated=AS_OF - timedelta(hours=8, minutes=22),
        ),
        _order("U-NEW", "NEW", client="KERAMER", due_days=-1),
        _order(
            "P1-PACK",
            "PACKED",
            client="KERAMER",
            due_days=0,
            last_updated=AS_OF - timedelta(hours=2),
        ),
    ]
    view, recs = _recs(rows)
    text = build_text(view, recs)
    assert "Orders by priority" in text
    assert "KERAMER  must ship 3" in text
    assert "Urgent: unprocessed 1 · ready 1 (8h 22m)" in text
    assert "Priority 1: ready 1 (2h)" in text
    from services.operational_overview_report_image import render_report_png

    png = render_report_png(view, recs)
    assert png.startswith(b"\x89PNG")


def test_quiet_floor_says_queues_are_under_control():
    _, recs = _recs([_order("LATER", "NEW", due_days=4)])
    assert recs["actions"][0]["kind"] == "clear"


def test_format_duration():
    assert format_duration(None) == "-"
    assert format_duration(45) == "45 min"
    assert format_duration(125) == "2 h 05 min"
    assert format_duration(60 * 50) == "2 d 2 h"


def test_email_needed_sends_each_cut_once():
    now = datetime.now(timezone.utc).replace(hour=15, minute=20)
    sync = {"finished_at": now - timedelta(minutes=15)}
    base = dict(latest_sync=sync, enabled=True, recipients=["a@quick.us"], now=now)
    assert email_needed(latest_email=None, **base) == (True, "new_cut")
    assert email_needed(latest_email={"finished_at": now - timedelta(minutes=5)}, **base)[1] == "cut_already_sent"
    assert email_needed(latest_email={"finished_at": now - timedelta(hours=1)}, **base)[0] is True
    assert email_needed(latest_email=None, **{**base, "enabled": False})[1] == "disabled"
    assert email_needed(latest_email=None, **{**base, "recipients": []})[1] == "no_recipients"
    old = {"finished_at": now - timedelta(days=2)}
    assert email_needed(latest_email=None, **{**base, "latest_sync": old})[1] == "no_orders_sync_today"


def test_parse_recipients_dedupes_and_drops_garbage():
    assert parse_recipients("a@quick.us; b@quick.us, A@quick.us, nope,") == ["a@quick.us", "b@quick.us"]


def test_message_embeds_the_picture_inline():
    report = build_report(sample_inputs(), sample=True)
    assert report["png"].startswith(b"\x89PNG")
    assert report["subject"].startswith("[Sample] Warehouse ")
    message = compose_message(report, ["brallan.leon@quick.us"])
    html_part = message.get_body(preferencelist=("html",))
    image = next(part for part in message.walk() if part.get_content_type() == "image/png")
    cid = image["Content-ID"].strip("<>")
    assert f"cid:{cid}" in html_part.get_content()
    assert image.get_content_disposition() == "inline"
    assert "Start with these orders" in message.get_body(preferencelist=("plain",)).get_content()
