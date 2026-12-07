from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, authorized_relationships
from app.core.exceptions import not_found
from app.domain.enums import (
    BindingStatus,
    EvidenceLevel,
    GroupMemberStatus,
    MemberStatus,
    WeChatProvider,
)
from app.domain.iam.models import OrganizationMember
from app.domain.organizations.models import BusinessRelationship, Organization
from app.domain.wechat.models import (
    GroupMember,
    RobotGroupAssignment,
    WeChatBinding,
    WeChatGroup,
    WeChatIdentity,
)


def group_projection(db: Session, group: WeChatGroup) -> dict[str, object]:
    relationship = db.get(BusinessRelationship, group.relationship_id)
    partner = db.get(Organization, relationship.partner_org_id) if relationship else None
    member_count = int(
        db.scalar(
            select(func.count(GroupMember.id)).where(
                GroupMember.group_id == group.id,
                GroupMember.status != GroupMemberStatus.LEFT,
            )
        )
        or 0
    )
    verified_bindings = int(
        db.scalar(
            select(func.count(WeChatBinding.id))
            .join(GroupMember, GroupMember.member_id == WeChatBinding.member_id)
            .where(
                GroupMember.group_id == group.id,
                WeChatBinding.status == BindingStatus.ACTIVE,
            )
        )
        or 0
    )
    active_devices = int(
        db.scalar(
            select(func.count(RobotGroupAssignment.id)).where(
                RobotGroupAssignment.group_id == group.id,
                RobotGroupAssignment.active.is_(True),
            )
        )
        or 0
    )
    return {
        "id": str(group.id),
        "relationship_id": str(group.relationship_id),
        "direction": relationship.direction.value if relationship else None,
        "partner_org_id": str(relationship.partner_org_id) if relationship else None,
        "partner_org_name": partner.name if partner else None,
        "display_name": group.display_name,
        "provider_group_ref": group.provider_group_ref,
        "status": group.status.value,
        "verified_at": group.verified_at.isoformat() if group.verified_at else None,
        "member_count": member_count,
        "verified_binding_count": verified_bindings,
        "active_device_count": active_devices,
        "version": group.version,
    }


def get_group_for_context(db: Session, context: AuthContext, group_id: UUID) -> WeChatGroup:
    relationship_ids = {relationship.id for relationship in authorized_relationships(db, context)}
    group = db.get(WeChatGroup, group_id)
    if group is None or group.relationship_id not in relationship_ids:
        raise not_found("企业专属群")
    return group


def identity_display_evidence(stable_external_id: str | None) -> EvidenceLevel:
    return (
        EvidenceLevel.VERIFIED_EXTERNAL_ID
        if stable_external_id
        else EvidenceLevel.DISPLAY_NAME_ONLY
    )


def get_or_create_identity(
    db: Session,
    *,
    display_name: str,
    stable_external_id: str | None,
) -> WeChatIdentity:
    if stable_external_id:
        identity = db.scalar(
            select(WeChatIdentity).where(
                WeChatIdentity.provider == WeChatProvider.WECHAT,
                WeChatIdentity.stable_external_id == stable_external_id,
            )
        )
        if identity:
            identity.display_name = display_name
            identity.evidence_level = EvidenceLevel.VERIFIED_EXTERNAL_ID
            return identity
    identity = WeChatIdentity(
        provider=WeChatProvider.WECHAT,
        stable_external_id=stable_external_id,
        display_name=display_name,
        evidence_level=identity_display_evidence(stable_external_id),
    )
    db.add(identity)
    db.flush()
    return identity


def activate_group_checks(db: Session, group: WeChatGroup, context: AuthContext) -> list[str]:
    errors: list[str] = []
    relationship = db.get(BusinessRelationship, group.relationship_id)
    if relationship is None:
        errors.append("合作关系不存在")
        return errors
    if not group.provider_group_ref:
        errors.append("未记录实际群绑定证据")
    active_bindings = list(
        db.scalars(
            select(WeChatBinding)
            .join(OrganizationMember, OrganizationMember.id == WeChatBinding.member_id)
            .where(
                WeChatBinding.status == BindingStatus.ACTIVE,
                OrganizationMember.org_id.in_(
                    [relationship.partner_org_id, relationship.merchant_org_id]
                ),
                OrganizationMember.status == MemberStatus.ACTIVE,
            )
        )
    )
    org_ids = {
        member.org_id
        for binding in active_bindings
        if (member := db.get(OrganizationMember, binding.member_id)) is not None
    }
    if relationship.partner_org_id not in org_ids:
        errors.append("至少需要一名已绑定微信的合作企业有效成员")
    if relationship.merchant_org_id not in org_ids:
        errors.append("至少需要一名已绑定微信的内部有效成员")
    has_device = db.scalar(
        select(RobotGroupAssignment.id).where(
            RobotGroupAssignment.group_id == group.id,
            RobotGroupAssignment.active.is_(True),
        )
    )
    if not has_device:
        errors.append("未分配本地 Mock/生产设备")
    if context.organization.id not in {
        relationship.merchant_org_id,
        relationship.partner_org_id,
    }:
        errors.append("当前工作空间不属于该合作群")
    return errors
