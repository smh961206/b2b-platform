import re
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentContext,
    DatabaseSession,
    authorized_relationships,
    get_authorized_relationship,
)
from app.api.responses import envelope
from app.core.exceptions import APIError, conflict, forbidden, not_found
from app.core.security import new_secret, sha256_text
from app.domain.enums import (
    AgentTaskKind,
    BindingStatus,
    DeviceStatus,
    GroupMemberStatus,
    GroupStatus,
    MemberStatus,
    OrganizationType,
    RobotStatus,
    TaskStatus,
)
from app.domain.iam.models import OrganizationMember
from app.domain.organizations.models import BusinessRelationship
from app.domain.wechat.models import (
    AgentDevice,
    GroupMember,
    GroupPolicy,
    RobotAccount,
    RobotGroupAssignment,
    WeChatBinding,
    WeChatGroup,
    WeChatIdentity,
)
from app.domain.workflow.models import AgentTask, Task
from app.modules.wechat.schemas import (
    BindingChallengeRequest,
    DeviceCreate,
    GroupEvidenceUpdate,
    GroupMemberAdd,
    SendTaskCreate,
    WeChatGroupCreate,
)
from app.modules.wechat.service import (
    activate_group_checks,
    get_group_for_context,
    get_or_create_identity,
    group_projection,
)
from app.services.audit import add_user_audit
from app.services.commands import run_idempotent_command
from app.services.events import add_outbox_event

router = APIRouter(prefix="/wechat", tags=["wechat"])


@router.get("/groups")
def list_groups(
    request: Request, context: CurrentContext, db: DatabaseSession
) -> dict[str, object]:
    relationship_ids = [item.id for item in authorized_relationships(db, context)]
    groups = (
        list(
            db.scalars(
                select(WeChatGroup)
                .where(WeChatGroup.relationship_id.in_(relationship_ids))
                .order_by(WeChatGroup.created_at.asc())
            )
        )
        if relationship_ids
        else []
    )
    return envelope(request, [group_projection(db, group) for group in groups])


@router.get("/identities")
def list_verified_identities(
    request: Request, context: CurrentContext, db: DatabaseSession
) -> dict[str, object]:
    if not context.has_permission("wechat.read"):
        raise forbidden("当前岗位无权查看微信身份")
    relationships = authorized_relationships(db, context)
    allowed_org_ids = {context.organization.id}
    for relationship in relationships:
        allowed_org_ids.add(relationship.merchant_org_id)
        allowed_org_ids.add(relationship.partner_org_id)
    rows = db.execute(
        select(WeChatBinding, WeChatIdentity, OrganizationMember)
        .join(WeChatIdentity, WeChatIdentity.id == WeChatBinding.identity_id)
        .join(OrganizationMember, OrganizationMember.id == WeChatBinding.member_id)
        .where(
            WeChatBinding.status == BindingStatus.ACTIVE,
            OrganizationMember.org_id.in_(allowed_org_ids),
            OrganizationMember.status == MemberStatus.ACTIVE,
        )
        .order_by(OrganizationMember.name.asc())
    ).all()
    return envelope(
        request,
        [
            {
                "identity_id": str(identity.id),
                "member_id": str(member.id),
                "member_name": member.name,
                "org_id": str(member.org_id),
                "display_name": identity.display_name,
                "stable_external_id": identity.stable_external_id,
                "evidence_level": identity.evidence_level.value,
            }
            for _, identity, member in rows
        ],
    )


@router.get("/groups/{group_id}/members")
def list_group_members(
    group_id: UUID,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
) -> dict[str, object]:
    if not context.has_permission("wechat.read"):
        raise forbidden("当前岗位无权查看群成员")
    group = get_group_for_context(db, context, group_id)
    rows = db.execute(
        select(GroupMember, WeChatIdentity, OrganizationMember)
        .join(WeChatIdentity, WeChatIdentity.id == GroupMember.identity_id)
        .outerjoin(OrganizationMember, OrganizationMember.id == GroupMember.member_id)
        .where(GroupMember.group_id == group.id)
        .order_by(GroupMember.created_at.asc())
    ).all()
    return envelope(
        request,
        [
            {
                "id": str(group_member.id),
                "identity_id": str(identity.id),
                "display_name": identity.display_name,
                "member_id": str(member.id) if member else None,
                "member_name": member.name if member else None,
                "status": group_member.status.value,
            }
            for group_member, identity, member in rows
        ],
    )


@router.post("/groups")
def create_group(
    payload: WeChatGroupCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("wechat.manage"):
        raise forbidden("无权创建企业专属群")
    relationship = get_authorized_relationship(db, context, payload.relationship_id)

    def operation() -> dict[str, object]:
        existing_active = db.scalar(
            select(WeChatGroup).where(
                WeChatGroup.relationship_id == relationship.id,
                WeChatGroup.status == GroupStatus.ACTIVE,
            )
        )
        if existing_active:
            raise conflict("该合作关系已有有效专属群")
        group = WeChatGroup(
            relationship_id=relationship.id,
            display_name=payload.display_name.strip(),
            provider_group_ref=payload.provider_group_ref,
            status=GroupStatus.GROUP_PENDING if payload.provider_group_ref else GroupStatus.DRAFT,
            created_by_member_id=context.membership.id,
        )
        db.add(group)
        db.flush()
        db.add(
            GroupPolicy(
                group_id=group.id,
                automation_mode="L1",
                allowed_actions=["listen", "human_reply"],
                limits={"max_automatic_messages_per_hour": 0},
            )
        )
        add_user_audit(
            db,
            context,
            action="wechat.group_created",
            subject_type="wechat_group",
            subject_id=str(group.id),
            merchant_org_id=relationship.merchant_org_id,
            after={
                "relationship_id": str(relationship.id),
                "display_name": group.display_name,
                "status": group.status.value,
            },
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=relationship.merchant_org_id,
            event_type="wechat.group_created",
            aggregate_type="wechat_group",
            aggregate_id=group.id,
            aggregate_version=group.version,
            payload={
                "group_id": str(group.id),
                "relationship_id": str(relationship.id),
                "status": group.status.value,
            },
        )
        db.flush()
        return group_projection(db, group)

    data = run_idempotent_command(
        db,
        context,
        command="wechat.group.create",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )
    return envelope(request, data)


@router.patch("/groups/{group_id}/evidence")
def update_group_evidence(
    group_id: UUID,
    payload: GroupEvidenceUpdate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("wechat.manage"):
        raise forbidden("无权维护群绑定证据")
    group = get_group_for_context(db, context, group_id)
    relationship = db.get(BusinessRelationship, group.relationship_id)
    if relationship is None:
        raise not_found("合作关系")

    def operation() -> dict[str, object]:
        if group.version != payload.expected_version:
            raise conflict("群记录版本已变化，请刷新后重试")
        before = {
            "provider_group_ref": group.provider_group_ref,
            "display_name": group.display_name,
            "version": group.version,
        }
        group.provider_group_ref = payload.provider_group_ref.strip()
        if payload.display_name:
            group.display_name = payload.display_name.strip()
        group.status = GroupStatus.BIND_PENDING
        group.version += 1
        add_user_audit(
            db,
            context,
            action="wechat.group_evidence_updated",
            subject_type="wechat_group",
            subject_id=str(group.id),
            merchant_org_id=relationship.merchant_org_id,
            before=before,
            after={
                "provider_group_ref": group.provider_group_ref,
                "display_name": group.display_name,
                "version": group.version,
            },
        )
        db.flush()
        return group_projection(db, group)

    data = run_idempotent_command(
        db,
        context,
        command="wechat.group.evidence",
        idempotency_key=idempotency_key,
        payload={"group_id": str(group_id), **payload.model_dump(mode="json")},
        operation=operation,
    )
    return envelope(request, data)


@router.post("/groups/{group_id}/members")
def add_group_member(
    group_id: UUID,
    payload: GroupMemberAdd,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("member.manage"):
        raise forbidden("无权维护群成员映射")
    group = get_group_for_context(db, context, group_id)
    relationship = db.get(BusinessRelationship, group.relationship_id)
    if relationship is None:
        raise not_found("合作关系")

    def operation() -> dict[str, object]:
        identity = db.get(WeChatIdentity, payload.identity_id)
        member = db.get(OrganizationMember, payload.member_id)
        if identity is None or member is None:
            raise not_found("微信身份或成员")
        if member.org_id not in {
            relationship.merchant_org_id,
            relationship.partner_org_id,
        }:
            raise APIError(422, "ORG_MISMATCH", "成员不属于该合作群的企业范围")
        active_binding = db.scalar(
            select(WeChatBinding).where(
                WeChatBinding.identity_id == identity.id,
                WeChatBinding.member_id == member.id,
                WeChatBinding.status == BindingStatus.ACTIVE,
            )
        )
        if active_binding is None:
            raise conflict("微信身份与成员尚未完成有效绑定")
        group_member = db.scalar(
            select(GroupMember).where(
                GroupMember.group_id == group.id,
                GroupMember.identity_id == identity.id,
            )
        )
        if group_member:
            group_member.member_id = member.id
            group_member.status = GroupMemberStatus.VERIFIED
        else:
            group_member = GroupMember(
                group_id=group.id,
                identity_id=identity.id,
                member_id=member.id,
                status=GroupMemberStatus.VERIFIED,
                joined_at=datetime.now(UTC),
            )
            db.add(group_member)
        add_user_audit(
            db,
            context,
            action="wechat.group_member_verified",
            subject_type="wechat_group",
            subject_id=str(group.id),
            merchant_org_id=relationship.merchant_org_id,
            after={
                "identity_id": str(identity.id),
                "member_id": str(member.id),
            },
        )
        db.flush()
        return {
            "id": str(group_member.id),
            "group_id": str(group.id),
            "identity_id": str(identity.id),
            "member_id": str(member.id),
            "status": group_member.status.value,
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.group_member.add",
        idempotency_key=idempotency_key,
        payload={"group_id": str(group_id), **payload.model_dump(mode="json")},
        operation=operation,
    )
    return envelope(request, data)


@router.post("/groups/{group_id}/activate")
def activate_group(
    group_id: UUID,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    expected_version: int = Header(alias="If-Match-Version"),
) -> dict[str, object]:
    if not context.has_permission("wechat.manage"):
        raise forbidden("无权激活企业专属群")
    group = get_group_for_context(db, context, group_id)
    relationship = db.get(BusinessRelationship, group.relationship_id)
    if relationship is None:
        raise not_found("合作关系")

    def operation() -> dict[str, object]:
        if group.version != expected_version:
            raise conflict("群记录版本已变化，请刷新后重试")
        if group.status != GroupStatus.BIND_PENDING:
            raise conflict("只有待验证群可以激活")
        errors = activate_group_checks(db, group, context)
        if errors:
            raise APIError(409, "ACTIVATION_CHECKLIST_INCOMPLETE", "群激活检查未通过", errors)
        group.status = GroupStatus.ACTIVE
        group.verified_at = datetime.now(UTC)
        group.verified_by_member_id = context.membership.id
        group.version += 1
        for task in db.scalars(
            select(Task).where(
                Task.relationship_id == relationship.id,
                Task.type == "GROUP_PROVISION",
                Task.status.in_([TaskStatus.OPEN, TaskStatus.CLAIMED]),
            )
        ):
            task.status = TaskStatus.RESOLVED
            task.resolution = {
                "group_id": str(group.id),
                "verification": "manual_admin_confirmation",
            }
        add_user_audit(
            db,
            context,
            action="wechat.group_activated",
            subject_type="wechat_group",
            subject_id=str(group.id),
            merchant_org_id=relationship.merchant_org_id,
            after={
                "status": group.status.value,
                "provider_group_ref": group.provider_group_ref,
                "version": group.version,
            },
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=relationship.merchant_org_id,
            event_type="wechat.group_activated",
            aggregate_type="wechat_group",
            aggregate_id=group.id,
            aggregate_version=group.version,
            payload={"group_id": str(group.id)},
        )
        db.flush()
        return group_projection(db, group)

    data = run_idempotent_command(
        db,
        context,
        command="wechat.group.activate",
        idempotency_key=idempotency_key,
        payload={"group_id": str(group_id), "expected_version": expected_version},
        operation=operation,
    )
    return envelope(request, data)


@router.post("/bindings/challenge")
def create_binding_challenge(
    payload: BindingChallengeRequest,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("wechat.bind"):
        raise forbidden("当前岗位无权绑定微信身份")

    def operation() -> dict[str, object]:
        target_member = (
            _authorize_target_member(db, context, payload.member_id)
            if payload.member_id
            else context.membership
        )
        identity = get_or_create_identity(
            db,
            display_name=payload.display_name.strip(),
            stable_external_id=payload.stable_external_id,
        )
        active = db.scalar(
            select(WeChatBinding).where(
                WeChatBinding.identity_id == identity.id,
                WeChatBinding.status == BindingStatus.ACTIVE,
            )
        )
        if active:
            if active.member_id == target_member.id:
                raise conflict("当前身份已绑定")
            raise conflict("该微信身份已绑定其他成员，请管理员核验")
        pending = db.scalar(
            select(WeChatBinding).where(
                WeChatBinding.identity_id == identity.id,
                WeChatBinding.member_id == target_member.id,
                WeChatBinding.status == BindingStatus.PENDING,
            )
        )
        challenge = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = datetime.now(UTC) + timedelta(minutes=10)
        if pending:
            binding = pending
        else:
            binding = WeChatBinding(
                identity_id=identity.id,
                member_id=target_member.id,
                status=BindingStatus.PENDING,
            )
            db.add(binding)
        binding.challenge_hash = sha256_text(challenge)
        binding.challenge_expires_at = expires_at
        add_user_audit(
            db,
            context,
            action="wechat.binding_challenge_created",
            subject_type="wechat_binding",
            subject_id=str(binding.id),
            merchant_org_id=_merchant_org_for_member(db, binding.member_id),
            after={"identity_id": str(identity.id), "expires_at": expires_at.isoformat()},
        )
        db.flush()
        return {
            "binding_id": str(binding.id),
            "identity_id": str(identity.id),
            "challenge_code": challenge,
            "expires_at": expires_at.isoformat(),
            "warning": "验证码仅返回一次；当前 P1 未向真实微信发送。",
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.binding.challenge",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )
    return envelope(request, data)


@router.post("/bindings/{binding_id}/verify")
def verify_binding(
    binding_id: UUID,
    payload: dict[str, str],
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    code = payload.get("challenge_code", "")
    if not re.fullmatch(r"\d{6}", code):
        raise APIError(422, "INVALID_CHALLENGE", "验证码格式错误")

    def operation() -> dict[str, object]:
        binding = db.get(WeChatBinding, binding_id)
        if binding is None:
            raise not_found("绑定记录")
        _authorize_target_member(db, context, binding.member_id)
        if binding.status != BindingStatus.PENDING:
            raise conflict("绑定记录状态不允许验证")
        expires = (
            binding.challenge_expires_at.replace(tzinfo=UTC)
            if binding.challenge_expires_at and binding.challenge_expires_at.tzinfo is None
            else binding.challenge_expires_at
        )
        if (
            not binding.challenge_hash
            or expires is None
            or expires <= datetime.now(UTC)
            or binding.challenge_hash != sha256_text(code)
        ):
            raise APIError(400, "INVALID_CHALLENGE", "验证码错误或已过期")
        existing_active = db.scalar(
            select(WeChatBinding).where(
                WeChatBinding.identity_id == binding.identity_id,
                WeChatBinding.status == BindingStatus.ACTIVE,
            )
        )
        if existing_active and existing_active.id != binding.id:
            raise conflict("该微信身份已绑定其他成员")
        binding.status = BindingStatus.ACTIVE
        binding.verification_method = "ONE_TIME_CODE"
        binding.verified_at = datetime.now(UTC)
        binding.challenge_hash = None
        add_user_audit(
            db,
            context,
            action="wechat.binding_verified",
            subject_type="wechat_binding",
            subject_id=str(binding.id),
            merchant_org_id=_merchant_org_for_member(db, binding.member_id),
            after={"identity_id": str(binding.identity_id)},
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=_merchant_org_for_member(db, binding.member_id),
            event_type="wechat.binding_verified",
            aggregate_type="wechat_binding",
            aggregate_id=binding.id,
            aggregate_version=1,
            payload={
                "binding_id": str(binding.id),
                "member_id": str(binding.member_id),
            },
        )
        db.flush()
        return {
            "binding_id": str(binding.id),
            "status": binding.status.value,
            "verified_at": binding.verified_at.isoformat(),
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.binding.verify",
        idempotency_key=idempotency_key,
        payload={"binding_id": str(binding_id), **payload},
        operation=operation,
    )
    return envelope(request, data)


@router.post("/bindings/{binding_id}/revoke")
def revoke_binding(
    binding_id: UUID,
    payload: dict[str, str],
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    reason = payload.get("reason", "").strip()
    if len(reason) < 2:
        raise APIError(422, "REASON_REQUIRED", "必须填写解绑原因")

    def operation() -> dict[str, object]:
        binding = db.get(WeChatBinding, binding_id)
        if binding is None:
            raise not_found("绑定记录")
        _authorize_target_member(db, context, binding.member_id)
        if binding.status == BindingStatus.REVOKED:
            return {
                "binding_id": str(binding.id),
                "status": binding.status.value,
                "idempotent_replay": True,
            }
        previous_status = binding.status.value
        binding.status = BindingStatus.REVOKED
        for group_member in db.scalars(
            select(GroupMember).where(
                GroupMember.identity_id == binding.identity_id,
                GroupMember.member_id == binding.member_id,
            )
        ):
            group_member.status = GroupMemberStatus.LEFT
            group_member.left_at = datetime.now(UTC)
        merchant_org_id = _merchant_org_for_member(db, binding.member_id)
        add_user_audit(
            db,
            context,
            action="wechat.binding_revoked",
            subject_type="wechat_binding",
            subject_id=str(binding.id),
            merchant_org_id=merchant_org_id,
            before={"status": previous_status},
            after={"status": binding.status.value},
            reason=reason,
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=merchant_org_id,
            event_type="wechat.binding_revoked",
            aggregate_type="wechat_binding",
            aggregate_id=binding.id,
            aggregate_version=1,
            payload={
                "binding_id": str(binding.id),
                "member_id": str(binding.member_id),
                "identity_id": str(binding.identity_id),
            },
        )
        db.flush()
        return {
            "binding_id": str(binding.id),
            "status": binding.status.value,
            "idempotent_replay": False,
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.binding.revoke",
        idempotency_key=idempotency_key,
        payload={"binding_id": str(binding_id), "reason": reason},
        operation=operation,
    )
    return envelope(request, data)


def _merchant_org_for_member(db: Session, member_id: UUID) -> UUID:
    member = db.get(OrganizationMember, member_id)
    if member is None:
        raise not_found("成员")
    from app.domain.organizations.models import Organization

    organization = db.get(Organization, member.org_id)
    if organization and organization.org_type.value == "MERCHANT":
        return organization.id
    relationship = db.scalar(
        select(BusinessRelationship).where(BusinessRelationship.partner_org_id == member.org_id)
    )
    if relationship is None:
        raise not_found("合作关系")
    return relationship.merchant_org_id


def _authorize_target_member(
    db: Session,
    context: CurrentContext,
    target_member_id: UUID,
) -> OrganizationMember:
    if target_member_id == context.membership.id:
        return context.membership
    if not context.has_permission("member.manage"):
        raise forbidden("无权为其他成员发起微信绑定")
    target = db.get(OrganizationMember, target_member_id)
    if target is None or target.status != MemberStatus.ACTIVE:
        raise not_found("成员")
    if target.org_id == context.organization.id:
        return target
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise not_found("成员")
    relationship = db.scalar(
        select(BusinessRelationship).where(
            BusinessRelationship.merchant_org_id == context.organization.id,
            BusinessRelationship.partner_org_id == target.org_id,
        )
    )
    if relationship is None:
        raise not_found("成员")
    return target


@router.post("/devices")
def create_device(
    payload: DeviceCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("wechat.manage"):
        raise forbidden("无权登记设备")
    if context.organization.org_type.value != "MERCHANT":
        raise forbidden("只有内部管理端可登记设备")
    group = get_group_for_context(db, context, payload.group_id) if payload.group_id else None
    relationship = (
        db.get(BusinessRelationship, group.relationship_id) if group is not None else None
    )

    def operation() -> dict[str, object]:
        robot = db.scalar(
            select(RobotAccount).where(
                RobotAccount.merchant_org_id == context.organization.id,
                RobotAccount.name == "默认协同机器人",
            )
        )
        if robot is None:
            robot = RobotAccount(
                merchant_org_id=context.organization.id,
                name="默认协同机器人",
                status=RobotStatus.ACTIVE,
            )
            db.add(robot)
            db.flush()
        raw_key = new_secret("dev_")
        device = AgentDevice(
            robot_id=robot.id,
            name=payload.name.strip(),
            device_key_fingerprint=sha256_text(raw_key),
            capabilities=payload.capabilities,
            software_version=payload.software_version,
            wechat_version=payload.wechat_version,
            status=DeviceStatus.OFFLINE,
        )
        db.add(device)
        db.flush()
        if group is not None and relationship is not None:
            db.add(
                RobotGroupAssignment(
                    group_id=group.id,
                    robot_id=robot.id,
                    device_id=device.id,
                    primary_flag=True,
                    active=True,
                )
            )
        add_user_audit(
            db,
            context,
            action="wechat.device_registered",
            subject_type="agent_device",
            subject_id=str(device.id),
            after={
                "name": device.name,
                "capabilities": payload.capabilities,
                "group_id": str(group.id) if group else None,
            },
        )
        db.flush()
        return {
            "device_id": str(device.id),
            "name": device.name,
            "device_key": raw_key,
            "warning": "设备密钥仅显示一次，请安全保存",
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.device.create",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )
    return envelope(request, data)


@router.post("/groups/{group_id}/send-tasks")
def queue_send_task(
    group_id: UUID,
    payload: SendTaskCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("wechat.send"):
        raise forbidden("当前岗位无权排队外部发送")
    group = get_group_for_context(db, context, group_id)
    relationship = db.get(BusinessRelationship, group.relationship_id)
    if relationship is None:
        raise not_found("合作关系")
    if payload.kind == "SEND_TEXT" and not payload.text:
        raise APIError(422, "TEXT_REQUIRED", "文本任务必须提供正文")
    if payload.kind == "SEND_FILE" and not payload.blob_ref:
        raise APIError(422, "FILE_REQUIRED", "文件任务必须提供受控文件引用")

    def operation() -> dict[str, object]:
        if group.status != GroupStatus.ACTIVE:
            raise conflict("只有已激活企业群可以创建发送任务")
        assignment = db.scalar(
            select(RobotGroupAssignment)
            .join(AgentDevice, AgentDevice.id == RobotGroupAssignment.device_id)
            .where(
                RobotGroupAssignment.group_id == group.id,
                RobotGroupAssignment.active.is_(True),
                AgentDevice.status == DeviceStatus.ACTIVE,
            )
            .order_by(AgentDevice.last_heartbeat_at.desc())
        )
        if assignment is None:
            raise conflict("群未分配在线有效设备")
        task = AgentTask(
            group_id=group.id,
            device_id=assignment.device_id,
            kind=AgentTaskKind(payload.kind),
            payload={
                "text": payload.text,
                "blob_ref": payload.blob_ref,
                "audience_snapshot": {
                    "relationship_id": str(group.relationship_id),
                    "direction": relationship.direction.value,
                },
            },
            idempotency_key=idempotency_key,
            expires_at=datetime.now(UTC) + timedelta(minutes=payload.expires_in_minutes),
        )
        db.add(task)
        add_user_audit(
            db,
            context,
            action="wechat.send_task_queued",
            subject_type="agent_task",
            subject_id=str(task.id),
            merchant_org_id=relationship.merchant_org_id,
            after={
                "group_id": str(group.id),
                "kind": task.kind.value,
                "expires_at": task.expires_at.isoformat(),
            },
        )
        db.flush()
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "group_id": str(group.id),
            "expires_at": task.expires_at.isoformat(),
        }

    data = run_idempotent_command(
        db,
        context,
        command="wechat.send_task.queue",
        idempotency_key=idempotency_key,
        payload={"group_id": str(group_id), **payload.model_dump(mode="json")},
        operation=operation,
    )
    return envelope(request, data)
