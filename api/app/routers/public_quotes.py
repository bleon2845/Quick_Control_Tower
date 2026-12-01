"""Freight quote routes.

Location and port lookups are public. Customer names, BDM names and quote
creation require a signed-in company user with Transportation access.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.app.dependencies import require_company_user, require_page_access
from api.app.rate_limit import PUBLIC_QUOTE_LOOKUP_LIMIT, PUBLIC_QUOTE_SUBMIT_LIMIT, limit_auth
from qct.modules.quotes.api import submit_client_quote_request
from qct.modules.quotes.application.commands.submit_client_quote_request import SubmitClientQuoteRequest
from qct.modules.quotes.interface.schemas import ClientQuoteRequestIn, ClientQuoteRequestOut
from api.app.schemas.public_quotes import (
    PublicQuoteBdmsResponse,
    PublicQuoteCitiesResponse,
    PublicQuoteCityMatch,
    PublicQuoteCitySearchResponse,
    PublicQuoteCreate,
    PublicQuoteCreated,
    PublicQuoteCustomer,
    PublicQuoteCustomersResponse,
    PublicQuoteLocationLookupResponse,
    PublicQuoteLocationMatch,
    PublicQuotePort,
    PublicQuotePlaceMatch,
    PublicQuotePlaceSearchResponse,
    PublicQuotePortsResponse,
    PublicQuoteState,
    PublicQuoteStatesResponse,
    PublicQuoteZipsResponse,
)
from services.public_freight_quotes import (
    PublicQuoteInput,
    PublicQuoteValidationError,
    create_public_freight_quote,
    list_commercial_bdms,
    list_enabled_cities,
    list_enabled_states,
    list_enabled_zips,
    list_locations_by_zip,
    list_ports,
    list_ports_by_zip,
    search_cities,
    search_places,
    search_quote_customers,
)

router = APIRouter(prefix="/public-quotes", tags=["public-quotes"])

_STAFF_ONLY = [Depends(require_company_user), Depends(require_page_access("brokerage"))]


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
        preparer_email=body.preparer_email,
        client_phone=body.client_phone,
        customer_not_in_catalog=body.customer_not_in_catalog,
        assigned_bdm=body.assigned_bdm,
        origin_state=body.origin_state,
        origin_city=body.origin_city,
        origin_zip=body.origin_zip,
        destination_state=body.destination_state,
        destination_city=body.destination_city,
        destination_zip=body.destination_zip,
        origin_country=body.origin_country,
        origin_location_name=body.origin_location_name,
        origin_address=body.origin_address,
        destination_country=body.destination_country,
        destination_location_name=body.destination_location_name,
        destination_address=body.destination_address,
        drayage_port_side=body.drayage_port_side,
        service_type=body.service_type,
        equipment_type=body.equipment_type,
        rate_type=body.rate_type,
        commodity=body.commodity,
        weight_lb=body.weight_lb,
        length_in=body.length_in,
        width_in=body.width_in,
        height_in=body.height_in,
        packaging_type=body.packaging_type,
        packaging_quantity=body.packaging_quantity,
        special_requirements=body.special_requirements,
        cost_amount=body.cost_amount,
        sale_amount=body.sale_amount,
        quote_status=body.quote_status,
        service_number=body.service_number,
        price_confirmed=body.price_confirmed,
        email_subject=body.email_subject,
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


@router.get("/locations/cities/search", response_model=PublicQuoteCitySearchResponse)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_cities_search(
    request: Request,
    q: Annotated[str, Query(min_length=2, max_length=80)],
    state: Annotated[str | None, Query(min_length=2, max_length=2)] = None,
) -> PublicQuoteCitySearchResponse:
    try:
        cities = search_cities(q, state_code=state)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteCitySearchResponse(cities=[PublicQuoteCityMatch(**item) for item in cities])


@router.get("/locations/places", response_model=PublicQuotePlaceSearchResponse)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_places(
    request: Request,
    country: Annotated[str | None, Query(max_length=40)] = None,
    state: Annotated[str | None, Query(max_length=2)] = None,
    city: Annotated[str | None, Query(max_length=80)] = None,
    zip_code: Annotated[str | None, Query(max_length=12, alias="zip")] = None,
) -> PublicQuotePlaceSearchResponse:
    try:
        places = search_places(country=country, state_code=state, city=city, zip_prefix=zip_code)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuotePlaceSearchResponse(places=[PublicQuotePlaceMatch(**item) for item in places])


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


@router.get("/locations/lookup", response_model=PublicQuoteLocationLookupResponse)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_locations_by_zip(
    request: Request,
    zip_code: Annotated[str, Query(min_length=2, max_length=12, alias="zip")],
    state: Annotated[str | None, Query(min_length=2, max_length=2)] = None,
) -> PublicQuoteLocationLookupResponse:
    try:
        locations = list_locations_by_zip(zip_code, state_code=state)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteLocationLookupResponse(
        locations=[PublicQuoteLocationMatch(**item) for item in locations]
    )


@router.get("/ports", response_model=PublicQuotePortsResponse)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_ports(request: Request) -> PublicQuotePortsResponse:
    try:
        ports = list_ports()
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuotePortsResponse(ports=[PublicQuotePort(**item) for item in ports])


@router.get("/ports/lookup", response_model=PublicQuotePortsResponse)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_ports_by_zip(
    request: Request,
    zip_code: Annotated[str, Query(min_length=2, max_length=12, alias="zip")],
) -> PublicQuotePortsResponse:
    try:
        ports = list_ports_by_zip(zip_code)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuotePortsResponse(ports=[PublicQuotePort(**item) for item in ports])


@router.get("/customers", response_model=PublicQuoteCustomersResponse, dependencies=_STAFF_ONLY)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_customers(
    request: Request,
    q: Annotated[str, Query(min_length=2, max_length=80)],
) -> PublicQuoteCustomersResponse:
    try:
        customers = search_quote_customers(q)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteCustomersResponse(
        customers=[PublicQuoteCustomer(**item) for item in customers]
    )


@router.get("/bdms", response_model=PublicQuoteBdmsResponse, dependencies=_STAFF_ONLY)
@limit_auth(PUBLIC_QUOTE_LOOKUP_LIMIT)
def quote_bdms(request: Request) -> PublicQuoteBdmsResponse:
    try:
        bdms = list_commercial_bdms()
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PublicQuoteBdmsResponse(bdms=bdms)


@router.post("", response_model=PublicQuoteCreated, status_code=201, dependencies=_STAFF_ONLY)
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


@router.post("/requests", response_model=ClientQuoteRequestOut, status_code=201)
@limit_auth(PUBLIC_QUOTE_SUBMIT_LIMIT)
def submit_client_quote(body: ClientQuoteRequestIn, request: Request) -> ClientQuoteRequestOut:
    """A visitor asks for a quote. The server assigns status, price and date."""
    try:
        number = submit_client_quote_request(
            SubmitClientQuoteRequest(**body.model_dump()),
            source_ip=_client_ip(request),
        )
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ClientQuoteRequestOut(quote_number=number)
