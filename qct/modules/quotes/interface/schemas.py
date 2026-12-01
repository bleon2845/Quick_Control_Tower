"""Entrada pública de una solicitud de cliente. Rechaza campos internos."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ClientQuoteRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_company_name: str = Field(min_length=1, max_length=160)
    client_email: str = Field(min_length=3, max_length=254)
    preparer_email: str = Field(min_length=3, max_length=254)
    client_phone: str | None = Field(default=None, max_length=30)
    origin_state: str = Field(min_length=2, max_length=2)
    origin_city: str = Field(min_length=1, max_length=80)
    origin_zip: str = Field(min_length=3, max_length=12)
    destination_state: str = Field(min_length=2, max_length=2)
    destination_city: str = Field(min_length=1, max_length=80)
    destination_zip: str = Field(min_length=3, max_length=12)
    origin_country: str | None = Field(default=None, max_length=40)
    origin_location_name: str | None = Field(default=None, max_length=80)
    origin_address: str | None = Field(default=None, max_length=200)
    destination_country: str | None = Field(default=None, max_length=40)
    destination_location_name: str | None = Field(default=None, max_length=80)
    destination_address: str | None = Field(default=None, max_length=200)
    drayage_port_side: str | None = Field(default=None, max_length=20)
    service_type: str = Field(min_length=2, max_length=40)
    equipment_type: str = Field(min_length=2, max_length=40)
    rate_type: str | None = Field(default=None, max_length=40)
    commodity: str | None = Field(default=None, max_length=120)
    weight_lb: Decimal | None = None
    length_in: Decimal | None = None
    width_in: Decimal | None = None
    height_in: Decimal | None = None
    packaging_type: str = Field(min_length=2, max_length=40)
    packaging_quantity: int = Field(ge=1, le=99999)
    special_requirements: str | None = Field(default=None, max_length=2000)


class ClientQuoteRequestOut(BaseModel):
    quote_number: str
