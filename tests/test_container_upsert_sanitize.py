"""Sanitización de parámetros upsert container."""

from __future__ import annotations

import pandas as pd

from services.etl.mintsoft_container_analytics_transform import _sanitize_upsert_record


def test_sanitize_upsert_record_nat_and_nan():
    rec = {
        "client_id": 3,
        "asn_id": 1036,
        "asn_item_id": 148,
        "booked_in_date": pd.NaT,
        "carton_id": float("nan"),
        "carton_last_updated": pd.NaT,
        "item_quantityexpected": 50.0,
        "calc_mono_pallets": 0,
    }
    clean = _sanitize_upsert_record(rec)
    assert clean["booked_in_date"] is None
    assert clean["carton_id"] is None
    assert clean["carton_last_updated"] is None
    assert clean["item_quantityexpected"] == 50.0
