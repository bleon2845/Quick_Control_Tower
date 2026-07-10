"""Tests for Operational Overview summary."""

from services.operational_overview_summary import operational_overview_status_accents


def test_status_accents_red_max_green_min_yellow_middle() -> None:
    counts = {
        "FRAUDRISK": 2,
        "ONBACKORDER": 10,
        "AWAITINGPICKING": 5,
        "PICKED": 8,
        "PACKED": 3,
        "DESPATCHED": 6,
    }
    accents = operational_overview_status_accents(counts)
    assert accents["ONBACKORDER"] == "red"
    assert accents["FRAUDRISK"] == "green"
    assert accents["AWAITINGPICKING"] == "yellow"
    assert accents["PICKED"] == "yellow"
    assert accents["PACKED"] == "yellow"
    assert accents["DESPATCHED"] == "yellow"


def test_status_accents_all_equal_yellow() -> None:
    counts = {"FRAUDRISK": 4, "PICKED": 4}
    accents = operational_overview_status_accents(counts)
    assert accents == {"FRAUDRISK": "yellow", "PICKED": "yellow"}
