"""FastAPI dependencies: current user from cookie (no Bearer for SPA; QCT-2026-02)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api.app.config import Settings, get_settings
from api.app.services.jwt_service import decode_token
from services.app_auth_store import AppUser, find_user_by_id

_bearer = HTTPBearer(auto_error=False)

# Accepted during cookie rename rollout (__Host- vs legacy).
_LEGACY_COOKIE_NAMES = ("__Host-qct_access_token", "qct_access_token")


@dataclass(frozen=True)
class AuthContext:
    user: AppUser
    token: str


def _cookie_token(request: Request, settings: Settings) -> str | None:
    value = request.cookies.get(settings.cookie_name)
    if value:
        return value
    for name in _LEGACY_COOKIE_NAMES:
        if name == settings.cookie_name:
            continue
        value = request.cookies.get(name)
        if value:
            return value
    return None


def _extract_token(
    request: Request,
    settings: Settings,
    credentials: HTTPAuthorizationCredentials | None,
) -> str | None:
    # Prefer HttpOnly cookie; Bearer kept for non-browser clients / tests only.
    cookie_token = _cookie_token(request, settings)
    if cookie_token:
        return cookie_token
    if credentials and credentials.credentials:
        return credentials.credentials
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_optional_auth_context(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> AuthContext | None:
    if settings.auth_disabled:
        return None

    token = _extract_token(request, settings, credentials)
    if not token:
        return None

    payload = decode_token(settings, token)
    if payload is None or payload.get("type") != "access":
        return None

    user_id = int(payload["sub"])
    user = find_user_by_id(user_id)
    if user is None or not user.is_active:
        return None
    return AuthContext(user=user, token=token)


def require_auth_context(
    auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    if settings.auth_disabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auth is disabled; use QCT_AUTH_DISABLED=false in production API.",
        )
    if auth is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return auth


def require_company_user(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> AuthContext:
    if auth.user.user_type != "company":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company users only",
        )
    return auth


def require_company_admin(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> AuthContext:
    from services.profile_dashboard import user_is_company_admin

    if not user_is_company_admin(auth.user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company administrators only",
        )
    return auth


def require_users_admin(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> AuthContext:
    from services.profile_dashboard import user_has_permission

    if not user_has_permission(auth.user.id, "users"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User administration permission required",
        )
    return auth


def _effective_features_for_user(user_id: int) -> dict:
    from sqlalchemy import text

    from services.app_auth_store import find_user_by_id
    from services.database import engine
    from services.profile_dashboard import ensure_user_profile
    from services.user_features import resolve_effective_features

    user = find_user_by_id(user_id)
    if user is None:
        return {"full_access": False, "items": []}
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT profile_id FROM app_users WHERE id = :id"),
            {"id": user_id},
        ).first()
    profile_id = int(row.profile_id) if row and row.profile_id else None
    profile = ensure_user_profile(user_id, user.user_type, profile_id)
    return resolve_effective_features(
        user_type=user.user_type,
        profile_key=profile.name,
        user_id=user_id,
    )


def get_effective_features(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> dict:
    """Features efectivas del usuario autenticado (para allowed_actions y guards)."""
    return _effective_features_for_user(auth.user.id)


def require_feature(page_key: str, feature_key: str, *, write: bool = False):
    """FastAPI dependency factory: require a catalog feature (read or write)."""

    def _dependency(
        auth: Annotated[AuthContext, Depends(require_auth_context)],
    ) -> AuthContext:
        from services.user_features import feature_allows

        features = _effective_features_for_user(auth.user.id)
        if feature_allows(features, page_key, feature_key, write=write):
            return auth
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Feature access required",
        )

    return _dependency


def require_page_access(page_key: str, *, write: bool = False):
    """Require any feature under a page_key (or full admin access)."""

    def _dependency(
        auth: Annotated[AuthContext, Depends(require_auth_context)],
    ) -> AuthContext:
        features = _effective_features_for_user(auth.user.id)
        if features.get("full_access"):
            return auth
        items = features.get("items") or []
        for item in items:
            if item.get("page_key") != page_key:
                continue
            if write:
                if item.get("can_write"):
                    return auth
            elif item.get("can_read") or item.get("can_write"):
                return auth
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Page access required",
        )

    return _dependency
