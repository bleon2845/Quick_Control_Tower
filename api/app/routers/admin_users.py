"""User administration routes — company admins with ``users`` permission."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from api.app.config import Settings, auth_dev_show_code_enabled, get_settings
from api.app.dependencies import AuthContext, require_users_admin
from api.app.schemas.admin_users import (
    ActiveClientResponse,
    AdminUserResponse,
    AssignableProfileResponse,
    CreateAdminUserRequest,
    CreateAdminUserResponse,
    UpdateAdminUserRequest,
)
from services.admin_users import (
    admin_user_to_dict,
    create_user_with_invite,
    ensure_admin_users_schema,
    list_active_clients,
    list_assignable_profiles,
    list_users,
    update_user,
)
from services.auth_email import email_configured, send_user_invite_email
from services.database import engine
from services.profile_dashboard import _fetch_profile_by_id

router = APIRouter(prefix="/admin", tags=["admin"])


@router.on_event("startup")
def _bootstrap_admin_schema() -> None:
    try:
        ensure_admin_users_schema(engine)
    except Exception:
        pass


def _to_user_response(data: dict) -> AdminUserResponse:
    return AdminUserResponse(**data)


@router.get("/profiles", response_model=list[AssignableProfileResponse])
def admin_profiles(
    _auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> list[AssignableProfileResponse]:
    profiles = list_assignable_profiles()
    return [
        AssignableProfileResponse(
            id=p.id,
            name=p.name,
            displayNameEs=p.display_name_es,
            displayNameEn=p.display_name_en,
            userTypeScope=p.user_type_scope,
        )
        for p in profiles
    ]


@router.get("/clients/active", response_model=list[ActiveClientResponse])
def admin_active_clients(
    _auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> list[ActiveClientResponse]:
    clients = list_active_clients()
    return [
        ActiveClientResponse(
            shortName=c.short_name,
            name=c.name,
            dashboardCount=c.dashboard_count,
        )
        for c in clients
    ]


@router.get("/users", response_model=list[AdminUserResponse])
def admin_list_users(
    _auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> list[AdminUserResponse]:
    return [_to_user_response(admin_user_to_dict(u)) for u in list_users()]


@router.post("/users", response_model=CreateAdminUserResponse, status_code=status.HTTP_201_CREATED)
def admin_create_user(
    body: CreateAdminUserRequest,
    auth: Annotated[AuthContext, Depends(require_users_admin)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreateAdminUserResponse:
    del settings
    try:
        record, invite_code, warning = create_user_with_invite(
            email=body.email,
            first_name=body.firstName,
            last_name=body.lastName,
            profile_id=body.profileId,
            client_shortname=body.clientShortname,
            created_by_user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile = _fetch_profile_by_id(body.profileId)
    profile_label = profile.display_name_es if profile else "usuario"
    invite_sent = False
    dev_code: str | None = None

    if invite_code:
        if email_configured():
            try:
                send_user_invite_email(
                    to_addr=record.email,
                    first_name=record.first_name or body.firstName,
                    code=invite_code,
                    profile_label=profile_label,
                )
                invite_sent = True
            except Exception as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
        elif auth_dev_show_code_enabled():
            dev_code = invite_code
        else:
            raise HTTPException(
                status_code=503,
                detail="SMTP not configured. User was created but invite email could not be sent.",
            )

    message = (
        "User created and invitation email sent."
        if invite_sent
        else "User created. Configure SMTP or enable dev codes to deliver the activation code."
    )

    return CreateAdminUserResponse(
        user=_to_user_response(admin_user_to_dict(record)),
        message=message,
        inviteSent=invite_sent,
        devInviteCode=dev_code,
        warning=warning,
    )


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
def admin_update_user(
    user_id: int,
    body: UpdateAdminUserRequest,
    auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> AdminUserResponse:
    try:
        record = update_user(
            user_id,
            first_name=body.firstName,
            last_name=body.lastName,
            profile_id=body.profileId,
            client_shortname=body.clientShortname,
            is_active=body.isActive,
            acting_user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_user_response(admin_user_to_dict(record))
