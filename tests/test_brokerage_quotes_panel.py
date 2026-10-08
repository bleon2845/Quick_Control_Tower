"""Unit tests for Transport Quotes panel helpers."""

from services.brokerage_quotes_panel import (
    _parse_stop_locations,
    classify_primus_quote_line,
    resolve_quickapp_quote_service_line,
)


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
