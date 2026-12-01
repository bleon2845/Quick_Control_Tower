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
    preparer_email: str = Field(min_length=3, max_length=254)
    client_phone: str | None = Field(default=None, max_length=30)
    customer_not_in_catalog: bool = False
    assigned_bdm: str | None = Field(default=None, max_length=120)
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
    sale_amount: Decimal | None = None
    cost_amount: Decimal | None = None
    quote_status: str = Field(min_length=2, max_length=40)
    service_number: str | None = Field(default=None, max_length=80)
    price_confirmed: bool | None = None
    email_subject: str | None = Field(default=None, max_length=180)
    client_submitted: bool = False


class FreightQuoteNotificationSetting(BaseModel):
    service_type: str
    message: str = ""
    recipients: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None
    updated_by: str | None = None


class FreightQuoteNotificationSettingsResponse(BaseModel):
    settings: list[FreightQuoteNotificationSetting]


class FreightQuoteNotificationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipients: list[str] = Field(default_factory=list, max_length=20)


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


class PublicQuoteCustomer(BaseModel):
    name_customer: str
    assigned_bdm: str


class PublicQuoteCustomersResponse(BaseModel):
    customers: list[PublicQuoteCustomer]


class PublicQuoteBdmsResponse(BaseModel):
    bdms: list[str]


class PublicQuoteCityMatch(BaseModel):
    city: str
    state_code: str
    state_name: str
    zip_count: int
    zip_code: str


class PublicQuoteCitySearchResponse(BaseModel):
    cities: list[PublicQuoteCityMatch]


class PublicQuotePlaceMatch(BaseModel):
    country: str
    state_code: str
    state_name: str
    city: str
    zip_code: str


class PublicQuotePlaceSearchResponse(BaseModel):
    places: list[PublicQuotePlaceMatch]


class PublicQuoteLocationMatch(BaseModel):
    state_code: str
    state_name: str
    city: str
    zip_code: str


class PublicQuoteLocationLookupResponse(BaseModel):
    locations: list[PublicQuoteLocationMatch]


class PublicQuotePort(BaseModel):
    country: str
    state_code: str
    city: str
    port_name: str
    address: str
    zip_code: str


class PublicQuotePortsResponse(BaseModel):
    ports: list[PublicQuotePort]
