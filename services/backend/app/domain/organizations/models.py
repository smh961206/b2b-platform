from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin
from app.domain.enums import (
    OrganizationStatus,
    OrganizationType,
    RelationshipDirection,
    RelationshipStatus,
    StaffAssignmentStatus,
)


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "organizations"
    __table_args__ = (Index("ix_organizations_status_type", "status", "org_type"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(200))
    org_type: Mapped[OrganizationType] = mapped_column(
        Enum(OrganizationType, native_enum=False, length=20), nullable=False
    )
    status: Mapped[OrganizationStatus] = mapped_column(
        Enum(OrganizationStatus, native_enum=False, length=20),
        nullable=False,
        default=OrganizationStatus.ACTIVE,
    )
    registration_ref: Mapped[str | None] = mapped_column(String(160))


class BusinessRelationship(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "relationships"
    __table_args__ = (
        UniqueConstraint(
            "merchant_org_id",
            "partner_org_id",
            "direction",
            name="uq_relationship_scope_direction",
        ),
        Index(
            "uq_current_relationship_partner",
            "merchant_org_id",
            "partner_org_id",
            unique=True,
            sqlite_where=text("status != 'ARCHIVED'"),
            postgresql_where=text("status != 'ARCHIVED'"),
        ),
        CheckConstraint("merchant_org_id <> partner_org_id", name="distinct_organizations"),
        Index("ix_relationships_merchant_status", "merchant_org_id", "status"),
        Index("ix_relationships_partner_status", "partner_org_id", "status"),
    )

    merchant_org_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    partner_org_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    direction: Mapped[RelationshipDirection] = mapped_column(
        Enum(RelationshipDirection, native_enum=False, length=20), nullable=False
    )
    status: Mapped[RelationshipStatus] = mapped_column(
        Enum(RelationshipStatus, native_enum=False, length=20),
        nullable=False,
        default=RelationshipStatus.ACTIVE,
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)


class StaffAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_assignments"
    __table_args__ = (
        UniqueConstraint(
            "relationship_id",
            "internal_member_id",
            "duty",
            name="uq_assignment_relationship_member_duty",
        ),
        Index("ix_assignments_member_status", "internal_member_id", "status"),
    )

    relationship_id: Mapped[UUID] = mapped_column(
        ForeignKey("relationships.id", ondelete="CASCADE"), nullable=False
    )
    internal_member_id: Mapped[UUID] = mapped_column(
        ForeignKey("organization_members.id", ondelete="CASCADE"), nullable=False
    )
    duty: Mapped[str] = mapped_column(String(40), nullable=False)
    primary_flag: Mapped[bool] = mapped_column(nullable=False, default=False)
    status: Mapped[StaffAssignmentStatus] = mapped_column(
        Enum(StaffAssignmentStatus, native_enum=False, length=20),
        nullable=False,
        default=StaffAssignmentStatus.ACTIVE,
    )
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
