from uuid import UUID

from sqlalchemy.orm import Session

from app.api.deps import AuthContext
from app.domain.enums import AuditActorType
from app.domain.workflow.models import AuditLog


def add_user_audit(
    db: Session,
    context: AuthContext,
    *,
    action: str,
    subject_type: str,
    subject_id: str,
    merchant_org_id: UUID | None = None,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
    reason: str | None = None,
) -> AuditLog:
    merchant_id = merchant_org_id or context.organization.id
    record = AuditLog(
        merchant_org_id=merchant_id,
        actor_type=AuditActorType.USER,
        actor_user_id=context.user.id,
        actor_member_id=context.membership.id,
        scope={
            "organization_id": str(context.organization.id),
            "roles": sorted(context.role_codes),
        },
        action=action,
        subject_type=subject_type,
        subject_id=subject_id,
        before_redacted=before,
        after_redacted=after,
        reason=reason,
        trace_id=context.request_id,
    )
    db.add(record)
    return record
