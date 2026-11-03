from datetime import datetime

from services.operational_overview_hourly import compute_hourly_view
from services.operational_overview_metrics import OPERATIONAL_TZ
from services.operational_overview_snapshot import build_status_counts


def _at(hour: int, minute: int = 0, day: int = 2) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=OPERATIONAL_TZ)


def _order(number, status, *, order=None, start=None, finish=None, despatch=None, user=None, **extra):
    return {
        "order_number": number,
        "status_name": status,
        "client_shortname": extra.get("client", "ACME"),
        "order_date": order,
        "picking_start_time": start,
        "picking_finish_time": finish,
        "despatch_date": despatch,
        "picking_user": user,
        "required_delivery_date": None,
        "required_despatch_date": extra.get("req_despatch"),
        "waitingtime": extra.get("waitingtime"),
        "pickingtime": extra.get("pickingtime"),
        "packingtime": extra.get("packingtime"),
        "last_updated": extra.get("last_updated"),
    }


AS_OF = _at(14, 0)

ROWS = [
    _order("A1", "NEW", order=_at(8, 10), waitingtime="02:00:00"),
    _order("A2", "AWAITINGPICKING", order=_at(9, 5), waitingtime="04:00:00"),
    _order("A3", "PICKINGSTARTED", order=_at(9, 30), start=_at(13, 50), user="ANA"),
    _order("A4", "PICKED", order=_at(10, 0), start=_at(10, 5), finish=_at(10, 20), user="ANA", packingtime="03:40:00"),
    _order("A5", "PICKED", order=_at(10, 10), start=_at(10, 25), finish=_at(10, 40), user="LUIS", packingtime="03:20:00"),
    _order("A6", "DESPATCHED", order=_at(7, 0), start=_at(8, 0), finish=_at(8, 15), despatch=_at(11, 0), user="LUIS"),
    _order("A7", "DESPATCHED", order=_at(7, 0, day=1), despatch=_at(9, 0, day=1)),  # despatched yesterday
    _order("A1", "NEW", order=_at(8, 10)),  # duplicate line of the same order
    _order("X1", "CANCELLED", order=_at(8, 0)),  # untracked status
]

SNAPSHOTS = [
    {"captured_at": _at(12, 5), "status": "PICKED", "order_count": 1},
    {"captured_at": _at(13, 5), "status": "PICKED", "order_count": 2},
    {"captured_at": _at(12, 5), "status": "NEW", "order_count": 3},
    {"captured_at": _at(13, 5), "status": "NEW", "order_count": 1},
]


def _view():
    return compute_hourly_view(ROWS, as_of=AS_OF, status_snapshots=SNAPSHOTS, last_week_arrivals={8: 4})


def _hour(view, hour):
    return next(row for row in view["hours"] if row["hour"] == hour)


def test_totals_count_distinct_tracked_orders_for_today():
    view = _view()
    assert view["totals"] == {"arrivedToday": 6, "openOrders": 5, "despatchedToday": 1}


def test_status_flow_counts_history_and_previous_cut():
    flow = {item["status"]: item for item in _view()["statusFlow"]}
    assert [item["status"] for item in _view()["statusFlow"]][0] == "FRAUDRISK"
    assert flow["NEW"]["count"] == 1
    assert flow["NEW"]["history"] == [{"at": "12:05", "count": 3}, {"at": "13:05", "count": 1}]
    assert flow["NEW"]["previousCount"] == 3
    assert flow["PICKED"]["avgHours"] == 3.5
    assert flow["DESPATCHED"]["count"] == 1
    assert flow["DESPATCHED"]["group"] == "finished"


def test_hour_book_rows():
    view = _view()
    h8 = _hour(view, 8)
    assert h8["arrived"] == 1 and h8["pickingStarted"] == 1 and h8["pickingFinished"] == 1
    assert h8["arrivedLastWeek"] == 4
    h10 = _hour(view, 10)
    assert h10["pickingFinished"] == 2 and h10["activePickers"] == 2
    assert _hour(view, 11)["despatched"] == 1
    assert _hour(view, 13)["inPicked"] == 2
    # open at end of 10:00 hour: A1, A2, A3, A4, A5, A6 (despatched at 11:00)
    assert _hour(view, 10)["openOrders"] == 6
    assert _hour(view, 11)["openOrders"] == 5
    future = _hour(view, 16)
    assert future["isFuture"] and future["arrived"] is None and future["openOrders"] is None


def test_despatch_before_shift_start_stays_on_the_chart():
    rows = [_order("E1", "DESPATCHED", order=_at(4), despatch=_at(4, 30))]
    view = compute_hourly_view(rows, as_of=AS_OF)
    assert view["totals"]["despatchedToday"] == 1
    assert view["shift"]["startHour"] == 4
    assert _hour(view, 4)["despatched"] == 1


def test_packed_hour_uses_last_update_while_order_stays_packed():
    rows = [
        _order("K1", "PACKED", finish=_at(11), last_updated=_at(12, 10)),
        _order("K2", "DESPATCHED", finish=_at(11), despatch=_at(13), last_updated=_at(13)),
    ]
    view = compute_hourly_view(rows, as_of=AS_OF)
    assert _hour(view, 12)["packed"] == 1
    assert _hour(view, 13)["packed"] == 0


def test_most_productive_hour_and_bottleneck():
    view = _view()
    assert view["mostProductive"]["hour"] == "10:00"
    assert view["mostProductive"]["pickingFinished"] == 2
    assert view["mostProductive"]["perPicker"] == 1.0
    bottleneck = view["bottleneck"]
    assert bottleneck["status"] == "PICKED" and bottleneck["nextStatus"] == "PACKED"
    assert bottleneck["count"] == 2
    assert bottleneck["growthToday"] == 1


def test_pickers_active_and_idle():
    pickers = {row["user"]: row for row in _view()["pickers"]}
    assert pickers["ANA"]["state"] == "active"
    assert pickers["ANA"]["currentOrder"] == "A3"
    assert pickers["ANA"]["currentMinutes"] == 10
    assert pickers["ANA"]["ordersToday"] == 1
    assert pickers["LUIS"]["state"] == "idle"
    assert pickers["LUIS"]["lastActivityAt"] == "10:40"
    assert pickers["LUIS"]["idleMinutes"] == 200


def test_priority_must_ship_today():
    rows = [
        _order("P1", "NEW", order=_at(8), req_despatch=datetime(2026, 11, 1, 12)),
        _order("P2", "PICKED", order=_at(8), req_despatch=datetime(2026, 11, 2, 12)),
        _order("P3", "NEW", order=_at(8)),
        _order("P4", "NEW", order=_at(8), req_despatch=datetime(2026, 11, 9, 12)),
    ]
    priority = compute_hourly_view(rows, as_of=AS_OF)["priority"]
    counts = {tier["key"]: tier["count"] for tier in priority["tiers"]}
    assert priority["total"] == 4
    assert sum(counts.values()) == 4
    assert counts["Priority 2"] == 1


def test_no_snapshots_means_no_history():
    view = compute_hourly_view(ROWS, as_of=AS_OF)
    flow = {item["status"]: item for item in view["statusFlow"]}
    assert flow["NEW"]["history"] == [] and flow["NEW"]["previousCount"] is None
    assert _hour(view, 13)["inPicked"] is None
    assert _hour(view, 8)["arrivedLastWeek"] is None


def test_build_status_counts_dedupes_orders_per_client_and_status():
    counts = build_status_counts(
        [
            {"status_name": "new", "order_number": "1", "client_shortname": "acme"},
            {"status_name": "NEW", "order_number": "1", "client_shortname": "ACME"},
            {"status_name": "NEW", "order_number": "2", "client_shortname": "ACME"},
            {"status_name": "PICKED", "order_number": "3", "client_shortname": "BENECASA"},
        ]
    )
    assert counts == {("ACME", "NEW"): 2, ("BENECASA", "PICKED"): 1}
