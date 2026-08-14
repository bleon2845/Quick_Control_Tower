"""Authentication routes — reuses services/app_auth_store and services/auth_email."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import text

from api.app.config import Settings, auth_dev_show_code_enabled, get_settings
from api.app.dependencies import (
    AuthContext,
    get_optional_auth_context,
    require_auth_context,
    require_company_user,
)
from api.app.rate_limit import (
    AUTH_FORGOT_PASSWORD_LIMIT,
    AUTH_LOGIN_LIMIT,
    AUTH_RESET_PASSWORD_LIMIT,
    AUTH_SETUP_PASSWORD_LIMIT,
    AUTH_VERIFY_LIMIT,
    limit_auth,
)
from api.app.schemas.auth import (
    AuthStatusResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    ResetPasswordRequest,
    SetupPasswordRequest,
    UserProfile,
    VerifyCodeRequest,
    VerifyAuthResponse,
    AuthUserResponse,
)
from api.app.services.jwt_service import create_access_token, create_pending_token, decode_token
from services.app_auth_store import (
    authenticate_password,
    ensure_app_auth_schema,
    find_user_by_email,
    find_user_by_id,
    issue_auth_code,
    record_successful_login,
    reset_failed_login_attempts,
    update_password,
    verify_auth_code,
)
from services.auth_email import (
    email_configured,
    send_auth_code_email,
    send_password_reset_code_email,
)
from services.database import engine
from services.login_log import list_recent_logins, record_login_event
from services.profile_dashboard import build_auth_user_payload

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("User-Agent")


def _set_access_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def _clear_access_cookie(response: Response, settings: Settings) -> None:
    names = {settings.cookie_name, "qct_access_token", "__Host-qct_access_token"}
    for name in names:
        # __Host- cookies can only be cleared with Secure=True.
        secure = True if name.startswith("__Host-") else settings.cookie_secure
        response.delete_cookie(
            key=name,
            path="/",
            secure=secure,
            httponly=True,
            samesite=settings.cookie_samesite,
        )


def _user_profile(user) -> UserProfile:
    last_login = None
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT last_login_at FROM app_users WHERE id = :id"),
            {"id": user.id},
        ).first()
        if row and row.last_login_at:
            last_login = row.last_login_at.isoformat()
    return UserProfile(
        id=user.id,
        email=user.email,
        user_type=user.user_type,
        client_shortname=user.client_shortname,
        is_active=user.is_active,
        last_login_at=last_login,
    )


@router.on_event("startup")
def _bootstrap_auth_schema() -> None:
    try:
        ensure_app_auth_schema(engine)
    except Exception:
        pass


@router.get("/status", response_model=AuthStatusResponse)
def auth_status(
    settings: Annotated[Settings, Depends(get_settings)],
    auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> AuthStatusResponse:
    if settings.auth_disabled:
        return AuthStatusResponse(authenticated=True, auth_disabled=True, user=None)
    if auth is None:
        return AuthStatusResponse(authenticated=False, auth_disabled=False, user=None)
    return AuthStatusResponse(
        authenticated=True,
        auth_disabled=False,
        user=_user_profile(auth.user),
    )


@router.get("/me")
def me(auth: Annotated[AuthContext, Depends(require_auth_context)]) -> dict:
    user = build_auth_user_payload(auth.user.id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"user": user}


@router.post("/login", response_model=LoginResponse)
@limit_auth(AUTH_LOGIN_LIMIT)
def login(
    body: LoginRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    if settings.auth_disabled:
        raise HTTPException(status_code=400, detail="Authentication is disabled")

    user, error = authenticate_password(body.email, body.password)
    ip = _client_ip(request)
    ua = _user_agent(request)

    if error:
        record_login_event(
            event_type="login_failed_password",
            email=body.email,
            user_id=user.id if user else None,
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": error},
        )
        raise HTTPException(status_code=401, detail=error)

    assert user is not None
    code = issue_auth_code(user.id, purpose="login_2fa")
    dev_code: str | None = None

    if email_configured():
        try:
            send_auth_code_email(to_addr=user.email, code=code)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    elif auth_dev_show_code_enabled():
        dev_code = code
    else:
        raise HTTPException(
            status_code=503,
            detail="SMTP not configured. Set SMTP_HOST or QCT_AUTH_DEV_SHOW_CODE=true for local dev.",
        )

    reset_failed_login_attempts(user.id)
    pending_token = create_pending_token(
        settings=settings,
        user_id=user.id,
        email=user.email,
        purpose="login_2fa",
    )
    return LoginResponse(
        message=f"Verification code sent to {user.email}",
        pending_token=pending_token,
        dev_code=dev_code,
    )


def _resolve_pending_token(body: VerifyCodeRequest) -> str | None:
    return body.pending_token or body.sessionToken


def _complete_verify(
    *,
    body: VerifyCodeRequest,
    request: Request,
    response: Response,
    settings: Settings,
) -> dict:
    pending = _resolve_pending_token(body)
    if not pending:
        raise HTTPException(status_code=400, detail="Missing verification session token")

    payload = decode_token(settings, pending)
    if payload is None or payload.get("type") != "pending" or payload.get("purpose") != "login_2fa":
        raise HTTPException(status_code=400, detail="Invalid or expired verification session")

    user_id = int(payload["sub"])
    email = str(payload["email"])
    ip = _client_ip(request)
    ua = _user_agent(request)

    ok, error = verify_auth_code(user_id, body.code, purpose="login_2fa")
    if not ok:
        record_login_event(
            event_type="login_failed_2fa",
            email=email,
            user_id=user_id,
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": error},
        )
        raise HTTPException(status_code=401, detail=error or "Invalid code")

    user = find_user_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    record_successful_login(user.id)
    record_login_event(
        event_type="login_success",
        email=user.email,
        user_id=user.id,
        ip_address=ip,
        user_agent=ua,
    )

    token = create_access_token(
        settings=settings,
        user_id=user.id,
        email=user.email,
        user_type=user.user_type,
        client_shortname=user.client_shortname,
    )
    _set_access_cookie(response, settings, token)

    auth_user = build_auth_user_payload(user.id)
    if auth_user is None:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return {"user": auth_user}


@router.post("/verify")
@limit_auth(AUTH_VERIFY_LIMIT)
def verify_2fa(
    body: VerifyCodeRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    return _complete_verify(body=body, request=request, response=response, settings=settings)


@router.post("/verify-2fa")
@limit_auth(AUTH_VERIFY_LIMIT)
def verify_2fa_alias(
    body: VerifyCodeRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    return _complete_verify(body=body, request=request, response=response, settings=settings)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> MessageResponse:
    if auth is not None:
        record_login_event(
            event_type="logout",
            email=auth.user.email,
            user_id=auth.user.id,
            ip_address=_client_ip(request),
            user_agent=_user_agent(request),
        )
    _clear_access_cookie(response, settings)
    return MessageResponse(message="Logged out")


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
@limit_auth(AUTH_FORGOT_PASSWORD_LIMIT)
def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ForgotPasswordResponse:
    user = find_user_by_email(body.email)
    generic = "If the email is registered, you will receive a recovery code shortly."
    if user is None or not user.is_active:
        return ForgotPasswordResponse(message=generic)

    code = issue_auth_code(user.id, purpose="password_reset")
    dev_code: str | None = None

    if email_configured():
        try:
            send_password_reset_code_email(to_addr=user.email, code=code)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    elif auth_dev_show_code_enabled():
        dev_code = code
    else:
        raise HTTPException(status_code=503, detail="SMTP not configured")

    pending_token = create_pending_token(
        settings=settings,
        user_id=user.id,
        email=user.email,
        purpose="password_reset",
    )
    return ForgotPasswordResponse(
        message=generic,
        pending_token=pending_token,
        dev_code=dev_code,
    )


@router.post("/reset-password", response_model=MessageResponse)
@limit_auth(AUTH_RESET_PASSWORD_LIMIT)
def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    if body.new_password != body.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    payload = decode_token(settings, body.pending_token)
    if payload is None or payload.get("type") != "pending" or payload.get("purpose") != "password_reset":
        raise HTTPException(status_code=400, detail="Invalid or expired recovery session")

    user_id = int(payload["sub"])
    email = str(payload["email"])

    ok, error = verify_auth_code(user_id, body.code, purpose="password_reset")
    if not ok:
        raise HTTPException(status_code=401, detail=error or "Invalid code")

    update_password(user_id, body.new_password)
    record_login_event(
        event_type="password_reset",
        email=email,
        user_id=user_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return MessageResponse(message="Password updated. Sign in with your new password.")


@router.post("/setup-password", response_model=MessageResponse)
@limit_auth(AUTH_SETUP_PASSWORD_LIMIT)
def setup_password(
    body: SetupPasswordRequest,
    request: Request,
) -> MessageResponse:
    """Activate an invited account with the emailed access code. No prior JWT required."""
    if body.new_password != body.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    generic = "Invalid email or activation code."
    user = find_user_by_email(body.email)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail=generic)

    ok, error = verify_auth_code(user.id, body.code, purpose="invite")
    if not ok:
        raise HTTPException(status_code=401, detail=error or generic)

    update_password(user.id, body.new_password)
    record_login_event(
        event_type="password_setup",
        email=user.email,
        user_id=user.id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return MessageResponse(message="Password created. Sign in with your new password.")


@router.get("/login-log")
def login_log(
    _auth: Annotated[AuthContext, Depends(require_company_user)],
    limit: int = 50,
) -> list[dict]:
    """Recent successful logins — company users only."""
    return list_recent_logins(limit=limit, event_type="login_success")
