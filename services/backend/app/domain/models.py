"""Import all mappings so Alembic and session configuration see the full schema."""

from app.domain.iam.models import (
    AuthSession,
    MemberInvitation,
    MemberRole,
    OrganizationMember,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.domain.organizations.models import (
    BusinessRelationship,
    Organization,
    StaffAssignment,
)
from app.domain.wechat.models import (
    AgentDevice,
    Attachment,
    GroupMember,
    GroupPolicy,
    RobotAccount,
    RobotGroupAssignment,
    WeChatBinding,
    WeChatGroup,
    WeChatIdentity,
    WeChatMessage,
)
from app.domain.workflow.models import (
    AgentTask,
    AuditLog,
    IdempotencyRecord,
    InboxEvent,
    OutboxEvent,
    Task,
)

__all__ = [
    "AgentDevice",
    "AgentTask",
    "Attachment",
    "AuditLog",
    "AuthSession",
    "BusinessRelationship",
    "GroupMember",
    "GroupPolicy",
    "IdempotencyRecord",
    "InboxEvent",
    "MemberInvitation",
    "MemberRole",
    "Organization",
    "OrganizationMember",
    "OutboxEvent",
    "Permission",
    "RobotAccount",
    "RobotGroupAssignment",
    "Role",
    "RolePermission",
    "StaffAssignment",
    "Task",
    "User",
    "WeChatBinding",
    "WeChatGroup",
    "WeChatIdentity",
    "WeChatMessage",
]
