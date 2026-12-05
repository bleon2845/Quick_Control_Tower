"""Administration of application users (create, list, update)."""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.app_auth_store import (
    UserType,
    _normalize_email,
    ensure_app_auth_schema,
    find_user_by_email,
    hash_password,
    issue_auth_code,
)
from services.database import engine
from services.profile_dashboard import _fetch_profile_by_id, _fetch_profile_by_name

logger = logging.getLogger(__name__)

UserTypeScope = Literal["company", "client"]

# Corporate Admin | Analyst; Client viewer. Analyst access is per-feature (Phase B).
ASSIGNABLE_PROFILES = (
    "company_admin",
    "company_analyst",
    "client_viewer",
)

__all__ = [
    "AdminUserRecord",
    "ActiveClientOption",
    "AssignableProfile",
    "create_user_with_invite",
    "delete_user",
    "ensure_admin_users_schema",
    "list_active_clients",
    "list_assignable_profiles",
    "list_users",
    "resend_user_invite",
    "update_user",
    "validate_client_shortname",
]


@dataclass(frozen=True)
class AssignableProfile:
    id: int
    name: str
    display_name_es: str
    display_name_en: str
    user_type_scope: str


@dataclass(frozen=True)
class ActiveClientOption:
    short_name: str
    name: str | None
    dashboard_count: int


@dataclass(frozen=True)
class AdminUserRecord:
    id: int
    email: str
    first_name: str | None
    last_name: str | None
    user_type: UserType
    client_shortname: str | None
    is_active: bool
    profile_id: int | None
    profile_name: str | None
    profile_display_es: str | None
    profile_display_en: str | None
    last_login_at: datetime | None
    created_at: datetime | None
    features: tuple[dict[str, Any], ...] = ()


def ensure_admin_users_schema(eng: Engine | None = None) -> None:
    ensure_app_auth_schema(eng=eng)


def _profile_user_type(profile_name: str) -> UserType:
    if profile_name == "client_viewer":
        return "client"
    return "company"


def list_assignable_profiles(*, eng: Engine | None = None) -> list[AssignableProfile]:
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, name, display_name_es, display_name_en, user_type_scope
                FROM app_profiles
                WHERE name = ANY(:names)
                ORDER BY
                    CASE name
                        WHEN 'company_admin' THEN 1
                        WHEN 'company_analyst' THEN 2
                        WHEN 'client_viewer' THEN 3
                        ELSE 99
                    END
                """
            ),
            {"names": list(ASSIGNABLE_PROFILES)},
        ).all()

    return [
        AssignableProfile(
            id=int(row.id),
            name=str(row.name),
            display_name_es=str(row.display_name_es),
            display_name_en=str(row.display_name_en),
            user_type_scope=str(row.user_type_scope),
        )
        for row in rows
    ]


def list_active_clients(*, eng: Engine | None = None) -> list[ActiveClientOption]:
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    TRIM(c.short_name) AS short_name,
                    NULLIF(TRIM(c.name), '') AS client_name,
                    COUNT(d.id)::int AS dashboard_count
                FROM mintsoft_client c
                LEFT JOIN app_client_dashboards cd
                    ON cd.client_shortname = TRIM(c.short_name)
                LEFT JOIN app_dashboards d
                    ON d.id = cd.dashboard_id AND d.is_active = TRUE
                WHERE c.active = 'Y'
                  AND c.short_name IS NOT NULL
                  AND TRIM(c.short_name) <> ''
                GROUP BY TRIM(c.short_name), NULLIF(TRIM(c.name), '')
                ORDER BY TRIM(c.short_name)
                """
            )
        ).all()

    return [
        ActiveClientOption(
            short_name=str(row.short_name).strip().upper(),
            name=str(row.client_name).strip() if row.client_name else None,
            dashboard_count=int(row.dashboard_count or 0),
        )
        for row in rows
    ]


def validate_client_shortname(shortname: str | None, *, eng: Engine | None = None) -> bool:
    if not shortname or not str(shortname).strip():
        return False
    normalized = str(shortname).strip().upper()
    active = {c.short_name for c in list_active_clients(eng=eng)}
    return normalized in active


def _row_to_admin_user(row, features: list[dict[str, Any]] | None = None) -> AdminUserRecord:
    return AdminUserRecord(
        id=int(row.id),
        email=str(row.email),
        first_name=str(row.first_name).strip() if row.first_name else None,
        last_name=str(row.last_name).strip() if row.last_name else None,
        user_type=str(row.user_type),  # type: ignore[arg-type]
        client_shortname=str(row.client_shortname).strip().upper()
        if row.client_shortname
        else None,
        is_active=bool(row.is_active),
        profile_id=int(row.profile_id) if row.profile_id else None,
        profile_name=str(row.profile_name) if row.profile_name else None,
        profile_display_es=str(row.profile_display_es) if row.profile_display_es else None,
        profile_display_en=str(row.profile_display_en) if row.profile_display_en else None,
        last_login_at=row.last_login_at,
        created_at=row.created_at,
        features=tuple(features or ()),
    )


def list_users(*, eng: Engine | None = None) -> list[AdminUserRecord]:
    from services.user_features import get_user_feature_rows, resolve_effective_features

    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    u.id,
                    u.email,
                    u.first_name,
                    u.last_name,
                    u.user_type,
                    u.client_shortname,
                    u.is_active,
                    u.profile_id,
                    u.last_login_at,
                    u.created_at,
                    p.name AS profile_name,
                    p.display_name_es AS profile_display_es,
                    p.display_name_en AS profile_display_en
                FROM app_users u
                LEFT JOIN app_profiles p ON p.id = u.profile_id
                ORDER BY u.created_at DESC NULLS LAST, u.id DESC
                """
            )
        ).all()
        result: list[AdminUserRecord] = []
        for row in rows:
            feature_rows: list[dict[str, Any]] = []
            profile_name = str(row.profile_name or "")
            if profile_name == "company_analyst":
                feature_rows = [
                    {
                        "pageKey": f["page_key"],
                        "featureKey": f["feature_key"],
                        "canRead": f["can_read"],
                        "canWrite": f["can_write"],
                        "href": f.get("href"),
                    }
                    for f in get_user_feature_rows(int(row.id), conn=conn)
                ]
            elif profile_name == "client_viewer":
                feature_rows = [
                    {
                        "pageKey": f["page_key"],
                        "featureKey": f["feature_key"],
                        "canRead": f["can_read"],
                        "canWrite": f["can_write"],
                        "href": f.get("href"),
                    }
                    for f in resolve_effective_features(
                        user_type=str(row.user_type),
                        profile_key=profile_name,
                        user_id=int(row.id),
                        engine=eng,
                    )["items"]
                ]
            result.append(_row_to_admin_user(row, feature_rows))
    return result


def _resolve_profile(profile_id: int, *, eng: Engine | None = None):
    profile = _fetch_profile_by_id(profile_id, eng=eng)
    if profile is None:
        raise ValueError("Profile not found.")
    if profile.name not in ASSIGNABLE_PROFILES:
        raise ValueError("Profile is not assignable.")
    return profile


def _validate_user_fields(
    *,
    profile_id: int,
    client_shortname: str | None,
    eng: Engine | None = None,
) -> tuple[UserType, str | None]:
    profile = _resolve_profile(profile_id, eng=eng)
    user_type = _profile_user_type(profile.name)
    normalized_client: str | None = None

    if user_type == "client":
        if not client_shortname or not str(client_shortname).strip():
            raise ValueError("Client is required for client users.")
        normalized_client = str(client_shortname).strip().upper()
        if not validate_client_shortname(normalized_client, eng=eng):
            raise ValueError("Client must be an active Mintsoft client (short_name).")
    elif client_shortname:
        raise ValueError("Client must be empty for company users.")

    return user_type, normalized_client


def create_user_with_invite(
    *,
    email: str,
    first_name: str,
    last_name: str,
    profile_id: int,
    client_shortname: str | None = None,
    features: list[dict[str, Any]] | None = None,
    created_by_user_id: int | None = None,
    eng: Engine | None = None,
) -> tuple[AdminUserRecord, str | None, str | None]:
    """Create user, return (record, invite_code_or_none, warning_or_none)."""
    from services.user_features import replace_user_features

    del created_by_user_id  # reserved for future audit table

    normalized_email = _normalize_email(email)
    first = first_name.strip()
    last = last_name.strip()
    if not first or not last:
        raise ValueError("First name and last name are required.")
    if find_user_by_email(normalized_email, eng=eng):
        raise ValueError("A user with this email already exists.")

    user_type, normalized_client = _validate_user_fields(
        profile_id=profile_id,
        client_shortname=client_shortname,
        eng=eng,
    )
    profile = _resolve_profile(profile_id, eng=eng)

    temp_password = secrets.token_urlsafe(24)
    password_hash = hash_password(temp_password)
    warning: str | None = None
    if user_type == "client" and normalized_client:
        active_clients = {c.short_name: c for c in list_active_clients(eng=eng)}
        client_opt = active_clients.get(normalized_client)
        if client_opt and client_opt.dashboard_count == 0:
            warning = (
                f"Client {normalized_client} has no dashboards assigned yet. "
                "The user may see an empty portal until dashboards are configured."
            )

    db = eng or engine
    with db.begin() as conn:
        row = conn.execute(
            text(
                """
                INSERT INTO app_users (
                    email,
                    password_hash,
                    user_type,
                    client_shortname,
                    profile_id,
                    first_name,
                    last_name,
                    is_active
                )
                VALUES (
                    :email,
                    :password_hash,
                    :user_type,
                    :client_shortname,
                    :profile_id,
                    :first_name,
                    :last_name,
                    TRUE
                )
                RETURNING id
                """
            ),
            {
                "email": normalized_email,
                "password_hash": password_hash,
                "user_type": user_type,
                "client_shortname": normalized_client,
                "profile_id": profile_id,
                "first_name": first,
                "last_name": last,
            },
        ).first()
        user_id = int(row.id)
        if profile.name == "company_analyst":
            replace_user_features(
                user_id,
                features or [],
                conn=conn,
                preserve_admin_only=False,
            )
        elif profile.name == "client_viewer":
            # None/empty → no YMS rows so resolve_effective_features applies defaults.
            if features:
                replace_user_features(
                    user_id,
                    features,
                    conn=conn,
                    preserve_admin_only=False,
                    client_yms_mode=True,
                )
        else:
            replace_user_features(
                user_id, [], conn=conn, preserve_admin_only=False
            )

    invite_code = issue_auth_code(user_id, purpose="invite", eng=eng)
    users = list_users(eng=eng)
    record = next(u for u in users if u.id == user_id)
    return record, invite_code, warning


def resend_user_invite(
    user_id: int,
    *,
    eng: Engine | None = None,
) -> tuple[AdminUserRecord, str]:
    """Issue a new invite code for a user who has not completed first login."""
    users = list_users(eng=eng)
    record = next((u for u in users if u.id == user_id), None)
    if record is None:
        raise ValueError("User not found.")
    if not record.is_active:
        raise ValueError("Cannot invite an inactive user.")
    if record.last_login_at is not None:
        raise ValueError(
            "This user already activated their account. Ask them to sign in or recover their password."
        )
    invite_code = issue_auth_code(record.id, purpose="invite", eng=eng)
    return record, invite_code


def update_user(
    user_id: int,
    *,
    first_name: str | None = None,
    last_name: str | None = None,
    profile_id: int | None = None,
    client_shortname: str | None = None,
    is_active: bool | None = None,
    features: list[dict[str, Any]] | None = None,
    acting_user_id: int | None = None,
    eng: Engine | None = None,
) -> AdminUserRecord:
    from services.user_features import replace_user_features

    db = eng or engine
    with db.connect() as conn:
        existing = conn.execute(
            text(
                """
                SELECT id, email, user_type, client_shortname, profile_id, is_active
                FROM app_users
                WHERE id = :id
                """
            ),
            {"id": user_id},
        ).first()
    if existing is None:
        raise ValueError("User not found.")

    if acting_user_id is not None and acting_user_id == user_id and is_active is False:
        raise ValueError("You cannot deactivate your own account.")

    updates: dict[str, Any] = {}
    if first_name is not None:
        first = first_name.strip()
        if not first:
            raise ValueError("First name cannot be empty.")
        updates["first_name"] = first
    if last_name is not None:
        last = last_name.strip()
        if not last:
            raise ValueError("Last name cannot be empty.")
        updates["last_name"] = last

    next_profile_id = int(existing.profile_id) if existing.profile_id else None
    if profile_id is not None:
        next_profile_id = profile_id

    next_client = (
        str(existing.client_shortname).strip().upper()
        if existing.client_shortname
        else None
    )
    if client_shortname is not None:
        next_client = str(client_shortname).strip().upper() if client_shortname.strip() else None

    if profile_id is not None or client_shortname is not None:
        if next_profile_id is None:
            default_name = "client_viewer" if existing.user_type == "client" else "company_analyst"
            default_profile = _fetch_profile_by_name(default_name, eng=eng)
            if default_profile is None:
                raise ValueError("Default profile not found.")
            next_profile_id = default_profile.id
        user_type, normalized_client = _validate_user_fields(
            profile_id=next_profile_id,
            client_shortname=next_client,
            eng=eng,
        )
        updates["profile_id"] = next_profile_id
        updates["user_type"] = user_type
        updates["client_shortname"] = normalized_client

    if is_active is not None:
        updates["is_active"] = bool(is_active)

    resolved_profile_id = updates.get("profile_id", next_profile_id)
    resolved_profile = (
        _resolve_profile(int(resolved_profile_id), eng=eng)
        if resolved_profile_id is not None
        else None
    )

    if not updates and features is None:
        users = list_users(eng=eng)
        record = next((u for u in users if u.id == user_id), None)
        if record is None:
            raise ValueError("User not found.")
        return record

    with db.begin() as conn:
        if updates:
            set_clause = ", ".join(f"{key} = :{key}" for key in updates)
            params = dict(updates)
            params["id"] = user_id
            conn.execute(
                text(
                    f"""
                    UPDATE app_users
                    SET {set_clause}, updated_at = now()
                    WHERE id = :id
                    """
                ),
                params,
            )

        existing_profile_id = (
            int(existing.profile_id) if existing.profile_id is not None else None
        )
        profile_changed = (
            profile_id is not None and int(profile_id) != existing_profile_id
        )

        if resolved_profile is not None:
            if resolved_profile.name == "company_analyst":
                if features is not None or profile_id is not None:
                    # Full replace from Users UI (including admin-only screens).
                    replace_user_features(
                        user_id,
                        features or [],
                        conn=conn,
                        preserve_admin_only=False,
                    )
            elif resolved_profile.name == "client_viewer":
                if features is not None:
                    replace_user_features(
                        user_id,
                        features,
                        conn=conn,
                        preserve_admin_only=False,
                        client_yms_mode=True,
                    )
                elif profile_changed:
                    # Clear rows so resolve_effective_features applies client defaults.
                    # Do not persist four explicit off rows.
                    replace_user_features(
                        user_id,
                        [],
                        conn=conn,
                        preserve_admin_only=False,
                    )
                # features is None and same profile → leave app_user_feature_access alone.
            elif features is not None or profile_id is not None:
                replace_user_features(
                    user_id, [], conn=conn, preserve_admin_only=False
                )

    users = list_users(eng=eng)
    record = next(u for u in users if u.id == user_id)
    return record


def delete_user(
    user_id: int,
    *,
    acting_user_id: int | None = None,
    eng: Engine | None = None,
) -> None:
    """Hard-delete a user. Auth codes and feature rows cascade; login log keeps SET NULL."""
    if acting_user_id is not None and acting_user_id == user_id:
        raise ValueError("You cannot delete your own account.")

    db = eng or engine
    with db.begin() as conn:
        existing = conn.execute(
            text("SELECT id FROM app_users WHERE id = :id"),
            {"id": user_id},
        ).first()
        if existing is None:
            raise ValueError("User not found.")
        conn.execute(text("DELETE FROM app_users WHERE id = :id"), {"id": user_id})


def admin_user_to_dict(record: AdminUserRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "email": record.email,
        "firstName": record.first_name,
        "lastName": record.last_name,
        "userType": record.user_type,
        "clientShortname": record.client_shortname,
        "isActive": record.is_active,
        "profileId": record.profile_id,
        "profileName": record.profile_name,
        "profileDisplayEs": record.profile_display_es,
        "profileDisplayEn": record.profile_display_en,
        "lastLoginAt": record.last_login_at.isoformat() if record.last_login_at else None,
        "createdAt": record.created_at.isoformat() if record.created_at else None,
        "features": list(record.features),
    }
