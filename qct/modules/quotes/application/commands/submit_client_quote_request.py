"""Guarda una solicitud de cliente. El servidor fija el estado y el precio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from qct.modules.quotes.application.ports import ClientQuoteRequests


@dataclass(frozen=True, slots=True)
class SubmitClientQuoteRequest:
    client_company_name: str
    client_email: str
    preparer_email: str
    client_phone: str | None
    origin_state: str
    origin_city: str
    origin_zip: str
    destination_state: str
    destination_city: str
    destination_zip: str
    origin_country: str | None
    origin_location_name: str | None
    origin_address: str | None
    destination_country: str | None
    destination_location_name: str | None
    destination_address: str | None
    drayage_port_side: str | None
    service_type: str
    equipment_type: str
    rate_type: str | None
    commodity: str | None
    weight_lb: Decimal | None
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None


class SubmitClientQuoteRequestHandler:
    def __init__(self, requests: ClientQuoteRequests) -> None:
        self._requests = requests

    def __call__(
        self,
        command: SubmitClientQuoteRequest,
        *,
        source_ip: str | None,
        now: datetime,
    ) -> str:
        return self._requests.add(command, source_ip=source_ip, now=now)
