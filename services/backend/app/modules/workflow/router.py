from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.deps import CurrentContext, DatabaseSession, authorized_relationships
from app.api.responses import envelope
from app.core.exceptions import forbidden
from app.domain.workflow.models import AuditLog, OutboxEvent, Task

router = APIRouter(prefix="/operations", tags=["operations"])


@router.get("/tasks")
def list_tasks(request: Request, context: CurrentContext, db: DatabaseSession) -> dict[str, object]:
    relationship_ids = [relationship.id for relationship in authorized_relationships(db, context)]
    tasks = (
        list(
            db.scalars(
                select(Task)
                .where(Task.relationship_id.in_(relationship_ids))
                .order_by(Task.priority.asc(), Task.created_at.asc())
                .limit(200)
            )
        )
        if relationship_ids
        else []
    )
    return envelope(
        request,
        [
            {
                "id": str(task.id),
                "type": task.type,
                "status": task.status.value,
                "priority": task.priority,
                "relationship_id": str(task.relationship_id) if task.relationship_id else None,
                "subject_type": task.subject_type,
                "subject_id": task.subject_id,
                "payload": task.payload,
                "created_at": task.created_at.isoformat(),
            }
            for task in tasks
        ],
    )


@router.get("/audit")
def list_audit(request: Request, context: CurrentContext, db: DatabaseSession) -> dict[str, object]:
    if not context.has_permission("audit.read"):
        raise forbidden("当前岗位无权查看审计")
    records = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.merchant_org_id == context.organization.id)
            .order_by(AuditLog.occurred_at.desc())
            .limit(200)
        )
    )
    return envelope(
        request,
        [
            {
                "id": str(record.id),
                "actor_type": record.actor_type.value,
                "actor_member_id": str(record.actor_member_id) if record.actor_member_id else None,
                "action": record.action,
                "subject_type": record.subject_type,
                "subject_id": record.subject_id,
                "after": record.after_redacted,
                "reason": record.reason,
                "trace_id": record.trace_id,
                "occurred_at": record.occurred_at.isoformat(),
            }
            for record in records
        ],
    )


@router.get("/outbox")
def list_outbox(
    request: Request, context: CurrentContext, db: DatabaseSession
) -> dict[str, object]:
    if not context.has_permission("audit.read"):
        raise forbidden("当前岗位无权查看事件队列")
    records = list(
        db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.merchant_org_id == context.organization.id)
            .order_by(OutboxEvent.created_at.desc())
            .limit(200)
        )
    )
    return envelope(
        request,
        [
            {
                "event_id": str(record.event_id),
                "event_type": record.event_type,
                "aggregate_type": record.aggregate_type,
                "aggregate_id": record.aggregate_id,
                "status": record.status.value,
                "attempts": record.attempts,
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ],
    )
