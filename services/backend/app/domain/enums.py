from enum import StrEnum


class StringEnum(StrEnum):
    def __str__(self) -> str:
        return self.value


class OrganizationStatus(StringEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    ARCHIVED = "ARCHIVED"


class OrganizationType(StringEnum):
    MERCHANT = "MERCHANT"
    PARTNER = "PARTNER"


class RelationshipDirection(StringEnum):
    SUPPLIER = "SUPPLIER"
    CUSTOMER = "CUSTOMER"


class RelationshipStatus(StringEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    ARCHIVED = "ARCHIVED"


class UserStatus(StringEnum):
    ACTIVE = "ACTIVE"
    LOCKED = "LOCKED"
    DISABLED = "DISABLED"


class MemberStatus(StringEnum):
    INVITED = "INVITED"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    LEFT = "LEFT"


class RoleScope(StringEnum):
    INTERNAL = "INTERNAL"
    SUPPLIER = "SUPPLIER"
    CUSTOMER = "CUSTOMER"
    SERVICE = "SERVICE"


class InvitationStatus(StringEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


class StaffAssignmentStatus(StringEnum):
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"


class WeChatProvider(StringEnum):
    WECHAT = "WECHAT"


class EvidenceLevel(StringEnum):
    UNVERIFIED = "UNVERIFIED"
    DISPLAY_NAME_ONLY = "DISPLAY_NAME_ONLY"
    VERIFIED_EXTERNAL_ID = "VERIFIED_EXTERNAL_ID"
    ADMIN_CONFIRMED = "ADMIN_CONFIRMED"


class BindingStatus(StringEnum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class GroupStatus(StringEnum):
    DRAFT = "DRAFT"
    GROUP_PENDING = "GROUP_PENDING"
    BIND_PENDING = "BIND_PENDING"
    VERIFICATION = "VERIFICATION"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    ARCHIVED = "ARCHIVED"


class GroupMemberStatus(StringEnum):
    OBSERVED = "OBSERVED"
    VERIFIED = "VERIFIED"
    LEFT = "LEFT"
    UNKNOWN = "UNKNOWN"


class RobotStatus(StringEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    REVOKED = "REVOKED"


class DeviceStatus(StringEnum):
    ACTIVE = "ACTIVE"
    OFFLINE = "OFFLINE"
    PAUSED = "PAUSED"
    REVOKED = "REVOKED"


class TaskStatus(StringEnum):
    OPEN = "OPEN"
    CLAIMED = "CLAIMED"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class OutboxStatus(StringEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"


class AgentTaskKind(StringEnum):
    SEND_TEXT = "SEND_TEXT"
    SEND_FILE = "SEND_FILE"


class AgentTaskStatus(StringEnum):
    QUEUED = "QUEUED"
    LEASED = "LEASED"
    SENDING = "SENDING"
    SENT_VERIFIED = "SENT_VERIFIED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    UNKNOWN = "UNKNOWN"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class AuditActorType(StringEnum):
    USER = "USER"
    DEVICE = "DEVICE"
    SYSTEM = "SYSTEM"
