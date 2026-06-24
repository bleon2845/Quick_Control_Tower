"""Tests for Shipments Primus parser."""

from __future__ import annotations

from services.finance_shipments_primus_parser import parse_shipments_primus_file


def _shipments_csv() -> bytes:
    return (
        "discard\n"
        "BOL#,Mode,BillTo Amount,Current Status\n"
        "B-1,LTL,100,READY TO INVOICE\n"
    ).encode("utf-8")


def test_parse_shipments_primus_file() -> None:
    df = parse_shipments_primus_file(_shipments_csv(), filename="shipments.csv")
    assert len(df) == 1
    assert df.iloc[0]["BOL#"] == "B-1"
