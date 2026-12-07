from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import APIError
from app.core.security import decode_access_token
from app.domain.enums import (
    MemberStatus,
    OrganizationStatus,
    RelationshipStatus,
    UserStatus,
)
from app.domain.iam.models import (
    AuthSession,
    MemberRole,
    OrganizationMember,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.domain.organizations.models import BusinessRelationship, Organization, StaffAssignment
from app.domain.wechat.models import AgentDevice

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: AuthSession
    membership: OrganizationMember
    organization: Organization
    roles: tuple[Role, ...]
    permissions: frozenset[str]
    request_id: str

    @property
    def role_codes(self) -> frozenset[str]:
        return frozenset(role.code for role in self.roles)

    @property
    def is_internal(self) -> bool:
        return self.organization.org_type.value == "MERCHANT"

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions


def get_auth_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    bearer_token: Annotated[str | None, Depends(oauth2_scheme)],
    membership_header: Annotated[str | None, Header(alias="X-Membership-Id")] = None,
) -> AuthContext:
    token = bearer_token or request.cookies.get("b2b_session")
    if not token:
        raise APIError(401, "UNAUTHENTICATED", "请先登录")

    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
        token_version = int(str(payload["ver"]))
    except (KeyError, TypeError, ValueError):
        raise APIError(401, "INVALID_SESSION", "登录凭证无效或已过期") from None
    except Exception as exc:
        raise APIError(401, "INVALID_SESSION", "登录凭证无效或已过期") from exc

    user = db.get(User, user_id)
    auth_session = db.get(AuthSession, session_id)
    now = datetime.now(UTC)
    if (
        user is None
        or auth_session is None
        or auth_session.user_id != user.id
        or auth_session.revoked_at is not None
        or _as_utc(auth_session.expires_at) <= now
        or user.status != UserStatus.ACTIVE
        or user.auth_version != token_version
        or auth_session.auth_version != token_version
    ):
        raise APIError(401, "SESSION_REVOKED", "登录已失效，请重新登录")

    memberships = list(
        db.scalars(
            select(OrganizationMember)
            .join(Organization, Organization.id == OrganizationMember.org_id)
            .where(
                OrganizationMember.user_id == user.id,
                OrganizationMember.status == MemberStatus.ACTIVE,
                Organization.status == OrganizationStatus.ACTIVE,
            )
            .order_by(OrganizationMember.created_at.asc())
        )
    )
    if not memberships:
        raise APIError(403, "NO_WORKSPACE", "账户未加入有效企业")

    membership: OrganizationMember | None = None
    if membership_header:
        try:
            requested_id = UUID(membership_header)
        except ValueError:
            raise APIError(400, "INVALID_MEMBERSHIP", "工作空间标识格式错误") from None
        membership = next((item for item in memberships if item.id == requested_id), None)
        if membership is None:
            raise APIError(403, "INVALID_MEMBERSHIP", "无权使用该工作空间")
    else:
        membership = memberships[0]

    organization = db.get(Organization, membership.org_id)
    if organization is None or organization.status != OrganizationStatus.ACTIVE:
        raise APIError(403, "WORKSPACE_INACTIVE", "企业工作空间不可用")

    roles = tuple(
        db.scalars(
            select(Role)
            .join(MemberRole, MemberRole.role_id == Role.id)
            .where(
                MemberRole.member_id == membership.id,
                MemberRole.valid_from <= now,
                or_(MemberRole.valid_to.is_(None), MemberRole.valid_to > now),
            )
        )
    )
    if not roles:
        raise APIError(403, "NO_ROLE", "当前工作空间未配置有效岗位")

    permissions = frozenset(
        db.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id.in_([role.id for role in roles]))
        )
    )
    auth_session.last_seen_at = now
    auth_session.user_agent_hint = (request.headers.get("user-agent") or "")[:255] or None
    db.commit()

    return AuthContext(
        user=user,
        session=auth_session,
        membership=membership,
        organization=organization,
        roles=roles,
        permissions=permissions,
        request_id=getattr(request.state, "request_id", ""),
    )


CurrentContext = Annotated[AuthContext, Depends(get_auth_context)]
DatabaseSession = Annotated[Session, Depends(get_db)]


def require_permission(permission: str) -> Callable[..., AuthContext]:
    def dependency(context: CurrentContext) -> AuthContext:
        if permission not in context.permissions:
            raise APIError(403, "PERMISSION_DENIED", "当前岗位无权执行此操作")
        return context

    return dependency


def authorized_relationships(
    db: Session, context: AuthContext, *, directions: tuple[str, ...] | None = None
) -> list[BusinessRelationship]:
    conditions = [BusinessRelationship.status == RelationshipStatus.ACTIVE]
    if directions:
        conditions.append(BusinessRelationship.direction.in_(directions))

    if context.organization.org_type.value == "MERCHANT":
        conditions.append(BusinessRelationship.merchant_org_id == context.organization.id)
        if not context.has_permission("relationship.manage"):
            assigned_ids = select(StaffAssignment.relationship_id).where(
                StaffAssignment.internal_member_id == context.membership.id,
                StaffAssignment.status == "ACTIVE",
            )
            conditions.append(BusinessRelationship.id.in_(assigned_ids))
    else:
        conditions.append(BusinessRelationship.partner_org_id == context.organization.id)

    return list(
        db.scalars(
            select(BusinessRelationship)
            .where(and_(*conditions))
            .order_by(BusinessRelationship.created_at.desc())
        )
    )


def get_authorized_relationship(
    db: Session, context: AuthContext, relationship_id: UUID
) -> BusinessRelationship:
    relationship = next(
        (item for item in authorized_relationships(db, context) if item.id == relationship_id),
        None,
    )
    if relationship is None:
        raise APIError(404, "NOT_FOUND", "合作关系不存在")
    return relationship


def get_authenticated_device(
    db: Annotated[Session, Depends(get_db)],
    device_key: Annotated[str | None, Header(alias="X-Device-Key")] = None,
) -> tuple[AgentDevice, str]:
    if not device_key:
        raise APIError(401, "DEVICE_UNAUTHENTICATED", "缺少设备凭证")
    fingerprint = __import__("hashlib").sha256(device_key.encode()).hexdigest()
    device = db.scalar(
        select(AgentDevice).where(
            AgentDevice.device_key_fingerprint == fingerprint,
            AgentDevice.status.in_(["ACTIVE", "OFFLINE"]),
        )
    )
    if device is None:
        raise APIError(401, "DEVICE_UNAUTHENTICATED", "设备凭证无效")
    return device, device_key


DeviceContext = Annotated[tuple[AgentDevice, str], Depends(get_authenticated_device)]
