from uuid import UUID

from sqlalchemy.orm import Session

from app.api.deps import AuthContext
from app.domain.workflow.models import OutboxEvent


def add_outbox_event(
    db: Session,
    context: AuthContext,
    *,
    merchant_org_id: UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID | str,
    aggregate_version: int,
    payload: dict[str, object],
) -> OutboxEvent:
    event = OutboxEvent(
        schema_version=1,
        event_type=event_type,
        merchant_org_id=merchant_org_id,
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        aggregate_version=aggregate_version,
        trace_id=context.request_id,
        correlation_id=context.request_id,
        actor_ref=str(context.user.id),
        payload=payload,
    )
    db.add(event)
    return event
