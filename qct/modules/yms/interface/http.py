"""Traduce HTTP a casos de uso de YMS."""

from __future__ import annotations

import logging
import time
from datetime import date, datetime, timezone
from typing import Annotated, Any, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError

from api.app.dependencies import (
    AuthContext,
    get_effective_features,
    require_auth_context,
    require_feature,
    require_page_access,
)
from qct.core.db.schema_guard import SchemaMissingError
from qct.modules.yms.application.commands.add_closure import AddClosure
from qct.modules.yms.application.commands.approve_appointment import ApproveAppointment
from qct.modules.yms.application.commands.cancel_appointment import CancelAppointment
from qct.modules.yms.application.commands.check_in_appointment import CheckInAppointment
from qct.modules.yms.application.commands.complete_appointment import CompleteAppointment
from qct.modules.yms.application.commands.create_dock_settings import CreateDock
from qct.modules.yms.application.commands.dock_in_appointment import DockInAppointment
from qct.modules.yms.application.commands.import_us_holidays import ImportUsHolidays
from qct.modules.yms.application.commands.mark_no_show_appointment import (
    MarkNoShowAppointment,
)
from qct.modules.yms.application.commands.modify_appointment import ModifyAppointment
from qct.modules.yms.application.commands.reject_appointment import RejectAppointment
from qct.modules.yms.application.commands.remove_closure import RemoveClosure
from qct.modules.yms.application.commands.request_appointment import RequestAppointment
from qct.modules.yms.application.commands.reschedule_appointment import (
    RescheduleAppointment,
)
from qct.modules.yms.application.commands.revert_appointment import RevertAppointment
from qct.modules.yms.application.commands.update_dock_settings import UpdateDock
from qct.modules.yms.application.commands.update_driver import UpdateDriver
from qct.modules.yms.application.commands.update_site_tolerances import UpdateSiteTolerances
from qct.modules.yms.application.commands.update_weekly_hours import UpdateWeeklyHours
from qct.modules.yms.application.queries.get_appointment import GetAppointment
from qct.modules.yms.application.queries.get_available_ends import GetAvailableEnds
from qct.modules.yms.application.queries.get_available_slots import GetAvailableSlots
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard
from qct.modules.yms.application.queries.get_dock_options import GetDockOptions
from qct.modules.yms.application.queries.get_site_settings import GetSiteSettings
from qct.modules.yms.application.queries.list_catalog import (
    ListClients,
    ListDocks,
    ListReasonCodes,
    ListSites,
)
from qct.modules.yms.application.queries.preview_us_holidays import PreviewUsHolidays
from qct.modules.yms.application.scope import (
    YmsActor,
    YmsClientNotConfigured,
    YmsForbidden,
)
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.dock import Direction, DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    ActiveAppointmentsConflict,
    AppointmentNotFound,
    ClientRequired,
    ClosureAlreadyExists,
    ClosureNotFound,
    ConfigVersionConflict,
    DirectionNotEnabled,
    DockCodeExists,
    DockNotAvailable,
    DockNotFound,
    InvalidConfig,
    InvalidEmail,
    InvalidSlot,
    InvalidTransition,
    NonexistentLocalTime,
    NothingToRevert,
    OutOfServiceNoteRequired,
    OutsideOperatingWindow,
    ReasonRequired,
    SiteClosed,
    SiteNotFound,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.weekly_hours import WeekdayHoursDraft
from qct.modules.yms.interface.schemas import (
    AddClosureIn,
    AppointmentCreatedOut,
    AppointmentDetailOut,
    ApproveAppointmentIn,
    AvailableEndOut,
    AvailableSlotOut,
    CheckInAppointmentIn,
    ClientOut,
    CompleteAppointmentIn,
    CreateAppointmentIn,
    CreateDockIn,
    DockBoardOut,
    DockInAppointmentIn,
    DockOptionOut,
    DockOut,
    ImportUsHolidaysIn,
    MeOut,
    ModifyAppointmentIn,
    NextReservedOut,
    ReasonActionIn,
    ReasonCodeOut,
    RemoveClosureIn,
    RescheduleAppointmentIn,
    SettingsSavedOut,
    SiteOut,
    SiteSettingsOut,
    UpdateDockIn,
    UpdateDriverIn,
    UpdateTolerancesIn,
    UpdateWeeklyHoursIn,
    UsHolidayPreviewOut,
)
from qct.modules.yms.wiring import (
    add_closure_handler,
    approve_appointment_handler,
    cancel_appointment_handler,
    check_in_appointment_handler,
    complete_appointment_handler,
    create_dock_settings_handler,
    dock_in_appointment_handler,
    get_appointment_handler,
    get_available_ends_handler,
    get_available_slots_handler,
    get_dock_board_handler,
    get_dock_options_handler,
    get_site_settings_handler,
    import_us_holidays_handler,
    list_clients_handler,
    list_docks_handler,
    list_reason_codes_handler,
    list_sites_handler,
    mark_no_show_appointment_handler,
    modify_appointment_handler,
    preview_us_holidays_handler,
    reject_appointment_handler,
    remove_closure_handler,
    request_appointment_handler,
    reschedule_appointment_handler,
    resolve_actor_scope,
    revert_appointment_handler,
    update_dock_settings_handler,
    update_driver_handler,
    update_site_tolerances_handler,
    update_weekly_hours_handler,
)
from services.user_features import feature_allows, list_feature_catalog

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/yms",
    tags=["yms"],
    dependencies=[Depends(require_page_access("yms"))],
)


def _server_timing(response: Response, *, endpoint: str, site_id: int, started: float) -> None:
    # Duración del handler; no incluye las Depends de auth/features.
    duration_ms = (time.perf_counter() - started) * 1000.0
    response.headers["Server-Timing"] = f"total;dur={duration_ms:.1f}"
    logger.info(
        "yms.%s duration_ms=%.1f site_id=%s",
        endpoint,
        duration_ms,
        site_id,
    )


def _enabled_actions(features: dict) -> list[str]:
    if features.get("full_access"):
        return sorted(
            item["feature_key"]
            for item in list_feature_catalog(assignable_only=False)
            if item.get("page_key") == "yms"
        )
    result: list[str] = []
    for item in features.get("items") or []:
        if item.get("page_key") != "yms":
            continue
        if item.get("feature_key") == "view_board":
            if item.get("can_read") or item.get("can_write"):
                result.append("view_board")
        elif item.get("can_write"):
            result.append(str(item.get("feature_key")))
    return sorted(set(result))


def _map_error(exc: Exception) -> None:
    if isinstance(exc, SchemaMissingError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YMS schema is missing. Apply the pending YMS migrations.",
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
            InvalidConfig,
            OutOfServiceNoteRequired,
        ),
    ):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if isinstance(exc, VersionConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "version_conflict",
                "message": "Someone changed this appointment. Reload.",
            },
        ) from exc
    if isinstance(exc, ConfigVersionConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    if isinstance(exc, ActiveAppointmentsConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "active_appointments",
                "message": str(exc),
                "numbers": list(exc.numbers),
            },
        ) from exc
    if isinstance(exc, DockNotAvailable):
        if exc.busy_with:
            detail: dict[str, object] = {
                "code": "dock_busy",
                "message": str(exc),
                "numbers": [exc.busy_with],
            }
        else:
            detail = {
                "code": "no_dock_available",
                "message": "No docks are free at that time.",
            }
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc
    if isinstance(exc, InvalidTransition):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "invalid_transition", "message": str(exc)},
        ) from exc
    if isinstance(
        exc,
        (
            NothingToRevert,
            ClosureAlreadyExists,
            DockCodeExists,
        ),
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if isinstance(exc, (AppointmentNotFound, SiteNotFound, DockNotFound, ClosureNotFound)):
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


def _parse_hhmm(value: str | None) -> Any:
    from datetime import time as time_cls

    if value is None:
        return None
    parts = value.split(":")
    if len(parts) != 2:
        raise HTTPException(status_code=422, detail=f"invalid time {value!r}")
    try:
        hour, minute = int(parts[0]), int(parts[1])
        return time_cls(hour, minute)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"invalid time {value!r}") from exc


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


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _cargo_quantity(body: CreateAppointmentIn) -> int | None:
    if body.material_type == "cartons":
        return body.expected_cartons
    return body.expected_pallets


def _refs(body: CreateAppointmentIn) -> tuple[AppointmentReference, ...]:
    try:
        return tuple(
            AppointmentReference(ReferenceType(item.type), item.value)
            for item in body.references
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/me", response_model=MeOut)
def get_me(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> MeOut:
    scope = _scope_for(auth, features)
    enabled_actions = _enabled_actions(features)
    if not scope.is_client or scope.client is None:
        return MeOut(is_client=False, enabled_actions=enabled_actions)
    return MeOut(
        is_client=True,
        client_id=scope.client.id,
        shortname=scope.client.shortname,
        name=scope.client.name,
        enabled_actions=enabled_actions,
    )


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
    response: Response,
    auth: Annotated[AuthContext, Depends(require_feature("yms", "view_board"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> DockBoardOut:
    started = time.perf_counter()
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
    _server_timing(response, endpoint="board", site_id=site_id, started=started)
    return DockBoardOut.from_result(result)


@router.get("/slots", response_model=list[AvailableSlotOut])
def get_slots(
    site_id: Annotated[int, Query()],
    date: Annotated[date, Query()],
    duration_minutes: Annotated[int, Query(ge=15)],
    response: Response,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
    direction: Annotated[Literal["inbound", "outbound"], Query()] = "inbound",
) -> list[AvailableSlotOut]:
    started = time.perf_counter()
    _require_any_feature(features, ("create_request",))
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
                direction=Direction(direction),
            )
        ),
    )
    _server_timing(response, endpoint="slots", site_id=site_id, started=started)
    return [AvailableSlotOut.from_view(row) for row in rows]


@router.get("/slots/ends", response_model=list[AvailableEndOut])
def get_slot_ends(
    site_id: Annotated[int, Query()],
    date: Annotated[date, Query()],
    start_at: Annotated[datetime, Query()],
    response: Response,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
    direction: Annotated[Literal["inbound", "outbound"], Query()] = "inbound",
) -> list[AvailableEndOut]:
    started = time.perf_counter()
    _require_any_feature(features, ("create_request",))
    scope = _scope_for(auth, features)
    rows = _run(
        get_available_ends_handler,
        lambda h: h(
            GetAvailableEnds(
                site_id=site_id,
                day=date,
                start_at=start_at,
                scope=scope,
                now=datetime.now(timezone.utc),
                direction=Direction(direction),
            )
        ),
    )
    _server_timing(response, endpoint="slots_ends", site_id=site_id, started=started)
    return [AvailableEndOut(end_at=row) for row in rows]


def _detail_out(number: str, scope, features: dict, now: datetime) -> AppointmentDetailOut:
    result = _run(
        get_appointment_handler,
        lambda h: h(
            GetAppointment(number=number, scope=scope, features=features, now=now)
        ),
    )
    return AppointmentDetailOut.from_result(result)


@router.patch("/appointments/{number}/driver", response_model=AppointmentDetailOut)
def patch_driver(
    number: str,
    body: UpdateDriverIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        update_driver_handler,
        lambda h: h(
            UpdateDriver(
                number=number,
                driver_name=_clean(body.driver_name),
                driver_phone=_clean(body.driver_phone),
                plate=_clean(body.plate),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/approve", response_model=AppointmentDetailOut)
def post_approve(
    number: str,
    body: ApproveAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        approve_appointment_handler,
        lambda h: h(
            ApproveAppointment(
                number=number,
                suggested_dock_id=body.suggested_dock_id,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/reject", response_model=AppointmentDetailOut)
def post_reject(
    number: str,
    body: ReasonActionIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        reject_appointment_handler,
        lambda h: h(
            RejectAppointment(
                number=number,
                reason_code=body.reason_code,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/cancel", response_model=AppointmentDetailOut)
def post_cancel(
    number: str,
    body: ReasonActionIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        cancel_appointment_handler,
        lambda h: h(
            CancelAppointment(
                number=number,
                reason_code=body.reason_code,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/reschedule", response_model=AppointmentDetailOut)
def post_reschedule(
    number: str,
    body: RescheduleAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        reschedule_appointment_handler,
        lambda h: h(
            RescheduleAppointment(
                number=number,
                start_at=body.start_at,
                duration_minutes=body.duration_minutes,
                reason_code=body.reason_code,
                comment=_clean(body.comment),
                suggested_dock_id=body.suggested_dock_id,
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.patch("/appointments/{number}", response_model=AppointmentDetailOut)
def patch_appointment(
    number: str,
    body: ModifyAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    fields_set = frozenset(body.model_fields_set) - {"version"}
    references = None
    if "references" in body.model_fields_set and body.references is not None:
        references = tuple(
            AppointmentReference(ReferenceType(item.type), item.value)
            for item in body.references
        )
    elif "references" in body.model_fields_set:
        references = ()
    notify_emails = None
    if "notify_emails" in body.model_fields_set:
        notify_emails = tuple(body.notify_emails or ())
    _run(
        modify_appointment_handler,
        lambda h: h(
            ModifyAppointment(
                number=number,
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
                fields_set=fields_set,
                references=references,
                notify_emails=notify_emails,
                notes=body.notes,
                carrier=_clean(body.carrier) if "carrier" in body.model_fields_set else None,
                vehicle_type=body.vehicle_type,
                container_or_trailer=(
                    _clean(body.container_or_trailer)
                    if "container_or_trailer" in body.model_fields_set
                    else None
                ),
                plate=_clean(body.plate) if "plate" in body.model_fields_set else None,
                driver_name=(
                    _clean(body.driver_name) if "driver_name" in body.model_fields_set else None
                ),
                driver_phone=(
                    _clean(body.driver_phone) if "driver_phone" in body.model_fields_set else None
                ),
                quantity=body.quantity,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/check-in", response_model=AppointmentDetailOut)
def post_check_in(
    number: str,
    body: CheckInAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        check_in_appointment_handler,
        lambda h: h(
            CheckInAppointment(
                number=number,
                observed_plate=_clean(body.observed_plate),
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/dock-in", response_model=AppointmentDetailOut)
def post_dock_in(
    number: str,
    body: DockInAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        dock_in_appointment_handler,
        lambda h: h(
            DockInAppointment(
                number=number,
                dock_id=body.dock_id,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/complete", response_model=AppointmentDetailOut)
def post_complete(
    number: str,
    body: CompleteAppointmentIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        complete_appointment_handler,
        lambda h: h(
            CompleteAppointment(
                number=number,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/no-show", response_model=AppointmentDetailOut)
def post_no_show(
    number: str,
    body: ReasonActionIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        mark_no_show_appointment_handler,
        lambda h: h(
            MarkNoShowAppointment(
                number=number,
                reason_code=body.reason_code,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.post("/appointments/{number}/revert", response_model=AppointmentDetailOut)
def post_revert(
    number: str,
    body: ReasonActionIn,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
) -> AppointmentDetailOut:
    scope = _scope_for(auth, features)
    now = datetime.now(timezone.utc)
    _run(
        revert_appointment_handler,
        lambda h: h(
            RevertAppointment(
                number=number,
                reason_code=body.reason_code,
                comment=_clean(body.comment),
                expected_version=body.version,
                actor_user_id=auth.user.id,
                scope=scope,
                features=features,
                now=now,
            )
        ),
    )
    return _detail_out(number, scope, features, now)


@router.get("/appointments/{number}/dock-options", response_model=list[DockOptionOut])
def get_appointment_dock_options(
    number: str,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    features: Annotated[dict, Depends(get_effective_features)],
    start_at: Annotated[datetime | None, Query()] = None,
    duration_minutes: Annotated[int | None, Query()] = None,
    purpose: Annotated[Literal["schedule", "dock_in"], Query()] = "schedule",
) -> list[DockOptionOut]:
    scope = _scope_for(auth, features)
    rows = _run(
        get_dock_options_handler,
        lambda h: h(
            GetDockOptions(
                number=number,
                start_at=start_at,
                duration_minutes=duration_minutes,
                scope=scope,
                features=features,
                now=datetime.now(timezone.utc),
                purpose=purpose,
            )
        ),
    )
    return [
        DockOptionOut(
            dock_id=row.dock_id,
            code=row.code,
            kind=row.kind,
            direction=row.direction,
            is_active=row.is_active,
            out_of_service_note=row.out_of_service_note,
            can_serve=row.can_serve,
            available=row.available,
            busy_with=row.busy_with,
            next_reserved=(
                None
                if row.next_reserved is None
                else NextReservedOut(
                    number=row.next_reserved.number,
                    start_at=row.next_reserved.start_at,
                )
            ),
        )
        for row in rows
    ]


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
                receiving_type=ReceivingType(body.receiving_type),
                material_type=(
                    None if body.material_type is None else MaterialType(body.material_type)
                ),
                quantity=_cargo_quantity(body),
                direction=Direction(body.direction),
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return AppointmentCreatedOut.from_result(result)


@router.get("/sites/{site_id}/settings", response_model=SiteSettingsOut)
def get_site_settings(
    site_id: int,
    auth: Annotated[AuthContext, Depends(require_feature("yms", "configure"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SiteSettingsOut:
    scope = _scope_for(auth, features)
    result = _run(
        get_site_settings_handler,
        lambda h: h(
            GetSiteSettings(
                site_id=site_id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SiteSettingsOut.from_result(result)


@router.get(
    "/sites/{site_id}/settings/us-holidays",
    response_model=list[UsHolidayPreviewOut],
)
def preview_us_holidays(
    site_id: int,
    year: Annotated[int, Query()],
    auth: Annotated[AuthContext, Depends(require_feature("yms", "configure"))],
    features: Annotated[dict, Depends(get_effective_features)],
) -> list[UsHolidayPreviewOut]:
    scope = _scope_for(auth, features)
    rows = _run(
        preview_us_holidays_handler,
        lambda h: h(
            PreviewUsHolidays(
                site_id=site_id,
                year=year,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return [UsHolidayPreviewOut.from_row(row) for row in rows]


@router.put("/sites/{site_id}/settings/weekly-hours", response_model=SettingsSavedOut)
def put_weekly_hours(
    site_id: int,
    body: UpdateWeeklyHoursIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    drafts = tuple(
        WeekdayHoursDraft(
            weekday=day.weekday,
            is_working=day.is_working,
            opens_at=_parse_hhmm(day.opens_at),
            closes_at=_parse_hhmm(day.closes_at),
        )
        for day in body.days
    )
    updated_at = _run(
        update_weekly_hours_handler,
        lambda h: h(
            UpdateWeeklyHours(
                site_id=site_id,
                drafts=drafts,
                expected_updated_at=body.expected_updated_at,
                confirm=body.confirm,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)


@router.put("/sites/{site_id}/settings/tolerances", response_model=SettingsSavedOut)
def put_tolerances(
    site_id: int,
    body: UpdateTolerancesIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    updated_at = _run(
        update_site_tolerances_handler,
        lambda h: h(
            UpdateSiteTolerances(
                site_id=site_id,
                late_tolerance_minutes=body.late_tolerance_minutes,
                no_show_after_minutes=body.no_show_after_minutes,
                min_appointment_minutes=body.min_appointment_minutes,
                duration_step_minutes=body.duration_step_minutes,
                expected_updated_at=body.expected_updated_at,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)


@router.post("/sites/{site_id}/settings/closures", response_model=SettingsSavedOut)
def post_closure(
    site_id: int,
    body: AddClosureIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    _row, updated_at = _run(
        add_closure_handler,
        lambda h: h(
            AddClosure(
                site_id=site_id,
                closed_on=body.closed_on,
                reason=body.reason,
                expected_updated_at=body.expected_updated_at,
                confirm=body.confirm,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)


@router.delete(
    "/sites/{site_id}/settings/closures/{closure_id}",
    response_model=SettingsSavedOut,
)
def delete_closure(
    site_id: int,
    closure_id: int,
    body: RemoveClosureIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    updated_at = _run(
        remove_closure_handler,
        lambda h: h(
            RemoveClosure(
                site_id=site_id,
                closure_id=closure_id,
                expected_updated_at=body.expected_updated_at,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)


@router.post(
    "/sites/{site_id}/settings/us-holidays",
    response_model=SettingsSavedOut,
)
def post_us_holidays(
    site_id: int,
    body: ImportUsHolidaysIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    inserted, updated_at = _run(
        import_us_holidays_handler,
        lambda h: h(
            ImportUsHolidays(
                site_id=site_id,
                year=body.year,
                dates=tuple(body.dates),
                expected_updated_at=body.expected_updated_at,
                confirm=body.confirm,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at, inserted=inserted)


@router.post("/sites/{site_id}/settings/docks", response_model=SettingsSavedOut)
def post_dock(
    site_id: int,
    body: CreateDockIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    _dock, updated_at = _run(
        create_dock_settings_handler,
        lambda h: h(
            CreateDock(
                site_id=site_id,
                code=body.code,
                name=body.name,
                kind=DockKind(body.kind),
                direction=DockDirection(body.direction),
                sort_order=body.sort_order,
                expected_updated_at=body.expected_updated_at,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)


@router.patch(
    "/sites/{site_id}/settings/docks/{dock_id}",
    response_model=SettingsSavedOut,
)
def patch_dock(
    site_id: int,
    dock_id: int,
    body: UpdateDockIn,
    auth: Annotated[
        AuthContext, Depends(require_feature("yms", "configure", write=True))
    ],
    features: Annotated[dict, Depends(get_effective_features)],
) -> SettingsSavedOut:
    scope = _scope_for(auth, features)
    _dock, updated_at = _run(
        update_dock_settings_handler,
        lambda h: h(
            UpdateDock(
                site_id=site_id,
                dock_id=dock_id,
                name=body.name,
                kind=DockKind(body.kind),
                direction=DockDirection(body.direction),
                sort_order=body.sort_order,
                is_active=body.is_active,
                out_of_service_note=body.out_of_service_note,
                expected_updated_at=body.expected_updated_at,
                confirm=body.confirm,
                actor_user_id=auth.user.id,
                scope=scope,
                now=datetime.now(timezone.utc),
            )
        ),
    )
    return SettingsSavedOut(updated_at=updated_at)
