"""Public freight quote routes. No authentication."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from api.app.rate_limit import PUBLIC_QUOTE_SUBMIT_LIMIT, limit_auth
from api.app.schemas.public_quotes import (
    PublicQuoteCitiesResponse,
    PublicQuoteCreate,
    PublicQuoteCreated,
    PublicQuoteState,
    PublicQuoteStatesResponse,
    PublicQuoteZipsResponse,
)
from services.public_freight_quotes import (
    PublicQuoteInput,
    PublicQuoteValidationError,
    create_public_freight_quote,
    list_enabled_cities,
    list_enabled_states,
    list_enabled_zips,
)

router = APIRouter(prefix="/public-quotes", tags=["public-quotes"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def _to_input(body: PublicQuoteCreate) -> PublicQuoteInput:
    return PublicQuoteInput(
        issued_at=body.issued_at,
        client_company_name=body.client_company_name,
        client_email=body.client_email,
        client_phone=body.client_phone,
        executive_name=body.executive_name,
        executive_email=body.executive_email,
        executive_phone=body.executive_phone,
        origin_state=body.origin_state,
        origin_city=body.origin_city,
        origin_zip=body.origin_zip,
        destination_state=body.destination_state,
        destination_city=body.destination_city,
        destination_zip=body.destination_zip,
        service_type=body.service_type,
        equipment_type=body.equipment_type,
        commodity=body.commodity,
        weight_lb=body.weight_lb,
        length_in=body.length_in,
        width_in=body.width_in,
        height_in=body.height_in,
        packaging_type=body.packaging_type,
        packaging_quantity=body.packaging_quantity,
        special_requirements=body.special_requirements,
    )


@router.get("/locations/states", response_model=PublicQuoteStatesResponse)
def quote_states() -> PublicQuoteStatesResponse:
    try:
        states = list_enabled_states()
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteStatesResponse(
        states=[PublicQuoteState(code=item["code"], name=item["name"]) for item in states]
    )


@router.get("/locations/cities", response_model=PublicQuoteCitiesResponse)
def quote_cities(
    state: Annotated[str, Query(min_length=2, max_length=2)],
) -> PublicQuoteCitiesResponse:
    try:
        cities = list_enabled_cities(state)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteCitiesResponse(cities=cities)


@router.get("/locations/zips", response_model=PublicQuoteZipsResponse)
def quote_zips(
    state: Annotated[str, Query(min_length=2, max_length=2)],
    city: Annotated[str, Query(min_length=1, max_length=80)],
) -> PublicQuoteZipsResponse:
    try:
        zips = list_enabled_zips(state, city)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteZipsResponse(zips=zips)


@router.post("", response_model=PublicQuoteCreated, status_code=201)
@limit_auth(PUBLIC_QUOTE_SUBMIT_LIMIT)
def submit_public_quote(body: PublicQuoteCreate, request: Request) -> PublicQuoteCreated:
    try:
        stored = create_public_freight_quote(_to_input(body), source_ip=_client_ip(request))
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteCreated(
        quote_number=stored.quote_number,
        issued_at=stored.issued_at,
        valid_until=stored.valid_until,
    )
