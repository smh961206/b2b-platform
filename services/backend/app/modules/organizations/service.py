import secrets
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext
from app.domain.enums import (
    GroupStatus,
    OrganizationType,
    RelationshipDirection,
    TaskStatus,
)
from app.domain.iam.models import OrganizationMember
from app.domain.organizations.models import (
    BusinessRelationship,
    Organization,
)
from app.domain.wechat.models import WeChatGroup
from app.domain.workflow.models import Task
from app.services.events import add_outbox_event


def generate_relationship_code(direction: RelationshipDirection) -> str:
    prefix = "SUP" if direction == RelationshipDirection.SUPPLIER else "CUS"
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"{prefix}-{date_part}-{suffix}"


def relationship_projection(db: Session, relationship: BusinessRelationship) -> dict[str, object]:
    merchant = db.get(Organization, relationship.merchant_org_id)
    partner = db.get(Organization, relationship.partner_org_id)
    groups = list(
        db.scalars(
            select(WeChatGroup).where(
                WeChatGroup.relationship_id == relationship.id,
                WeChatGroup.status != GroupStatus.ARCHIVED,
            )
        )
    )
    active_group = next((group for group in groups if group.status == GroupStatus.ACTIVE), None)
    return {
        "id": str(relationship.id),
        "code": relationship.code,
        "direction": relationship.direction.value,
        "status": relationship.status.value,
        "merchant_org_id": str(relationship.merchant_org_id),
        "merchant_org_name": merchant.name if merchant else "",
        "partner_org_id": str(relationship.partner_org_id),
        "partner_org_name": partner.name if partner else "",
        "partner_legal_name": partner.legal_name if partner else None,
        "group_count": len(groups),
        "active_group_id": str(active_group.id) if active_group else None,
        "active_group_status": active_group.status.value if active_group else None,
        "version": relationship.version,
    }


def create_group_provisioning_task(
    db: Session,
    context: AuthContext,
    *,
    relationship: BusinessRelationship,
) -> Task:
    task = Task(
        merchant_org_id=relationship.merchant_org_id,
        relationship_id=relationship.id,
        type="GROUP_PROVISION",
        subject_type="relationship",
        subject_id=str(relationship.id),
        status=TaskStatus.OPEN,
        priority=20,
        payload={
            "checklist": [
                "确认授权联系人",
                "人工创建或导入专属群",
                "绑定平台群主键与实际群证据",
                "核对企业成员与微信身份",
                "分配 Mock/生产设备能力",
                "完成发送隔离测试并人工激活",
            ],
            "direction": relationship.direction.value,
        },
    )
    db.add(task)
    add_outbox_event(
        db,
        context,
        merchant_org_id=relationship.merchant_org_id,
        event_type="relationship.created",
        aggregate_type="relationship",
        aggregate_id=relationship.id,
        aggregate_version=relationship.version,
        payload={
            "relationship_id": str(relationship.id),
            "partner_org_id": str(relationship.partner_org_id),
            "direction": relationship.direction.value,
        },
    )
    return task


def validate_org_admin(context: AuthContext) -> None:
    if not context.has_permission("org.manage"):
        from app.core.exceptions import forbidden

        raise forbidden("只有企业管理岗位可以执行此操作")


def validate_relationship_roles(db: Session, organization: Organization) -> None:
    # Partner organizations may have both relationship directions in future.
    del db, organization


def dashboard_counts(db: Session, context: AuthContext) -> dict[str, int]:
    from app.api.deps import authorized_relationships

    relationships = authorized_relationships(db, context)
    relationship_ids = [relationship.id for relationship in relationships]
    partner_ids = {relationship.partner_org_id for relationship in relationships}
    if context.organization.org_type != OrganizationType.MERCHANT:
        partner_ids = {context.organization.id}
    members = 0
    active_groups = 0
    open_tasks = 0
    if partner_ids:
        members = int(
            db.scalar(
                select(func.count(OrganizationMember.id)).where(
                    OrganizationMember.org_id.in_(partner_ids),
                    OrganizationMember.status == "ACTIVE",
                )
            )
            or 0
        )
    if relationship_ids:
        active_groups = int(
            db.scalar(
                select(func.count(WeChatGroup.id)).where(
                    WeChatGroup.relationship_id.in_(relationship_ids),
                    WeChatGroup.status == GroupStatus.ACTIVE,
                )
            )
            or 0
        )
        open_tasks = int(
            db.scalar(
                select(func.count(Task.id)).where(
                    Task.relationship_id.in_(relationship_ids),
                    Task.status.in_([TaskStatus.OPEN, TaskStatus.CLAIMED]),
                )
            )
            or 0
        )
    return {
        "relationships": len(relationships),
        "suppliers": sum(
            1 for item in relationships if item.direction == RelationshipDirection.SUPPLIER
        ),
        "customers": sum(
            1 for item in relationships if item.direction == RelationshipDirection.CUSTOMER
        ),
        "members": members,
        "active_groups": active_groups,
        "pending_groups": max(0, len(relationships) - active_groups),
        "open_tasks": open_tasks,
    }
