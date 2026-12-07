import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.domain.enums import OutboxStatus
from app.domain.workflow.models import InboxEvent, OutboxEvent, Task
from app.integrations.rabbitmq import EventTransport, InProcessTransport

logger = logging.getLogger("b2b.outbox")


def _apply_event(db: Session, event: OutboxEvent) -> None:
    if event.event_type == "relationship.created":
        relationship_id = str(event.payload.get("relationship_id", ""))
        existing = db.scalar(
            select(Task.id).where(
                Task.relationship_id == UUID(event.aggregate_id),
                Task.type == "GROUP_PROVISION",
            )
        )
        if not existing and relationship_id:
            logger.warning("relationship %s has no provisioning task", relationship_id)
    # Business handlers must call domain services and remain idempotent.


def dispatch_outbox_batch(
    db: Session,
    *,
    consumer: str = "p1-dispatcher",
    limit: int = 50,
    transport: EventTransport | None = None,
) -> int:
    now = datetime.now(UTC)
    publisher = transport or InProcessTransport(delivered=[])
    events = list(
        db.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.status.in_([OutboxStatus.PENDING, OutboxStatus.FAILED]),
                or_(
                    OutboxEvent.next_attempt_at.is_(None),
                    OutboxEvent.next_attempt_at <= now,
                ),
            )
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    processed = 0
    for event in events:
        try:
            event.status = OutboxStatus.PROCESSING
            event.attempts += 1
            envelope = {
                "event_id": str(event.event_id),
                "schema_version": event.schema_version,
                "event_type": event.event_type,
                "merchant_org_id": str(event.merchant_org_id),
                "aggregate_type": event.aggregate_type,
                "aggregate_id": event.aggregate_id,
                "aggregate_version": event.aggregate_version,
                "trace_id": event.trace_id,
                "payload": event.payload,
            }
            publisher.publish(envelope)
            inbox = db.scalar(
                select(InboxEvent).where(
                    InboxEvent.consumer == consumer,
                    InboxEvent.event_id == event.event_id,
                )
            )
            if inbox is None:
                inbox = InboxEvent(
                    consumer=consumer,
                    event_id=event.event_id,
                    event_type=event.event_type,
                )
                db.add(inbox)
                _apply_event(db, event)
            event.status = OutboxStatus.PUBLISHED
            event.published_at = now
            event.last_error = None
            processed += 1
        except Exception as exc:
            event.status = OutboxStatus.FAILED
            event.last_error = f"{type(exc).__name__}: {str(exc)[:500]}"
            event.next_attempt_at = now + timedelta(seconds=min(300, 2**event.attempts))
            logger.exception("outbox event %s failed", event.event_id)
    db.commit()
    return processed
