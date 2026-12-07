from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import APIError
from app.domain.enums import MemberStatus, OrganizationStatus, UserStatus
from app.domain.iam.models import (
    AuthSession,
    MemberRole,
    OrganizationMember,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.domain.organizations.models import Organization
from app.modules.iam.schemas import MeResponse, UserRead, WorkspaceRead


def build_me(db: Session, user_id: UUID, current_membership_id: UUID) -> MeResponse:
    user = db.get(User, user_id)
    if user is None:
        raise APIError(401, "UNAUTHENTICATED", "用户不存在")

    now = datetime.now(UTC)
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
    workspaces: list[WorkspaceRead] = []
    for membership in memberships:
        organization = db.get(Organization, membership.org_id)
        if organization is None:
            continue
        roles = list(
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
        permissions = sorted(
            set(
                db.scalars(
                    select(Permission.code)
                    .join(
                        RolePermission,
                        RolePermission.permission_id == Permission.id,
                    )
                    .where(RolePermission.role_id.in_([role.id for role in roles]))
                )
            )
        )
        workspaces.append(
            WorkspaceRead(
                membership_id=membership.id,
                organization_id=organization.id,
                organization_name=organization.name,
                organization_type=organization.org_type.value,
                roles=[role.code for role in roles],
                permissions=permissions,
            )
        )

    return MeResponse(
        user=UserRead(
            id=user.id,
            login_identifier=user.login_identifier,
            mfa_enabled=user.mfa_enabled,
            last_login_at=user.last_login_at,
        ),
        workspaces=workspaces,
        current_membership_id=current_membership_id,
    )


def revoke_user_sessions(
    db: Session, *, user_id: UUID, keep_session_id: UUID | None = None
) -> None:
    conditions = [
        AuthSession.user_id == user_id,
        AuthSession.revoked_at.is_(None),
    ]
    if keep_session_id:
        conditions.append(AuthSession.id != keep_session_id)
    for session in db.scalars(select(AuthSession).where(and_(*conditions))):
        session.revoked_at = datetime.now(UTC)


def get_member_roles(db: Session, member_id: UUID) -> list[Role]:
    now = datetime.now(UTC)
    return list(
        db.scalars(
            select(Role)
            .join(MemberRole, MemberRole.role_id == Role.id)
            .where(
                MemberRole.member_id == member_id,
                MemberRole.valid_from <= now,
                or_(MemberRole.valid_to.is_(None), MemberRole.valid_to > now),
            )
        )
    )


def ensure_active_user(db: Session, login_identifier: str) -> User:
    user = db.scalar(select(User).where(User.login_identifier == login_identifier))
    if user is None or user.status != UserStatus.ACTIVE:
        raise APIError(401, "INVALID_CREDENTIALS", "账号或密码错误")
    return user
