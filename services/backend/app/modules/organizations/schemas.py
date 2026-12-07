from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    legal_name: str = Field(min_length=2, max_length=200)
    registration_ref: str | None = Field(default=None, max_length=160)

    @field_validator("name", "legal_name")
    @classmethod
    def strip_required_fields(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("字段去除空格后至少需要 2 个字符")
        return normalized


class PartnerRelationshipCreate(OrganizationCreate):
    direction: str


class RelationshipCreate(BaseModel):
    partner_org_id: UUID
    direction: str


class StaffAssignmentCreate(BaseModel):
    internal_member_id: UUID
    duty: str = Field(min_length=2, max_length=40)
    primary: bool = False


class UnlinkedOrganizationArchive(BaseModel):
    reason: str = Field(min_length=2, max_length=500)
