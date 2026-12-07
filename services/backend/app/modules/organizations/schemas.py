from uuid import UUID

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    legal_name: str | None = Field(default=None, max_length=200)
    registration_ref: str | None = Field(default=None, max_length=160)


class RelationshipCreate(BaseModel):
    partner_org_id: UUID
    direction: str
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Z0-9_-]+$")


class StaffAssignmentCreate(BaseModel):
    internal_member_id: UUID
    duty: str = Field(min_length=2, max_length=40)
    primary: bool = False
