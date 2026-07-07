"""FastAPI dependencies: current user from cookie or Bearer token."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api.app.config import Settings, get_settings
from api.app.services.jwt_service import decode_token
from services.app_auth_store import AppUser, find_user_by_id

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: AppUser
    token: str


def _extract_token(
    request: Request,
    settings: Settings,
    cookie_token: str | None,
    credentials: HTTPAuthorizationCredentials | None,
) -> str | None:
    if credentials and credentials.credentials:
        return credentials.credentials
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_optional_auth_context(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    qct_access_token: Annotated[str | None, Cookie(alias="qct_access_token")] = None,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> AuthContext | None:
    if settings.auth_disabled:
        return None

    token = _extract_token(request, settings, qct_access_token, credentials)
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
