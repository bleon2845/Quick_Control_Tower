"""User administration routes — company admins with ``users`` permission."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.app.config import Settings, auth_dev_show_code_enabled, get_settings
from api.app.dependencies import AuthContext, require_users_admin
from api.app.schemas.admin_users import (
    ActiveClientResponse,
    AdminUserResponse,
    AssignableProfileResponse,
    CreateAdminUserRequest,
    CreateAdminUserResponse,
    FeatureAccessInput,
    FeatureCatalogItemResponse,
    ResendInviteResponse,
    UpdateAdminUserRequest,
)
from services.admin_users import (
    AdminUserRecord,
    admin_user_to_dict,
    create_user_with_invite,
    delete_user,
    ensure_admin_users_schema,
    list_active_clients,
    list_assignable_profiles,
    list_users,
    resend_user_invite,
    update_user,
)
from services.auth_email import email_configured, send_user_invite_email
from services.database import engine
from services.profile_dashboard import _fetch_profile_by_id
from services.user_features import CLIENT_YMS_ALLOWED, list_feature_catalog

router = APIRouter(prefix="/admin", tags=["admin"])


@router.on_event("startup")
def _bootstrap_admin_schema() -> None:
    try:
        ensure_admin_users_schema(engine)
    except Exception:
        pass


def _to_user_response(data: dict) -> AdminUserResponse:
    return AdminUserResponse(**data)


def _features_payload(features: list[FeatureAccessInput] | None) -> list[dict[str, Any]] | None:
    if features is None:
        return None
    return [
        {
            "pageKey": f.pageKey,
            "featureKey": f.featureKey,
            "canRead": f.canRead,
            "canWrite": f.canWrite,
        }
        for f in features
    ]


def _validate_client_feature_payload(
    profile_id: int | None,
    features: list[FeatureAccessInput] | None,
) -> None:
    if profile_id is None or not features:
        return
    profile = _fetch_profile_by_id(profile_id)
    if profile is None or profile.name != "client_viewer":
        return
    for item in features:
        if item.pageKey == "yms" and item.featureKey not in CLIENT_YMS_ALLOWED:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Client users cannot receive yms feature '{item.featureKey}'.",
            )


def _profile_label_for_user(record: AdminUserRecord) -> str:
    if record.profile_id:
        profile = _fetch_profile_by_id(record.profile_id)
        if profile:
            return profile.display_name_es
    return record.profile_display_es or "usuario"


def _deliver_invite_code(
    *,
    record: AdminUserRecord,
    invite_code: str,
    profile_label: str,
    require_delivery: bool,
) -> tuple[bool, str | None]:
    """Send invite email or return a dev code. Raises HTTPException on delivery failure."""
    if email_configured():
        try:
            send_user_invite_email(
                to_addr=record.email,
                first_name=record.first_name or "",
                code=invite_code,
                profile_label=profile_label,
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return True, None
    if auth_dev_show_code_enabled():
        return False, invite_code
    if require_delivery:
        raise HTTPException(
            status_code=503,
            detail="SMTP not configured. User was created but invite email could not be sent.",
        )
    raise HTTPException(
        status_code=503,
        detail="SMTP not configured. Set SMTP_HOST or QCT_AUTH_DEV_SHOW_CODE=true for local dev.",
    )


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


@router.get("/features", response_model=list[FeatureCatalogItemResponse])
def admin_feature_catalog(
    _auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> list[FeatureCatalogItemResponse]:
    # Include admin_only rows so Admins can grant/revoke them on existing Analysts.
    items = list_feature_catalog(assignable_only=False)
    return [
        FeatureCatalogItemResponse(
            pageKey=i["page_key"],
            featureKey=i["feature_key"],
            labelEs=i["label_es"],
            labelEn=i["label_en"],
            href=i["href"],
            sortOrder=i["sort_order"],
            allowWrite=i["allow_write"],
            adminOnly=i["admin_only"],
        )
        for i in items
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
    _validate_client_feature_payload(body.profileId, body.features)
    try:
        record, invite_code, warning = create_user_with_invite(
            email=body.email,
            first_name=body.firstName,
            last_name=body.lastName,
            profile_id=body.profileId,
            client_shortname=body.clientShortname,
            features=_features_payload(body.features),
            created_by_user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    invite_sent = False
    dev_code: str | None = None
    if invite_code:
        invite_sent, dev_code = _deliver_invite_code(
            record=record,
            invite_code=invite_code,
            profile_label=_profile_label_for_user(record),
            require_delivery=True,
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


@router.post("/users/{user_id}/resend-invite", response_model=ResendInviteResponse)
def admin_resend_invite(
    user_id: int,
    _auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> ResendInviteResponse:
    try:
        record, invite_code = resend_user_invite(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    invite_sent, dev_code = _deliver_invite_code(
        record=record,
        invite_code=invite_code,
        profile_label=_profile_label_for_user(record),
        require_delivery=False,
    )
    message = (
        "Invitation email sent."
        if invite_sent
        else "Invitation code generated. Configure SMTP or enable dev codes to deliver it."
    )
    return ResendInviteResponse(
        message=message,
        inviteSent=invite_sent,
        devInviteCode=dev_code,
    )


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
def admin_update_user(
    user_id: int,
    body: UpdateAdminUserRequest,
    auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> AdminUserResponse:
    profile_id = body.profileId
    if profile_id is None and body.features is not None:
        current = next((item for item in list_users() if item.id == user_id), None)
        profile_id = current.profile_id if current is not None else None
    _validate_client_feature_payload(profile_id, body.features)
    try:
        record = update_user(
            user_id,
            first_name=body.firstName,
            last_name=body.lastName,
            profile_id=body.profileId,
            client_shortname=body.clientShortname,
            is_active=body.isActive,
            features=_features_payload(body.features),
            acting_user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_user_response(admin_user_to_dict(record))


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_user(
    user_id: int,
    auth: Annotated[AuthContext, Depends(require_users_admin)],
) -> Response:
    try:
        delete_user(user_id, acting_user_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
