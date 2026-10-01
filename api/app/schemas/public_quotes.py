"""Pydantic models for the public freight quote form."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PublicQuoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issued_at: datetime
    client_company_name: str = Field(min_length=1, max_length=160)
    client_email: str = Field(min_length=3, max_length=254)
    client_phone: str = Field(min_length=7, max_length=30)
    executive_name: str = Field(min_length=1, max_length=120)
    executive_email: str = Field(min_length=3, max_length=254)
    executive_phone: str = Field(min_length=7, max_length=30)
    origin_state: str = Field(min_length=2, max_length=2)
    origin_city: str = Field(min_length=1, max_length=80)
    origin_zip: str = Field(min_length=3, max_length=12)
    destination_state: str = Field(min_length=2, max_length=2)
    destination_city: str = Field(min_length=1, max_length=80)
    destination_zip: str = Field(min_length=3, max_length=12)
    service_type: str = Field(min_length=2, max_length=40)
    equipment_type: str = Field(min_length=2, max_length=40)
    commodity: str = Field(min_length=2, max_length=40)
    weight_lb: Decimal
    length_in: Decimal | None = None
    width_in: Decimal | None = None
    height_in: Decimal | None = None
    packaging_type: str = Field(min_length=2, max_length=40)
    packaging_quantity: int = Field(ge=1, le=99999)
    special_requirements: str | None = Field(default=None, max_length=2000)


class PublicQuoteCreated(BaseModel):
    quote_number: str
    issued_at: datetime
    valid_until: datetime


class PublicQuoteState(BaseModel):
    code: str
    name: str


class PublicQuoteStatesResponse(BaseModel):
    states: list[PublicQuoteState]


class PublicQuoteCitiesResponse(BaseModel):
    cities: list[str]


class PublicQuoteZipsResponse(BaseModel):
    zips: list[str]
