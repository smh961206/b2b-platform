from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin
from app.domain.enums import (
    BindingStatus,
    DeviceStatus,
    EvidenceLevel,
    GroupMemberStatus,
    GroupStatus,
    RobotStatus,
    WeChatProvider,
)


class WeChatIdentity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "wechat_identities"
    __table_args__ = (
        UniqueConstraint("provider", "stable_external_id", name="uq_identity_provider_external"),
        Index("ix_identities_display_name", "display_name"),
    )

    provider: Mapped[WeChatProvider] = mapped_column(
        Enum(WeChatProvider, native_enum=False, length=20),
        nullable=False,
        default=WeChatProvider.WECHAT,
    )
    stable_external_id: Mapped[str | None] = mapped_column(String(160))
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    evidence_level: Mapped[EvidenceLevel] = mapped_column(
        Enum(EvidenceLevel, native_enum=False, length=40),
        nullable=False,
        default=EvidenceLevel.UNVERIFIED,
    )


class WeChatBinding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "wechat_bindings"
    __table_args__ = (
        Index(
            "uq_active_identity_binding",
            "identity_id",
            unique=True,
            sqlite_where=text("status = 'ACTIVE'"),
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index("ix_bindings_member_status", "member_id", "status"),
    )

    identity_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_identities.id", ondelete="RESTRICT"), nullable=False
    )
    member_id: Mapped[UUID] = mapped_column(
        ForeignKey("organization_members.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[BindingStatus] = mapped_column(
        Enum(BindingStatus, native_enum=False, length=20),
        nullable=False,
        default=BindingStatus.PENDING,
    )
    verification_method: Mapped[str | None] = mapped_column(String(40))
    challenge_hash: Mapped[str | None] = mapped_column(String(64))
    challenge_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WeChatGroup(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "wechat_groups"
    __table_args__ = (
        Index(
            "uq_active_group_relationship",
            "relationship_id",
            unique=True,
            sqlite_where=text("status = 'ACTIVE'"),
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index("ix_groups_relationship_status", "relationship_id", "status"),
    )

    relationship_id: Mapped[UUID] = mapped_column(
        ForeignKey("relationships.id", ondelete="CASCADE"), nullable=False
    )
    provider_group_ref: Mapped[str | None] = mapped_column(String(200))
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[GroupStatus] = mapped_column(
        Enum(GroupStatus, native_enum=False, length=30),
        nullable=False,
        default=GroupStatus.DRAFT,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by_member_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organization_members.id", ondelete="SET NULL")
    )
    created_by_member_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organization_members.id", ondelete="SET NULL")
    )


class GroupMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "group_members"
    __table_args__ = (
        UniqueConstraint("group_id", "identity_id", name="uq_group_member_identity"),
        Index("ix_group_members_status", "group_id", "status"),
    )

    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_groups.id", ondelete="CASCADE"), nullable=False
    )
    identity_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_identities.id", ondelete="RESTRICT"), nullable=False
    )
    member_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organization_members.id", ondelete="SET NULL")
    )
    status: Mapped[GroupMemberStatus] = mapped_column(
        Enum(GroupMemberStatus, native_enum=False, length=20),
        nullable=False,
        default=GroupMemberStatus.OBSERVED,
    )
    group_alias: Mapped[str | None] = mapped_column(String(120))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RobotAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "robot_accounts"

    merchant_org_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[RobotStatus] = mapped_column(
        Enum(RobotStatus, native_enum=False, length=20),
        nullable=False,
        default=RobotStatus.ACTIVE,
    )


class AgentDevice(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "agent_devices"
    __table_args__ = (
        UniqueConstraint("robot_id", "device_key_fingerprint", name="uq_robot_device_key"),
        Index("ix_devices_status_heartbeat", "status", "last_heartbeat_at"),
    )

    robot_id: Mapped[UUID] = mapped_column(
        ForeignKey("robot_accounts.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    device_key_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    capabilities: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    software_version: Mapped[str] = mapped_column(String(40), nullable=False)
    wechat_version: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[DeviceStatus] = mapped_column(
        Enum(DeviceStatus, native_enum=False, length=20),
        nullable=False,
        default=DeviceStatus.ACTIVE,
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RobotGroupAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "robot_group_assignments"
    __table_args__ = (
        UniqueConstraint("group_id", "device_id", name="uq_group_device_assignment"),
        Index("ix_robot_assignments_active", "group_id", "active"),
    )

    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_groups.id", ondelete="CASCADE"), nullable=False
    )
    robot_id: Mapped[UUID] = mapped_column(
        ForeignKey("robot_accounts.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[UUID] = mapped_column(
        ForeignKey("agent_devices.id", ondelete="CASCADE"), nullable=False
    )
    primary_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    lease_token: Mapped[str | None] = mapped_column(String(64))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GroupPolicy(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "group_policies"
    __table_args__ = (UniqueConstraint("group_id", name="uq_group_policy"),)

    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_groups.id", ondelete="CASCADE"), nullable=False
    )
    automation_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="L1")
    allowed_actions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    limits: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)


class WeChatMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("device_id", "source_event_key", name="uq_message_device_event"),
        Index("ix_messages_group_occurred", "group_id", "occurred_at"),
    )

    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("wechat_groups.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[UUID] = mapped_column(
        ForeignKey("agent_devices.id", ondelete="RESTRICT"), nullable=False
    )
    source_event_key: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_id: Mapped[str | None] = mapped_column(String(200))
    sender_identity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("wechat_identities.id", ondelete="SET NULL")
    )
    sender_display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    raw_ref: Mapped[str | None] = mapped_column(String(500))
    history_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Attachment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "attachments"
    __table_args__ = (Index("ix_attachments_message", "message_id"),)

    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    blob_id: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(120), nullable=False)
    size: Mapped[int] = mapped_column(nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    scan_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
