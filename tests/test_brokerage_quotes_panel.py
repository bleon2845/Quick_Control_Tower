"""Unit tests for the quote-line classification still used by Summary and Services."""

from services.brokerage_quotes_panel import (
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
