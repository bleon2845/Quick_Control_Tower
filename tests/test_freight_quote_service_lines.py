from services.public_freight_quotes import SERVICE_TYPES, freight_quote_month_summary


def test_by_business_line_replaces_ptl_and_drops_intermodal() -> None:
    assert SERVICE_TYPES == ("FTL", "LTL", "Local", "Drayage")
    summary = freight_quote_month_summary(
        [
            {"service_type": "PTL", "sale_amount": 100, "quote_status": "Quoted"},
            {"service_type": "LTL", "sale_amount": 50, "quote_status": "Quoted"},
            {"service_type": "Intermodal", "sale_amount": 80, "quote_status": "Quoted"},
            {"service_type": "FTL", "sale_amount": 20, "quote_status": "Quoted"},
        ]
    )
    by_key = {row["key"]: row for row in summary["by_service"]}
    assert "PTL" not in by_key
    assert "Intermodal" not in by_key
    assert by_key["LTL"]["count"] == 2
    assert by_key["LTL"]["sale"] == 150.0
    assert by_key["FTL"]["count"] == 1
    assert summary["total"] == 4
