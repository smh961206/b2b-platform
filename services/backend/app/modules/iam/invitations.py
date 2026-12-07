from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext
from app.core.exceptions import APIError, conflict, forbidden, not_found
from app.core.security import new_secret, sha256_text
from app.domain.enums import (
    InvitationStatus,
    MemberStatus,
    OrganizationType,
    RoleScope,
    TaskStatus,
)
from app.domain.iam.models import (
    AuthSession,
    MemberInvitation,
    OrganizationMember,
    Role,
    User,
)
from app.domain.organizations.models import BusinessRelationship, Organization
from app.domain.workflow.models import Task
from app.modules.iam.schemas import (
    InvitationRead,
    MemberInviteRequest,
    WeChatContactCreate,
)
from app.services.audit import add_user_audit
from app.services.commands import run_idempotent_command
from app.services.events import add_outbox_event


def _relationship_for_org(db: Session, context: AuthContext, org_id: UUID) -> BusinessRelationship:
    relationship = db.scalar(
        select(BusinessRelationship).where(
            BusinessRelationship.merchant_org_id == context.organization.id,
            BusinessRelationship.partner_org_id == org_id,
        )
    )
    if relationship is None:
        raise not_found("企业关系")
    return relationship


def _target_org(db: Session, context: AuthContext, org_id: UUID) -> tuple[Organization, UUID]:
    organization = db.get(Organization, org_id)
    if organization is None:
        raise not_found("企业")
    if org_id == context.organization.id:
        if not context.has_permission("member.manage"):
            raise forbidden("当前岗位无权管理成员")
        relationship = db.scalar(
            select(BusinessRelationship).where(
                BusinessRelationship.merchant_org_id == context.organization.id
            )
        )
        if relationship is not None:
            return organization, relationship.merchant_org_id
        return organization, organization.id
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise not_found("企业")
    relationship = _relationship_for_org(db, context, org_id)
    return organization, relationship.merchant_org_id


def _validate_roles(
    db: Session,
    context: AuthContext,
    organization: Organization,
    role_codes: list[str],
) -> list[Role]:
    roles = list(db.scalars(select(Role).where(Role.code.in_(role_codes))))
    if len(roles) != len(set(role_codes)):
        raise APIError(422, "UNKNOWN_ROLE", "包含不存在的岗位")
    scope = RoleScope.INTERNAL if organization.org_type == OrganizationType.MERCHANT else None
    if scope is not None:
        if any(role.scope != scope for role in roles):
            raise APIError(422, "INVALID_ROLE_SCOPE", "外部岗位不能授予内部企业")
    else:
        relationship = db.scalar(
            select(BusinessRelationship).where(
                BusinessRelationship.merchant_org_id == context.organization.id,
                BusinessRelationship.partner_org_id == organization.id,
            )
        )
        expected_scope = (
            RoleScope.SUPPLIER
            if relationship and relationship.direction.value == "SUPPLIER"
            else RoleScope.CUSTOMER
        )
        if any(role.scope != expected_scope for role in roles):
            raise APIError(422, "INVALID_ROLE_SCOPE", "岗位类型与企业关系不一致")
        if (
            context.organization.id != organization.id
            and any(role.code.endswith("_admin") for role in roles)
            and not context.has_permission("org.manage")
        ):
            raise forbidden("只有内部管理员可指定外部企业管理员")
        if (
            context.organization.id == organization.id
            and any(role.code.endswith("_admin") for role in roles)
            and not context.has_permission("member.manage")
        ):
            raise forbidden("外部企业管理员岗位需要成员管理权限")
    return roles


def invite_member(
    db: Session,
    context: AuthContext,
    *,
    payload: MemberInviteRequest,
    idempotency_key: str,
) -> dict[str, object]:
    if not context.has_permission("member.manage"):
        raise forbidden("当前岗位无权邀请成员")

    def operation() -> dict[str, object]:
        organization, merchant_org_id = _target_org(db, context, payload.org_id)
        roles = _validate_roles(db, context, organization, payload.role_codes)
        if db.scalar(select(User).where(User.login_identifier == payload.login_identifier)):
            raise conflict("登录账号已存在")
        pending = db.scalar(
            select(MemberInvitation).where(
                MemberInvitation.login_identifier == payload.login_identifier,
                MemberInvitation.status == InvitationStatus.PENDING,
            )
        )
        if pending:
            raise conflict("该登录账号已有待处理邀请")

        now = datetime.now(UTC)
        member = OrganizationMember(
            org_id=organization.id,
            user_id=None,
            name=payload.name.strip(),
            title=payload.title,
            status=MemberStatus.INVITED,
        )
        db.add(member)
        db.flush()

        raw_token = new_secret("inv_")
        invitation = MemberInvitation(
            org_id=organization.id,
            member_id=member.id,
            invited_by_member_id=context.membership.id,
            login_identifier=payload.login_identifier,
            role_codes=[role.code for role in roles],
            token_hash=sha256_text(raw_token),
            expires_at=now + timedelta(days=7),
            status=InvitationStatus.PENDING,
        )
        db.add(invitation)
        add_user_audit(
            db,
            context,
            action="member.invited",
            subject_type="organization_member",
            subject_id=str(member.id),
            merchant_org_id=merchant_org_id,
            after={
                "org_id": str(organization.id),
                "role_codes": payload.role_codes,
                "login_identifier": payload.login_identifier,
            },
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=merchant_org_id,
            event_type="member.invited",
            aggregate_type="organization_member",
            aggregate_id=member.id,
            aggregate_version=1,
            payload={
                "member_id": str(member.id),
                "org_id": str(organization.id),
                "invitation_id": str(invitation.id),
            },
        )
        db.flush()
        return InvitationRead(
            member_id=member.id,
            org_id=organization.id,
            login_identifier=payload.login_identifier,
            role_codes=[role.code for role in roles],
            expires_at=invitation.expires_at,
            invitation_token=raw_token,
        ).model_dump(mode="json")

    return run_idempotent_command(
        db,
        context,
        command="member.invite",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )


def create_wechat_contact(
    db: Session,
    context: AuthContext,
    *,
    payload: WeChatContactCreate,
    idempotency_key: str,
) -> dict[str, object]:
    if not context.has_permission("member.manage"):
        raise forbidden("当前岗位无权新增微信联系人")

    def operation() -> dict[str, object]:
        organization, merchant_org_id = _target_org(db, context, payload.org_id)
        duplicate = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.org_id == organization.id,
                OrganizationMember.name == payload.name.strip(),
                OrganizationMember.user_id.is_(None),
                OrganizationMember.status == MemberStatus.ACTIVE,
            )
        )
        if duplicate:
            raise conflict("同名仅微信联系人已存在，请先人工核验")
        member = OrganizationMember(
            org_id=organization.id,
            user_id=None,
            name=payload.name.strip(),
            title=payload.title,
            status=MemberStatus.ACTIVE,
        )
        db.add(member)
        db.flush()
        add_user_audit(
            db,
            context,
            action="member.wechat_contact_created",
            subject_type="organization_member",
            subject_id=str(member.id),
            merchant_org_id=merchant_org_id,
            after={
                "org_id": str(organization.id),
                "name": member.name,
                "login_enabled": False,
            },
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=merchant_org_id,
            event_type="member.wechat_contact_created",
            aggregate_type="organization_member",
            aggregate_id=member.id,
            aggregate_version=1,
            payload={
                "member_id": str(member.id),
                "org_id": str(organization.id),
            },
        )
        db.flush()
        return {
            "member_id": str(member.id),
            "org_id": str(organization.id),
            "name": member.name,
            "status": member.status.value,
            "login_enabled": False,
        }

    return run_idempotent_command(
        db,
        context,
        command="member.create_wechat_contact",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )


def change_member_status(
    db: Session,
    context: AuthContext,
    *,
    member_id: UUID,
    target_status: str,
    reason: str,
    idempotency_key: str,
) -> dict[str, object]:
    if not context.has_permission("member.manage"):
        raise forbidden("当前岗位无权变更成员状态")
    try:
        new_status = MemberStatus(target_status)
    except ValueError:
        raise APIError(422, "INVALID_STATUS", "成员状态无效") from None
    if new_status not in {MemberStatus.ACTIVE, MemberStatus.SUSPENDED, MemberStatus.LEFT}:
        raise APIError(422, "INVALID_TRANSITION", "该状态不能通过此接口设置")
    if len(reason.strip()) < 2:
        raise APIError(422, "REASON_REQUIRED", "必须填写变更原因")

    def operation() -> dict[str, object]:
        member = db.get(OrganizationMember, member_id)
        if member is None:
            raise not_found("成员")
        organization, merchant_org_id = _target_org(db, context, member.org_id)
        del organization
        if member.id == context.membership.id and new_status != MemberStatus.ACTIVE:
            raise conflict("不能停用当前登录成员")
        previous = member.status.value
        member.status = new_status
        if new_status != MemberStatus.ACTIVE and member.user_id:
            user = db.get(User, member.user_id)
            if user:
                user.auth_version += 1
                for auth_session in db.scalars(
                    select(AuthSession).where(
                        AuthSession.user_id == user.id,
                        AuthSession.revoked_at.is_(None),
                    )
                ):
                    auth_session.revoked_at = datetime.now(UTC)
        if new_status != MemberStatus.ACTIVE:
            for task in db.scalars(
                select(Task).where(
                    Task.assignee_member_id == member.id,
                    Task.status.in_([TaskStatus.OPEN, TaskStatus.CLAIMED]),
                )
            ):
                task.status = TaskStatus.CANCELLED
                task.resolution = {"reason": "member_inactive", "detail": reason}
        add_user_audit(
            db,
            context,
            action="member.status_changed",
            subject_type="organization_member",
            subject_id=str(member.id),
            merchant_org_id=merchant_org_id,
            before={"status": previous},
            after={"status": new_status.value},
            reason=reason,
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=merchant_org_id,
            event_type="member.status_changed",
            aggregate_type="organization_member",
            aggregate_id=member.id,
            aggregate_version=member.version if hasattr(member, "version") else 1,
            payload={"status": new_status.value},
        )
        db.flush()
        return {"member_id": str(member.id), "status": new_status.value}

    return run_idempotent_command(
        db,
        context,
        command="member.status",
        idempotency_key=idempotency_key,
        payload={
            "member_id": str(member_id),
            "status": target_status,
            "reason": reason,
        },
        operation=operation,
    )
