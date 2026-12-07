from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Header, Request
from sqlalchemy import select

from app.api.deps import (
    CurrentContext,
    DatabaseSession,
    authorized_relationships,
    get_authorized_relationship,
)
from app.api.responses import envelope
from app.core.exceptions import APIError, conflict, not_found
from app.domain.enums import (
    MemberStatus,
    OrganizationStatus,
    OrganizationType,
    RelationshipDirection,
    RelationshipStatus,
    StaffAssignmentStatus,
)
from app.domain.iam.models import OrganizationMember
from app.domain.organizations.models import (
    BusinessRelationship,
    Organization,
    StaffAssignment,
)
from app.modules.organizations.schemas import (
    PartnerRelationshipCreate,
    RelationshipCreate,
    StaffAssignmentCreate,
    UnlinkedOrganizationArchive,
)
from app.modules.organizations.service import (
    create_group_provisioning_task,
    dashboard_counts,
    generate_relationship_code,
    relationship_projection,
    validate_org_admin,
)
from app.services.audit import add_user_audit
from app.services.commands import run_idempotent_command
from app.services.events import add_outbox_event

router = APIRouter(tags=["organizations"])


@router.get("/dashboard")
def dashboard(request: Request, context: CurrentContext, db: DatabaseSession) -> dict[str, object]:
    return envelope(request, dashboard_counts(db, context))


@router.get("/organizations")
def list_organizations(
    request: Request, context: CurrentContext, db: DatabaseSession
) -> dict[str, object]:
    relationships = authorized_relationships(db, context)
    bound_partner_ids = {relationship.partner_org_id for relationship in relationships}
    relationship_by_partner = {
        relationship.partner_org_id: relationship for relationship in relationships
    }
    data: list[dict[str, object]] = [
        {
            "id": str(context.organization.id),
            "name": context.organization.name,
            "legal_name": context.organization.legal_name,
            "org_type": context.organization.org_type.value,
            "status": context.organization.status.value,
            "is_self": True,
            "is_relation_bound": False,
            "relationship_direction": None,
            "relationship_code": None,
        }
    ]

    if context.organization.org_type == OrganizationType.MERCHANT and context.has_permission(
        "relationship.manage"
    ):
        partner_organizations = list(
            db.scalars(
                select(Organization)
                .where(
                    Organization.org_type == OrganizationType.PARTNER,
                    Organization.status == "ACTIVE",
                )
                .order_by(Organization.name.asc())
            )
        )
    else:
        partner_organizations = [
            partner
            for partner_id in bound_partner_ids
            if (partner := db.get(Organization, partner_id)) is not None
        ]
        partner_organizations.sort(key=lambda organization: organization.name)

    for partner in partner_organizations:
        data.append(
            {
                "id": str(partner.id),
                "name": partner.name,
                "legal_name": partner.legal_name,
                "org_type": partner.org_type.value,
                "status": partner.status.value,
                "is_self": False,
                "is_relation_bound": partner.id in bound_partner_ids,
                "relationship_direction": (
                    relationship_by_partner[partner.id].direction.value
                    if partner.id in relationship_by_partner
                    else None
                ),
                "relationship_code": (
                    relationship_by_partner[partner.id].code
                    if partner.id in relationship_by_partner
                    else None
                ),
            }
        )
    return envelope(request, data)


@router.post("/organizations/{organization_id}/archive-unlinked")
def archive_unlinked_organization(
    organization_id: UUID,
    payload: UnlinkedOrganizationArchive,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    validate_org_admin(context)
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise APIError(403, "PERMISSION_DENIED", "外部企业不能清理企业档案")

    def operation() -> dict[str, object]:
        organization = db.get(Organization, organization_id)
        if (
            organization is None
            or organization.org_type != OrganizationType.PARTNER
            or organization.status != OrganizationStatus.ACTIVE
        ):
            raise not_found("待处理企业档案")
        relationship = db.scalar(
            select(BusinessRelationship.id).where(
                BusinessRelationship.partner_org_id == organization.id,
                BusinessRelationship.status != RelationshipStatus.ARCHIVED,
            )
        )
        if relationship is not None:
            raise conflict("该企业已有合作关系，不能作为未关联档案归档")
        active_member = db.scalar(
            select(OrganizationMember.id).where(
                OrganizationMember.org_id == organization.id,
                OrganizationMember.status == MemberStatus.ACTIVE,
            )
        )
        if active_member is not None:
            raise conflict("该企业仍有有效成员，请先处理成员或保留档案")

        before_status = organization.status.value
        organization.status = OrganizationStatus.ARCHIVED
        organization.version += 1
        add_user_audit(
            db,
            context,
            action="organization.unlinked_archived",
            subject_type="organization",
            subject_id=str(organization.id),
            before={"status": before_status},
            after={"status": organization.status.value},
            reason=payload.reason,
        )
        add_outbox_event(
            db,
            context,
            merchant_org_id=context.organization.id,
            event_type="organization.unlinked_archived",
            aggregate_type="organization",
            aggregate_id=organization.id,
            aggregate_version=organization.version,
            payload={
                "organization_id": str(organization.id),
                "reason": payload.reason,
            },
        )
        db.flush()
        return {
            "organization_id": str(organization.id),
            "status": organization.status.value,
        }

    data = run_idempotent_command(
        db,
        context,
        command="organization.archive_unlinked",
        idempotency_key=idempotency_key,
        payload={
            "organization_id": str(organization_id),
            "reason": payload.reason,
        },
        operation=operation,
    )
    return envelope(request, data)


@router.post("/partner-relationships")
def create_partner_relationship(
    payload: PartnerRelationshipCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    validate_org_admin(context)
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise APIError(403, "PERMISSION_DENIED", "外部企业不能创建合作关系")
    try:
        direction = RelationshipDirection(payload.direction)
    except ValueError:
        raise APIError(422, "INVALID_DIRECTION", "合作方向必须是 SUPPLIER 或 CUSTOMER") from None

    def operation() -> dict[str, object]:
        duplicate_organization = db.scalar(
            select(Organization).where(
                Organization.name == payload.name.strip(),
                Organization.org_type == OrganizationType.PARTNER,
            )
        )
        if duplicate_organization:
            raise conflict("同名合作企业已存在；一个企业只能绑定一种合作身份")

        partner = Organization(
            name=payload.name.strip(),
            legal_name=payload.legal_name.strip(),
            registration_ref=payload.registration_ref,
            org_type=OrganizationType.PARTNER,
        )
        db.add(partner)
        db.flush()

        relationship = BusinessRelationship(
            merchant_org_id=context.organization.id,
            partner_org_id=partner.id,
            direction=direction,
            status=RelationshipStatus.ACTIVE,
            code=generate_relationship_code(direction),
        )
        db.add(relationship)
        db.flush()
        task = create_group_provisioning_task(db, context, relationship=relationship)
        add_user_audit(
            db,
            context,
            action="partner_relationship.created",
            subject_type="relationship",
            subject_id=str(relationship.id),
            after={
                "partner_org_id": str(partner.id),
                "partner_name": partner.name,
                "partner_legal_name": partner.legal_name,
                "direction": direction.value,
                "relationship_code": relationship.code,
                "provisioning_task_id": str(task.id),
            },
        )
        db.flush()
        return relationship_projection(db, relationship)

    data = run_idempotent_command(
        db,
        context,
        command="partner_relationship.create",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )
    return envelope(request, data)


@router.get("/relationships")
def list_relationships(
    request: Request, context: CurrentContext, db: DatabaseSession
) -> dict[str, object]:
    relationships = authorized_relationships(db, context)
    return envelope(request, [relationship_projection(db, item) for item in relationships])


@router.post("/relationships")
def create_relationship(
    payload: RelationshipCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    validate_org_admin(context)
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise APIError(403, "PERMISSION_DENIED", "外部企业不能创建合作关系")
    try:
        direction = RelationshipDirection(payload.direction)
    except ValueError:
        raise APIError(422, "INVALID_DIRECTION", "供货方向必须是 SUPPLIER 或 CUSTOMER") from None

    def operation() -> dict[str, object]:
        partner = db.get(Organization, payload.partner_org_id)
        if partner is None or partner.status != "ACTIVE":
            raise not_found("合作企业")
        if partner.org_type != OrganizationType.PARTNER:
            raise APIError(422, "INVALID_PARTNER", "合作方必须是外部企业")
        existing = db.scalar(
            select(BusinessRelationship).where(
                BusinessRelationship.merchant_org_id == context.organization.id,
                BusinessRelationship.partner_org_id == partner.id,
                BusinessRelationship.status != RelationshipStatus.ARCHIVED,
            )
        )
        if existing:
            raise conflict("该企业已绑定合作身份，不能重复建立关系")
        relationship = BusinessRelationship(
            merchant_org_id=context.organization.id,
            partner_org_id=partner.id,
            direction=direction,
            status=RelationshipStatus.ACTIVE,
            code=generate_relationship_code(direction),
        )
        db.add(relationship)
        db.flush()
        task = create_group_provisioning_task(db, context, relationship=relationship)
        add_user_audit(
            db,
            context,
            action="relationship.created",
            subject_type="relationship",
            subject_id=str(relationship.id),
            after={
                "partner_org_id": str(partner.id),
                "direction": direction.value,
                "provisioning_task_id": str(task.id),
            },
        )
        db.flush()
        return relationship_projection(db, relationship)

    data = run_idempotent_command(
        db,
        context,
        command="relationship.create",
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        operation=operation,
    )
    return envelope(request, data)


@router.post("/relationships/{relationship_id}/assignments")
def assign_staff(
    relationship_id: UUID,
    payload: StaffAssignmentCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    if not context.has_permission("relationship.manage"):
        raise APIError(403, "PERMISSION_DENIED", "无权分配业务人员")
    relationship = get_authorized_relationship(db, context, relationship_id)

    def operation() -> dict[str, object]:
        member = db.get(OrganizationMember, payload.internal_member_id)
        if member is None or member.org_id != relationship.merchant_org_id:
            raise not_found("内部成员")
        if member.status != "ACTIVE":
            raise conflict("只能分配有效内部成员")
        existing = db.scalar(
            select(StaffAssignment).where(
                StaffAssignment.relationship_id == relationship.id,
                StaffAssignment.internal_member_id == member.id,
                StaffAssignment.duty == payload.duty,
                StaffAssignment.status == StaffAssignmentStatus.ACTIVE,
            )
        )
        if existing:
            return {
                "id": str(existing.id),
                "relationship_id": str(existing.relationship_id),
                "member_id": str(existing.internal_member_id),
                "duty": existing.duty,
            }
        assignment = StaffAssignment(
            relationship_id=relationship.id,
            internal_member_id=member.id,
            duty=payload.duty,
            primary_flag=payload.primary,
            status=StaffAssignmentStatus.ACTIVE,
            effective_from=datetime.now(UTC),
        )
        db.add(assignment)
        add_user_audit(
            db,
            context,
            action="relationship.staff_assigned",
            subject_type="relationship",
            subject_id=str(relationship.id),
            after={
                "member_id": str(member.id),
                "duty": payload.duty,
                "primary": payload.primary,
            },
        )
        db.flush()
        return {
            "id": str(assignment.id),
            "relationship_id": str(assignment.relationship_id),
            "member_id": str(assignment.internal_member_id),
            "duty": assignment.duty,
        }

    data = run_idempotent_command(
        db,
        context,
        command="relationship.assign_staff",
        idempotency_key=idempotency_key,
        payload={"relationship_id": str(relationship_id), **payload.model_dump(mode="json")},
        operation=operation,
    )
    return envelope(request, data)
