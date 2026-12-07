from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    login_identifier: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=8, max_length=256)

    @field_validator("login_identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()


class RegisterRequest(BaseModel):
    invitation_token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=12, max_length=256)
    display_name: str | None = Field(default=None, min_length=1, max_length=100)


class WorkspaceRead(BaseModel):
    membership_id: UUID
    organization_id: UUID
    organization_name: str
    organization_type: str
    roles: list[str]
    permissions: list[str]


class UserRead(BaseModel):
    id: UUID
    login_identifier: str
    mfa_enabled: bool
    last_login_at: datetime | None


class MeResponse(BaseModel):
    user: UserRead
    workspaces: list[WorkspaceRead]
    current_membership_id: UUID


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    me: MeResponse


class MemberInviteRequest(BaseModel):
    org_id: UUID
    name: str = Field(min_length=1, max_length=100)
    login_identifier: str = Field(min_length=3, max_length=160)
    role_codes: list[str] = Field(min_length=1, max_length=4)
    title: str | None = Field(default=None, max_length=100)

    @field_validator("login_identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()


class InvitationRead(BaseModel):
    member_id: UUID
    org_id: UUID
    login_identifier: str
    role_codes: list[str]
    expires_at: datetime
    invitation_token: str | None = None


class MemberRead(BaseModel):
    id: UUID
    org_id: UUID
    name: str
    title: str | None
    status: str
    roles: list[str]
    has_login: bool
    created_at: datetime


class MemberStatusUpdate(BaseModel):
    status: str
    reason: str = Field(min_length=2, max_length=500)


class WeChatContactCreate(BaseModel):
    org_id: UUID
    name: str = Field(min_length=1, max_length=100)
    title: str | None = Field(default=None, max_length=100)
