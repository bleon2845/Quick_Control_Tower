"""Pydantic schemas for user administration endpoints."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class FeatureAccessInput(BaseModel):
    pageKey: str = Field(min_length=1, max_length=50)
    featureKey: str = Field(min_length=1, max_length=50)
    canRead: bool = True
    canWrite: bool = False


class FeatureAccessResponse(BaseModel):
    pageKey: str
    featureKey: str
    canRead: bool
    canWrite: bool
    href: str | None = None


class FeatureCatalogItemResponse(BaseModel):
    pageKey: str
    featureKey: str
    labelEs: str
    labelEn: str
    href: str
    sortOrder: int
    allowWrite: bool
    adminOnly: bool


class CreateAdminUserRequest(BaseModel):
    email: EmailStr
    firstName: str = Field(min_length=1, max_length=100)
    lastName: str = Field(min_length=1, max_length=100)
    profileId: int = Field(ge=1)
    clientShortname: str | None = None
    features: list[FeatureAccessInput] | None = None


class UpdateAdminUserRequest(BaseModel):
    firstName: str | None = Field(default=None, min_length=1, max_length=100)
    lastName: str | None = Field(default=None, min_length=1, max_length=100)
    profileId: int | None = Field(default=None, ge=1)
    clientShortname: str | None = None
    isActive: bool | None = None
    features: list[FeatureAccessInput] | None = None


class AdminUserResponse(BaseModel):
    id: int
    email: str
    firstName: str | None
    lastName: str | None
    userType: str
    clientShortname: str | None
    isActive: bool
    profileId: int | None
    profileName: str | None
    profileDisplayEs: str | None
    profileDisplayEn: str | None
    lastLoginAt: str | None
    createdAt: str | None
    features: list[FeatureAccessResponse] = Field(default_factory=list)


class CreateAdminUserResponse(BaseModel):
    user: AdminUserResponse
    message: str
    inviteSent: bool
    devInviteCode: str | None = None
    warning: str | None = None


class ResendInviteResponse(BaseModel):
    message: str
    inviteSent: bool
    devInviteCode: str | None = None


class AssignableProfileResponse(BaseModel):
    id: int
    name: str
    displayNameEs: str
    displayNameEn: str
    userTypeScope: str


class ActiveClientResponse(BaseModel):
    shortName: str
    name: str | None
    dashboardCount: int
