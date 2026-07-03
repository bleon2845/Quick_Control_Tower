"""Tests for inbound ASN analytics status allowlist."""

from __future__ import annotations

from uuid import uuid4

from services.constants.asn_constants import (
    is_allowed_inbound_analytics_status,
    normalize_asn_status_key,
)


def test_normalize_asn_status_key_compact() -> None:
    assert normalize_asn_status_key("Booked In") == "BOOKEDIN"
    assert normalize_asn_status_key("BOOKEDIN-PARTIAL") == "BOOKEDINPARTIAL"
    assert normalize_asn_status_key("Partially Booked") == "PARTIALLYBOOKED"


def test_is_allowed_inbound_analytics_status() -> None:
    assert is_allowed_inbound_analytics_status("BOOKEDIN")
    assert is_allowed_inbound_analytics_status("Booked In")
    assert is_allowed_inbound_analytics_status("BOOKEDIN-PARTIAL")
    assert is_allowed_inbound_analytics_status("PARTIALLYBOOKED")
    assert not is_allowed_inbound_analytics_status("NEW")
    assert not is_allowed_inbound_analytics_status("CANCELLED")
    assert not is_allowed_inbound_analytics_status(None)


def test_validation_params_rejects_disallowed_status() -> None:
    from services.etl.sync_mintsoft_asn_download_validation import (
        detail_row_to_validation_params,
    )

    run_id = uuid4()
    assert (
        detail_row_to_validation_params(
            {
                "_API_CLIENT_SEQ": 1,
                "REQUESTED_CLIENT_ID": 42,
                "ID": 1,
                "ITEM_ID": 0,
                "ASNSTATUS_NAME": "NEW",
            },
            validation_run_id=run_id,
        )
        is None
    )
    record = detail_row_to_validation_params(
        {
            "_API_CLIENT_SEQ": 1,
            "REQUESTED_CLIENT_ID": 42,
            "ID": 2,
            "ITEM_ID": 0,
            "ASNSTATUS_NAME": "BOOKEDIN",
        },
        validation_run_id=run_id,
    )
    assert record is not None
    assert record["asn_status_name"] == "BOOKEDIN"
