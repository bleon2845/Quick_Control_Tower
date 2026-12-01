from datetime import date, datetime, timezone

import pandas as pd

from services.brokerage_summary_panel import (
    ServiceRecord,
    build_summary_from_records,
    filter_records,
    primus_records,
    quickapp_records,
    quickapp_stage,
)

TODAY = date(2026, 11, 12)


def _rec(line, day, revenue, *, gp=None, stage="invoiced", client="ACME", bdm="Ana", abdm="Leo", lane="", days=0, source=None):
    return ServiceRecord(
        source=source or ("Primus" if line in {"LTL", "FTL"} else "QuickApp"),
        line=line,
        service_date=day,
        revenue=revenue,
        gp=gp,
        stage=stage,
        client=client,
        bdm=bdm,
        assigned_bdm=abdm,
        comercial="Rep",
        lane=lane,
        days_pending=days,
    )


def test_quickapp_stage_mapping():
    assert quickapp_stage("Asignado", "Pending approval") == ("pending", False)
    assert quickapp_stage("En Espera", None) == ("pending", False)
    assert quickapp_stage("En Transito", "") == ("transit", False)
    assert quickapp_stage("Finalizado", "Invoiced") == ("invoiced", False)
    assert quickapp_stage("Finalizado", "To be invoiced") == ("delivered", True)
    assert quickapp_stage("Finalizado", "Pending approval") == ("delivered", False)
    assert quickapp_stage("Finalizado Cancelado", "Invoiced") == ("canceled", False)
    assert quickapp_stage("Cancelado", "Pending approval") == ("canceled", False)


def test_quickapp_records_resolve_line_price_and_stage():
    rows = [
        {
            "fecha_solicitud": "2026-11-03 10:00:00+00:00",
            "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
            "estado": "Finalizado",
            "invoicing_status": "Invoiced",
            "row_payload": {"Tipo de Servicio": "AIRPORT TRANSFER", "Precio Total": "1,250.50", "Empresa": "Expolanka"},
        },
        {
            "fecha_solicitud": "2026-11-01",
            "services_lines_name": "INTERSTATE INLAND FREIGHT",
            "estado": "Asignado",
            "invoicing_status": "Pending approval",
            "row_payload": {"Tipo de Servicio": "DRAYAGE.", "Precio Total": 900, "Empresa": "DSV"},
        },
        {
            "fecha_solicitud": "2026-11-01",
            "services_lines_name": "WAREHOUSE",
            "estado": "Finalizado",
            "invoicing_status": "Invoiced",
            "row_payload": {"Tipo de Servicio": "OTHER", "Precio Total": 10},
        },
    ]
    recs = quickapp_records(rows, today=TODAY)
    assert [(r.line, r.revenue, r.stage) for r in recs] == [("TRANSFER", 1250.5, "invoiced"), ("DRAYAGE", 900.0, "pending")]
    assert recs[1].days_pending == 8  # Mon–Fri workdays from 2026-11-01 to 2026-11-12
    # Without Ganancias / gp_usd columns, GP stays null (ETL stores Precio Total − Ganancias).
    assert all(r.gp is None for r in recs)


def test_quickapp_gp_precio_minus_ganancias():
    from services.finance_services_summary import compute_quickapp_gp

    gp, pct = compute_quickapp_gp({"Precio Total": "1,000.00", "Ganancias": "250"})
    assert gp == 750.0 and pct == 0.75
    rows = [
        {
            "fecha_solicitud": "2026-11-03",
            "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
            "estado": "Finalizado",
            "invoicing_status": "Invoiced",
            "gp_usd": 750.0,
            "row_payload": {
                "Tipo de Servicio": "AIRPORT TRANSFER",
                "Precio Total": "1,000.00",
                "Ganancias": "250",
                "Empresa": "Expolanka",
            },
        }
    ]
    recs = quickapp_records(rows, today=TODAY)
    assert recs[0].gp == 750.0


def test_primus_records_use_profit_then_bill_minus_cost():
    df = pd.DataFrame(
        [
            {"linea": "LTL", "etapa": "4. Invoiced", "track_book_date": "2026-10-02", "bill_to_amount": 1000, "profit_usd_actual": 200, "cost_amount": None, "third_party_name": "A"},
            {"linea": "FTL", "etapa": "2. In Transit", "track_book_date": "2026-10-05", "bill_to_amount": 3000, "profit_usd_actual": None, "cost_amount": 2400, "third_party_name": "B"},
            {"linea": "LTL", "etapa": "1. Pending Booking", "track_book_date": "2026-10-07", "bill_to_amount": 500, "profit_usd_actual": None, "cost_amount": 0, "third_party_name": "C"},
            {"linea": "OTRO", "etapa": "4. Invoiced", "track_book_date": "2026-10-07", "bill_to_amount": 99, "third_party_name": "D"},
        ]
    )
    recs = primus_records(df, today=TODAY)
    assert [(r.line, r.stage, r.gp) for r in recs] == [("LTL", "invoiced", 200.0), ("FTL", "transit", 600.0), ("LTL", "pending", None)]
    # Workdays to today (not relative to max book date in the frame).
    assert [r.days_pending for r in recs] == [29, 28, 26]
    pending = next(r for r in recs if r.stage == "pending")
    assert pending.days_pending > 3


def test_summary_totals_growth_and_gp_only_from_primus():
    records = [
        _rec("LTL", date(2026, 9, 10), 1000, gp=200),
        _rec("LTL", date(2026, 10, 3), 1500, gp=300),
        _rec("TRANSFER", date(2026, 10, 4), 500),
        _rec("TRANSFER", date(2026, 10, 5), 400, stage="canceled"),
        _rec("DEDICATED", date(2026, 10, 6), 800, stage="pending", days=5),
    ]
    out = build_summary_from_records(records, year=2026, month=10, today=TODAY)
    overall = out["overall"]
    assert overall["invoiced"] == 3800  # canceled left out
    assert overall["services"] == 4
    assert round(overall["gpPct"], 4) == round(500 / 2500, 4)  # Primus only
    assert overall["month"]["invoiced"] == 2800
    assert round(overall["growth"]["invoiced"], 4) == round((2800 - 1000) / 1000, 4)
    # Year Avg is YTD / months; growth on Avg Monthly card compares vs prior month.
    assert overall["avgMonthly"] == 3800 / 10
    assert overall["yearAvg"]["invoiced"] == 3800 / 10
    assert round(overall["growth"]["avgMonthly"], 4) == round((2800 - 1000) / 1000, 4)
    assert overall["openPipeline"] == 800 and overall["openServices"] == 1
    lines = {row["line"]: row for row in out["lines"]["rows"]}
    assert lines["TRANSFER"]["gpPct"] is None and lines["TRANSFER"]["hasCost"] is False
    assert lines["TRANSFER"]["gpStatus"] is None
    assert lines["LTL"]["invoiced"] == 2500
    dedicated = next(s for s in out["stages"] if s["line"] == "DEDICATED")
    pending = dedicated["stages"][0]
    assert pending["count"] == 1 and pending["note"] == {"kind": "oldestDays", "value": 5}
    assert dedicated["waitingCount"] == 1
    assert out["monthly"]["labels"][-1] == "Oct 2026"
    assert out["monthOverMonth"]["lines"]["TRANSFER"]["gp"][-1] is None
    assert "ALL" in out["topsByLine"] and "LTL" in out["topsByLine"]


def test_daily_pace_cuts_current_month_at_today():
    records = [
        _rec("LTL", date(2026, 10, 2), 100, gp=10),
        _rec("LTL", date(2026, 10, 20), 300, gp=30),
        _rec("LTL", date(2026, 11, 2), 150, gp=15),
        _rec("LTL", date(2026, 11, 11), 50, gp=5),
    ]
    out = build_summary_from_records(records, year=2026, month=11, today=TODAY)
    ltl = next(r for r in out["lines"]["rows"] if r["line"] == "LTL")
    assert len(ltl["daily"]["current"]) == 12
    assert ltl["daily"]["total"] == 200
    assert ltl["daily"]["previousSameDay"] == 100
    assert ltl["daily"]["pace"] == 1.0
    assert out["period"]["isCurrentMonth"] is True


def test_tops_and_filters():
    records = [
        _rec("LTL", date(2026, 10, 1), 900, gp=90, client="Big", bdm="", lane="FL-GA"),
        _rec("LTL", date(2026, 10, 2), 100, gp=10, client="Small", lane="FL-GA"),
        _rec("DRAYAGE", date(2026, 10, 3), 400, client="Mid"),
    ]
    out = build_summary_from_records(records, year=2026, month=10, today=TODAY)
    assert [c["name"] for c in out["tops"]["clients"]] == ["Big", "Mid", "Small"]
    assert out["tops"]["lanes"][0] == {
        "name": "FL-GA",
        "invoiced": 1000,
        "services": 2,
        "gpPct": 0.1,
        "gpStatus": "negative",
    }
    assert {b["name"] for b in out["tops"]["bdms"]} == {"Unassigned", "Ana"}
    assert len(filter_records(records, mode="DRAYAGE")) == 1
    assert len(filter_records(records, client="Big", mode="ALL")) == 1


def test_new_since_sync_counts_open_entries():
    sync = datetime(2026, 11, 10, tzinfo=timezone.utc)
    rec = _rec("LTL", date(2026, 11, 2), 100, gp=10, stage="transit")
    rec.entered_at = datetime(2026, 11, 11, tzinfo=timezone.utc)
    out = build_summary_from_records([rec], year=2026, month=11, today=TODAY, previous_sync_at=sync)
    assert out["overall"]["newSinceSync"] == 1
    assert out["overall"]["pipelineDeltaSinceSync"] == 1
    ltl = next(s for s in out["stages"] if s["line"] == "LTL")
    assert ltl["stages"][1]["note"] == {"kind": "newSinceSync", "value": 1}


def test_open_stages_include_prior_months_closed_are_mtd_only():
    records = [
        _rec("LTL", date(2025, 12, 15), 200, gp=20, stage="pending", days=40),
        _rec("LTL", date(2026, 9, 10), 300, gp=30, stage="transit"),
        _rec("LTL", date(2026, 10, 5), 400, gp=40, stage="invoiced"),
        _rec("LTL", date(2026, 11, 3), 500, gp=50, stage="invoiced"),
        _rec("LTL", date(2026, 10, 8), 50, gp=5, stage="canceled"),
        _rec("LTL", date(2026, 11, 4), 60, gp=6, stage="canceled"),
    ]
    out = build_summary_from_records(records, year=2026, month=11, today=TODAY)
    ltl = next(s for s in out["stages"] if s["line"] == "LTL")
    by_stage = {row["stage"]: row for row in ltl["stages"]}
    assert by_stage["pending"]["count"] == 1
    assert by_stage["transit"]["count"] == 1
    assert by_stage["invoiced"]["count"] == 1 and by_stage["invoiced"]["amount"] == 500
    assert by_stage["canceled"]["count"] == 1 and by_stage["canceled"]["amount"] == 60
    assert out["overall"]["openServices"] == 2
    assert out["overall"]["openPipeline"] == 500
