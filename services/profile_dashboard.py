"""User profiles, permissions, and dashboard catalog for RBAC."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

logger = logging.getLogger(__name__)

Permission = Literal[
    "dashboards",
    "reports",
    "integrations",
    "api",
    "users",
    "settings",
]
UserType = Literal["company", "client"]

DEFAULT_PROFILE_BY_TYPE = {
    "company": "company_analyst",
    "client": "client_viewer",
}

__all__ = [
    "ensure_profiles_dashboard_schema",
    "build_auth_user_payload",
    "get_dashboards_for_user",
    "user_has_permission",
    "user_is_company_admin",
]


@dataclass(frozen=True)
class Profile:
    id: int
    name: str
    display_name_es: str
    display_name_en: str
    permissions: list[str]
    user_type_scope: str


@dataclass(frozen=True)
class Dashboard:
    id: int
    dashboard_key: str
    name_es: str
    name_en: str
    description_es: str | None
    description_en: str | None
    module_key: str


def ensure_profiles_dashboard_schema(eng: Engine | None = None) -> None:
    from pathlib import Path

    from services.etl.schema_bootstrap import _sql_statements

    db = eng or engine
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    for script_name in (
        "044_app_profiles_dashboards.sql",
        "070_app_profiles_phase_a.sql",
    ):
        body = (scripts_dir / script_name).read_text(encoding="utf-8")
        with db.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def _parse_permissions(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(p) for p in raw]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(p) for p in parsed]
        except json.JSONDecodeError:
            return []
    return []


def _row_to_profile(row) -> Profile:
    return Profile(
        id=int(row.id),
        name=str(row.name),
        display_name_es=str(row.display_name_es),
        display_name_en=str(row.display_name_en),
        permissions=_parse_permissions(row.permissions),
        user_type_scope=str(row.user_type_scope),
    )


def _row_to_dashboard(row) -> Dashboard:
    return Dashboard(
        id=int(row.id),
        dashboard_key=str(row.dashboard_key),
        name_es=str(row.name_es),
        name_en=str(row.name_en),
        description_es=str(row.description_es) if row.description_es else None,
        description_en=str(row.description_en) if row.description_en else None,
        module_key=str(row.module_key),
    )


def _dashboard_to_dict(d: Dashboard) -> dict[str, Any]:
    return {
        "id": d.id,
        "dashboardKey": d.dashboard_key,
        "nameEs": d.name_es,
        "nameEn": d.name_en,
        "descriptionEs": d.description_es,
        "descriptionEn": d.description_en,
        "moduleKey": d.module_key,
    }


def _profile_to_dict(p: Profile) -> dict[str, Any]:
    return {
        "id": p.id,
        "name": p.name,
        "displayNameEs": p.display_name_es,
        "displayNameEn": p.display_name_en,
        "permissions": p.permissions,
        "userTypeScope": p.user_type_scope,
    }


def user_has_permission(user_id: int, permission: str, *, eng: Engine | None = None) -> bool:
    """Return True if the user's profile includes the given permission."""
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT u.user_type, u.profile_id
                FROM app_users u
                WHERE u.id = :id AND u.is_active = TRUE
                """
            ),
            {"id": user_id},
        ).first()
    if row is None:
        return False
    user_type = str(row.user_type)  # type: ignore[assignment]
    profile = ensure_user_profile(
        user_id,
        user_type,  # type: ignore[arg-type]
        int(row.profile_id) if row.profile_id else None,
        eng=eng,
    )
    return permission in profile.permissions


def user_is_company_admin(user_id: int, *, eng: Engine | None = None) -> bool:
    """True when the active user has the ``company_admin`` profile."""
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT u.user_type, u.profile_id
                FROM app_users u
                WHERE u.id = :id AND u.is_active = TRUE
                """
            ),
            {"id": user_id},
        ).first()
    if row is None:
        return False
    user_type = str(row.user_type)
    profile = ensure_user_profile(
        user_id,
        user_type,  # type: ignore[arg-type]
        int(row.profile_id) if row.profile_id else None,
        eng=eng,
    )
    return profile.name == "company_admin"


def _fetch_profile_by_id(profile_id: int, *, eng: Engine | None = None) -> Profile | None:
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, name, display_name_es, display_name_en, permissions, user_type_scope
                FROM app_profiles
                WHERE id = :id
                """
            ),
            {"id": profile_id},
        ).first()
    if row is None:
        return None
    return _row_to_profile(row)


def _fetch_profile_by_name(name: str, *, eng: Engine | None = None) -> Profile | None:
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, name, display_name_es, display_name_en, permissions, user_type_scope
                FROM app_profiles
                WHERE name = :name
                """
            ),
            {"name": name},
        ).first()
    if row is None:
        return None
    return _row_to_profile(row)


def ensure_user_profile(
    user_id: int,
    user_type: UserType,
    profile_id: int | None,
    *,
    eng: Engine | None = None,
) -> Profile:
    if profile_id:
        profile = _fetch_profile_by_id(profile_id, eng=eng)
        if profile:
            return profile

    default_name = DEFAULT_PROFILE_BY_TYPE[user_type]
    profile = _fetch_profile_by_name(default_name, eng=eng)
    if profile is None:
        raise RuntimeError(f"Default profile '{default_name}' not found. Run migration 044.")

    db = eng or engine
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE app_users
                SET profile_id = :profile_id, updated_at = now()
                WHERE id = :user_id
                """
            ),
            {"profile_id": profile.id, "user_id": user_id},
        )
    return profile


def get_dashboards_for_user(
    user_type: UserType,
    client_shortname: str | None,
    permissions: list[str],
    *,
    eng: Engine | None = None,
) -> list[Dashboard]:
    allowed_modules = [p for p in permissions if p in ("dashboards", "reports")]
    if not allowed_modules:
        return []

    db = eng or engine
    if user_type == "client":
        if not client_shortname:
            return []
        with db.connect() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT d.id, d.dashboard_key, d.name_es, d.name_en,
                           d.description_es, d.description_en, d.module_key
                    FROM app_dashboards d
                    INNER JOIN app_client_dashboards cd ON cd.dashboard_id = d.id
                    WHERE cd.client_shortname = :client
                      AND d.is_active = TRUE
                      AND d.module_key = ANY(:modules)
                    ORDER BY d.name_es
                    """
                ),
                {"client": client_shortname.strip().upper(), "modules": allowed_modules},
            ).all()
    else:
        with db.connect() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT d.id, d.dashboard_key, d.name_es, d.name_en,
                           d.description_es, d.description_en, d.module_key
                    FROM app_dashboards d
                    WHERE d.is_active = TRUE
                      AND d.module_key = ANY(:modules)
                    ORDER BY d.name_es
                    """
                ),
                {"modules": allowed_modules},
            ).all()

    return [_row_to_dashboard(row) for row in rows]


def build_auth_user_payload(user_id: int, *, eng: Engine | None = None) -> dict[str, Any] | None:
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT u.id, u.email, u.user_type, u.client_shortname, u.profile_id, u.is_active,
                       u.first_name, u.last_name
                FROM app_users u
                WHERE u.id = :id
                """
            ),
            {"id": user_id},
        ).first()

    if row is None or not row.is_active:
        return None

    user_type = str(row.user_type)  # type: ignore[assignment]
    profile = ensure_user_profile(
        user_id,
        user_type,  # type: ignore[arg-type]
        int(row.profile_id) if row.profile_id else None,
        eng=eng,
    )
    dashboards = get_dashboards_for_user(
        user_type,  # type: ignore[arg-type]
        str(row.client_shortname).strip().upper() if row.client_shortname else None,
        profile.permissions,
        eng=eng,
    )

    from services.user_features import resolve_effective_features

    features = resolve_effective_features(
        user_type=user_type,
        profile_key=profile.name,
        user_id=int(row.id),
        engine=eng,
    )

    return {
        "id": int(row.id),
        "email": str(row.email),
        "firstName": str(row.first_name).strip() if row.first_name else None,
        "lastName": str(row.last_name).strip() if row.last_name else None,
        "userType": user_type,
        "clientShortname": str(row.client_shortname).strip().upper() if row.client_shortname else None,
        "profile": _profile_to_dict(profile),
        "dashboards": [_dashboard_to_dict(d) for d in dashboards],
        "features": {
            "fullAccess": bool(features.get("full_access")),
            "items": [
                {
                    "pageKey": item.get("page_key"),
                    "featureKey": item.get("feature_key"),
                    "canRead": bool(item.get("can_read")),
                    "canWrite": bool(item.get("can_write")),
                    "href": item.get("href"),
                }
                for item in (features.get("items") or [])
            ],
        },
    }
