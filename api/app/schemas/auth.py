"""Pydantic schemas for authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    message: str
    pending_token: str
    # sessionToken removed from response (QCT-2026-18); clients use pending_token.
    dev_code: str | None = None


class VerifyCodeRequest(BaseModel):
    pending_token: str | None = None
    # Accepted for backward compatibility with older clients.
    sessionToken: str | None = None
    code: str = Field(min_length=4, max_length=8)


class VerifyAuthResponse(BaseModel):
    token: str
    user: dict


class AuthUserResponse(BaseModel):
    user: dict


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    pending_token: str | None = None
    dev_code: str | None = None


class ResetPasswordRequest(BaseModel):
    pending_token: str
    code: str = Field(min_length=4, max_length=8)
    new_password: str = Field(min_length=8)
    confirm_password: str = Field(min_length=8)


class SetupPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=8)
    new_password: str = Field(min_length=8)
    confirm_password: str = Field(min_length=8)


class UserProfile(BaseModel):
    id: int
    email: str
    user_type: str
    client_shortname: str | None = None
    is_active: bool = True
    last_login_at: str | None = None


class MessageResponse(BaseModel):
    message: str


class AuthStatusResponse(BaseModel):
    authenticated: bool
    auth_disabled: bool
    user: UserProfile | None = None
