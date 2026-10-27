"""Unit tests for Transport Quotes panel helpers."""

from services.brokerage_quotes_panel import (
    _format_quote_status,
    _parse_stop_locations,
    _selected_quote_line,
    apply_primus_duplicate_status,
    classify_primus_quote_line,
    primus_duplicate_fingerprint,
    resolve_quickapp_quote_service_line,
)


def _primus_row(**overrides: object) -> dict:
    base = {
        "dataOrigin": "Primus",
        "line": "LTL",
        "quoteId": "1",
        "quoteValue": 22.29,
        "quoteDate": "2026-10-05",
        "status": "Quoted",
        "serviceNumber": None,
        "originZip": "32720",
        "destinationZip": "32218",
        "pieces": "1",
        "weight": 7.0,
    }
    base.update(overrides)
    return base


def test_primus_duplicate_fingerprint_rounds_near_values() -> None:
    a = _primus_row(quoteId="78619", quoteValue=22.29)
    b = _primus_row(quoteId="78634", quoteValue=22.35)
    assert primus_duplicate_fingerprint(a) == primus_duplicate_fingerprint(b)


def test_apply_primus_duplicate_keeps_service_number() -> None:
    rows = [
        _primus_row(quoteId="78619", quoteValue=22.29, status="Quoted"),
        _primus_row(
            quoteId="78634",
            quoteValue=22.35,
            status="Won",
            serviceNumber="9999",
        ),
    ]
    apply_primus_duplicate_status(rows)
    by_id = {r["quoteId"]: r for r in rows}
    assert by_id["78634"]["status"] == "Won"
    assert by_id["78619"]["status"] == "Duplicated"


def test_apply_primus_duplicate_keeps_lowest_id_when_no_service() -> None:
    rows = [
        _primus_row(quoteId="78634", quoteValue=22.35),
        _primus_row(quoteId="78619", quoteValue=22.29),
    ]
    apply_primus_duplicate_status(rows)
    by_id = {r["quoteId"]: r for r in rows}
    assert by_id["78619"]["status"] == "Quoted"
    assert by_id["78634"]["status"] == "Duplicated"


def test_selected_quote_line() -> None:
    assert _selected_quote_line("ALL") is None
    assert _selected_quote_line("") is None
    assert _selected_quote_line(None) is None
    assert _selected_quote_line("ltl") == "LTL"
    assert _selected_quote_line("DEDICATED") == "DEDICATED"
    assert _selected_quote_line("Drayage") == "DRAYAGE"


def test_format_quote_status() -> None:
    assert _format_quote_status("won") == "Won"
    assert _format_quote_status("pending_rate") == "Pending Rate"
    assert _format_quote_status("quoted") == "Quoted"
    assert _format_quote_status(None) is None
    assert _format_quote_status("  ") is None


def test_classify_primus_quote_line_ftl_from_vendor() -> None:
    assert classify_primus_quote_line("FTL") == "FTL"
    assert classify_primus_quote_line("ftl") == "FTL"
    assert classify_primus_quote_line(" FTL ") == "FTL"


def test_classify_primus_quote_line_default_ltl() -> None:
    assert classify_primus_quote_line("Estes") == "LTL"
    assert classify_primus_quote_line(None) == "LTL"
    assert classify_primus_quote_line("") == "LTL"


def test_resolve_quickapp_transfer_dedicated_drayage() -> None:
    assert (
        resolve_quickapp_quote_service_line(
            "FLORIDA LOCAL INLAND FREIGHT", "AIRPORT TRANSFER", "LOCAL"
        )
        == "TRANSFER"
    )
    assert (
        resolve_quickapp_quote_service_line("FLORIDA LOCAL INLAND FREIGHT", "LTL", "LOCAL")
        == "TRANSFER"
    )
    assert (
        resolve_quickapp_quote_service_line(
            "FLORIDA LOCAL INLAND FREIGHT", "DISTRIBUTION", "DISTRIBUTION"
        )
        == "DEDICATED"
    )
    assert (
        resolve_quickapp_quote_service_line(
            "INTERSTATE INLAND FREIGHT", "DRAYAGE.", "DRAYAGE"
        )
        == "DRAYAGE"
    )


def test_parse_stop_locations_city_state_zip() -> None:
    stops = (
        "STOP:1, ADDRESS:8404 NW 90 ST, UNIT 100, MEDLEY, FL 33166 BJ, "
        "CITY:Medley, LATITUDE:25.78 | "
        "STOP:2, ADDRESS:2361 N.W. 67 Ave, CITY:Miami, LATITUDE:25.79"
    )
    origin, destination = _parse_stop_locations(stops)
    assert origin["city"] == "Medley"
    assert origin["state"] == "FL"
    assert origin["zip"] == "33166"
    assert destination["city"] == "Miami"
