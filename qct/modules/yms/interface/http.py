"""Traduce HTTP a casos de uso de YMS."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Annotated, Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError

from api.app.dependencies import (
    AuthContext,
    get_effective_features,
    require_auth_context,
    require_feature,
    require_page_access,
)
from qct.core.db.schema_guard import SchemaMissingError
from qct.modules.yms.application.commands.create_confirmed_appointment import (
    CreateConfirmedAppointment,
)
from qct.modules.yms.application.commands.request_appointment import RequestAppointment
from qct.modules.yms.application.queries.get_appointment import GetAppointment
from qct.modules.yms.application.queries.get_available_slots import GetAvailableSlots
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard
from qct.modules.yms.application.queries.list_catalog import (
    ListClients,
    ListDocks,
    ListReasonCodes,
    ListSites,
)
from qct.modules.yms.application.scope import (
    YmsActor,
    YmsClientNotConfigured,
    YmsForbidden,
)
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    ClientRequired,
    DirectionNotEnabled,
    DockNotAvailable,
    InvalidEmail,
    InvalidSlot,
    InvalidTransition,
    NonexistentLocalTime,
    NothingToRevert,
    OutsideOperatingWindow,
    ReasonRequired,
    SiteClosed,
    SiteNotFound,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.interface.schemas import (
    AppointmentCreatedOut,
    AppointmentDetailOut,
    AvailableSlotOut,
    ClientOut,
    CreateAppointmentIn,
    DockBoardOut,
    DockOut,
    ReasonCodeOut,
    SiteOut,
)
from qct.modules.yms.wiring import (
    create_confirmed_appointment_handler,
    get_appointment_handler,
    get_available_slots_handler,
    get_dock_board_handler,
    list_clients_handler,
    list_docks_handler,
    list_reason_codes_handler,
    list_sites_handler,
    request_appointment_handler,
    resolve_actor_scope,
)
from services.user_features import feature_allows

router = APIRouter(
    prefix="/yms",
    tags=["yms"],
    dependencies=[Depends(require_page_access("yms"))],
)


def _map_error(exc: Exception) -> None:
    if isinstance(exc, SchemaMissingError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "YMS schema is missing. Apply scripts/133_yms_schema.sql "
                "and scripts/134_yms_feature_catalog.sql."
            ),
        ) from exc
    if isinstance(exc, YmsClientNotConfigured):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    if isinstance(exc, YmsForbidden):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    if isinstance(
        exc,
        (
            InvalidSlot,
            OutsideOperatingWindow,
            NonexistentLocalTime,
            InvalidEmail,
            ReasonRequired,
            DirectionNotEnabled,
            ClientRequired,
            SiteClosed,
        ),
    ):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if isinstance(exc, VersionConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Someone changed this appointment. Reload.",
        ) from exc
    if isinstance(exc, (DockNotAvailable, InvalidTransition, NothingToRevert)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if isinstance(exc, (AppointmentNotFound, SiteNotFound)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, IntegrityError):
        message = str(getattr(exc, "orig", exc))
        if "ux_appointment_source_ref" in message:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="duplicate",
            ) from exc
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="conflict") from exc
    if isinstance(exc, YmsError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise exc


def _run(factory: Callable[[], Any], call: Callable[[Any], Any]) -> Any:
    try:
        handler = factory()
        return call(handler)
    except Exception as exc:
        _map_error(exc)
        raise


def _actor(
    auth: AuthContext,
    features: dict[str, Any],
) -> YmsActor:
    return YmsActor(
        user_id=auth.user.id,
        user_type=auth.user.user_type,
        client_shortname=auth.user.client_shortname,
        features=features,
    )


def _scope_for(auth: AuthContext, features: dict[str, Any]):
    try:
        return resolve_actor_scope(_actor(auth, features))
    except Exception as exc:
        _map_error(exc)
        raise


def _require_any_feature(
    features: dict[str, Any],
    keys: tuple[str, ...],
    *,
    write: bool = False,
) -> None:
    if features.get("full_access"):
        return
    for key in keys:
        if feature_allows(features, "yms", key, write=write):
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Feature access required",
    )


def _refs(body: CreateAppointmentIn) -> tuple[AppointmentReference, ...]:
    try:
        return tuple(
            AppointmentReference(ReferenceType(item.type), item.value)
            for item in body.references
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/sites", response_model=list[SiteOut])
def get_sites(
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> list[SiteOut]:
    del auth, features
    rows = _run(list_sites_handler, lambda h: h(ListSites()))
    return [SiteOut.from_row(row) for row in rows]


@router.get("/sites/{site_id}/docks", response_model=list[DockOut])
def get_docks(
    site_id: int,
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> list[DockOut]:
    scope = _scope_for(auth, features)
    rows = _run(list_docks_handler, lambda h: h(ListDocks(site_id=site_id, scope=scope)))
    return [DockOut.from_row(row) for row in rows]


@router.get("/clients", response_model=list[ClientOut])
def get_clients(
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> list[ClientOut]:
    scope = _scope_for(auth, features)
    rows = _run(list_clients_handler, lambda h: h(ListClients(scope=scope)))
    return [ClientOut.from_row(row) for row in rows]


@router.get("/reason-codes", response_model=list[ReasonCodeOut])
def get_reason_codes(
    action: Annotated[str, Query(min_length=1)],
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
) -> list[ReasonCodeOut]:
    del auth
    rows = _run(list_reason_codes_handler, lambda h: h(ListReasonCodes(action=action)))
    return [ReasonCodeOut.from_row(row) for row in rows]


@router.get("/board", response_model=DockBoardOut)
def get_board(
    site_id: Annotated[int, Query()],
    date: Annotated[date, Query()],
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> DockBoardOut:
    scope = _scope_for(auth, features)
    result = _run(
        get_dock_board_handler,
        lambda h: h(
            GetDockBoard(
                site_id=site_id,
                day=date,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return DockBoardOut.from_result(result)


@router.get("/slots", response_model=list[AvailableSlotOut])
def get_slots(
    site_id: Annotated[int, Query()],
    date: Annotated[date, Query()],
    duration_minutes: Annotated[int, Query(ge=15)],
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> list[AvailableSlotOut]:
    _require_any_feature(features, ("create_request", "create_confirmed"))
    scope = _scope_for(auth, features)
    rows = _run(
        get_available_slots_handler,
        lambda h: h(
            GetAvailableSlots(
                site_id=site_id,
                day=date,
                duration_minutes=duration_minutes,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return [AvailableSlotOut.from_view(row) for row in rows]


@router.get("/appointments/{number}", response_model=AppointmentDetailOut)
def get_appointment(
    number: str,
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    result = _run(
        get_appointment_handler,
        lambda h: h(
            GetAppointment(
                number=number,
                scope=scope,
                features=features,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return AppointmentDetailOut.from_result(result)


@router.post(
    "/requests",
    response_model=AppointmentCreatedOut,
    status_code=status.HTTP_201_CREATED,
)
def post_request(
    body: CreateAppointmentIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "create_request", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentCreatedOut:
    scope = _scope_for(auth, features)
    result = _run(
        request_appointment_handler,
        lambda h: h(
            RequestAppointment(
                site_id=body.site_id,
                client_id=body.client_id,
                start_at=body.start_at,
                duration_minutes=body.duration_minutes,
                references=_refs(body),
                notify_emails=tuple(body.notify_emails),
                notes=body.notes,
                carrier=body.carrier,
                vehicle_type=body.vehicle_type,
                container_or_trailer=body.container_or_trailer,
                plate=body.plate,
                driver_name=body.driver_name,
                driver_phone=body.driver_phone,
                expected_pallets=body.expected_pallets,
                expected_cartons=body.expected_cartons,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return AppointmentCreatedOut.from_result(result)


@router.post(
    "/appointments",
    response_model=AppointmentCreatedOut,
    status_code=status.HTTP_201_CREATED,
)
def post_appointment(
    body: CreateAppointmentIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "create_confirmed", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentCreatedOut:
    scope = _scope_for(auth, features)
    if body.suggested_dock_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="suggested_dock_id is required",
        )
    if body.client_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="client_id is required",
        )
    result = _run(
        create_confirmed_appointment_handler,
        lambda h: h(
            CreateConfirmedAppointment(
                site_id=body.site_id,
                client_id=body.client_id,
                start_at=body.start_at,
                duration_minutes=body.duration_minutes,
                suggested_dock_id=body.suggested_dock_id,
                references=_refs(body),
                notify_emails=tuple(body.notify_emails),
                notes=body.notes,
                carrier=body.carrier,
                vehicle_type=body.vehicle_type,
                container_or_trailer=body.container_or_trailer,
                plate=body.plate,
                driver_name=body.driver_name,
                driver_phone=body.driver_phone,
                expected_pallets=body.expected_pallets,
                expected_cartons=body.expected_cartons,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return AppointmentCreatedOut.from_result(result)
