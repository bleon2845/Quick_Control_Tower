"""ensure_public_freight_quote_schema: idempotente y no altera client_submitted."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

pytestmark = pytest.mark.integration


def test_ensure_schema_twice_keeps_client_submission(fresh_db: Engine) -> None:
    import services.public_freight_quotes as quotes

    quotes._schema_ready = False
    quotes.ensure_public_freight_quote_schema()

    # Fila de solicitud pública (client_submitted = true). Columnas NOT NULL
    # vienen de scripts/083 + ajustes 091/094/095/098/100 (vía ensure).
    insert_sql = text(
        """
        INSERT INTO public_freight_quotes (
            quote_number,
            issued_at,
            valid_until,
            client_company_name,
            client_email,
            origin_state,
            origin_city,
            origin_zip,
            destination_state,
            destination_city,
            destination_zip,
            service_type,
            equipment_type,
            commodity,
            weight_lb,
            packaging_type,
            packaging_quantity,
            quote_status,
            client_submitted,
            cost_amount,
            sale_amount,
            price_confirmed
        ) VALUES (
            'INT-CLIENT-001',
            now(),
            now() + interval '3 days',
            'Integration Client',
            'integration.client@example.com',
            'FL',
            'Miami',
            '33101',
            'GA',
            'Atlanta',
            '30301',
            'FTL',
            'Dry Van 53''',
            'General Cargo',
            1000,
            'Pallet',
            1,
            'Quoted',
            TRUE,
            NULL,
            NULL,
            NULL
        )
        """
    )
    select_sql = text(
        """
        SELECT
            quote_number,
            quote_status,
            client_submitted,
            cost_amount,
            sale_amount,
            price_confirmed,
            service_type
        FROM public_freight_quotes
        WHERE quote_number = 'INT-CLIENT-001'
        """
    )

    with fresh_db.begin() as connection:
        connection.execute(insert_sql)
        before = dict(connection.execute(select_sql).mappings().one())

    assert before["client_submitted"] is True
    assert before["quote_status"] == "Quoted"

    quotes._schema_ready = False
    quotes.ensure_public_freight_quote_schema()
    quotes._schema_ready = False
    quotes.ensure_public_freight_quote_schema()

    with fresh_db.connect() as connection:
        after = dict(connection.execute(select_sql).mappings().one())

    assert after == before
