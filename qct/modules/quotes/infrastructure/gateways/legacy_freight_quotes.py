"""Adaptador al guardado legado de cotizaciones. # legacy-adapter"""

from __future__ import annotations

from datetime import datetime

from qct.modules.quotes.application.commands.submit_client_quote_request import SubmitClientQuoteRequest


class LegacyFreightQuoteRequests:
    """Reutiliza la validación y el guardado existentes. # legacy-adapter"""

    def add(
        self,
        command: SubmitClientQuoteRequest,
        *,
        source_ip: str | None,
        now: datetime,
    ) -> str:
        from services.public_freight_quotes import (  # legacy-adapter
            PublicQuoteInput,
            create_public_freight_quote,
        )

        stored = create_public_freight_quote(
            PublicQuoteInput(
                issued_at=now,
                client_company_name=command.client_company_name,
                client_email=command.client_email,
                preparer_email=command.preparer_email,
                client_phone=command.client_phone,
                customer_not_in_catalog=True,
                assigned_bdm=None,
                origin_state=command.origin_state,
                origin_city=command.origin_city,
                origin_zip=command.origin_zip,
                destination_state=command.destination_state,
                destination_city=command.destination_city,
                destination_zip=command.destination_zip,
                origin_country=command.origin_country,
                origin_location_name=command.origin_location_name,
                origin_address=command.origin_address,
                destination_country=command.destination_country,
                destination_location_name=command.destination_location_name,
                destination_address=command.destination_address,
                drayage_port_side=command.drayage_port_side,
                service_type=command.service_type,
                equipment_type=command.equipment_type,
                rate_type=command.rate_type,
                commodity=command.commodity,
                weight_lb=command.weight_lb,
                length_in=command.length_in,
                width_in=command.width_in,
                height_in=command.height_in,
                packaging_type=command.packaging_type,
                packaging_quantity=command.packaging_quantity,
                special_requirements=command.special_requirements,
                cost_amount=None,
                sale_amount=None,
                quote_status="Quoted",
                service_number=None,
                price_confirmed=None,
                email_subject=None,
                client_submitted=True,
            ),
            source_ip=source_ip,
            now=now,
        )
        return stored.quote_number
