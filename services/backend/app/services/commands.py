import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import AuthContext
from app.core.exceptions import APIError
from app.domain.workflow.models import IdempotencyRecord


def _canonical_hash(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_idempotent_command[T](
    db: Session,
    context: AuthContext,
    *,
    command: str,
    idempotency_key: str,
    payload: Any,
    operation: Callable[[], T],
) -> T:
    if not idempotency_key or len(idempotency_key) < 8 or len(idempotency_key) > 120:
        raise APIError(422, "INVALID_IDEMPOTENCY_KEY", "Idempotency-Key 长度必须为 8–120")

    request_hash = _canonical_hash(payload)
    existing = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.actor_user_id == context.user.id,
            IdempotencyRecord.command == command,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        if existing.request_hash != request_hash:
            raise APIError(
                409,
                "IDEMPOTENCY_CONFLICT",
                "同一幂等键已用于不同请求参数",
            )
        if existing.completed_at is None or existing.response_body is None:
            raise APIError(409, "COMMAND_IN_PROGRESS", "相同命令正在处理中")
        return existing.response_body  # type: ignore[return-value]

    record = IdempotencyRecord(
        actor_user_id=context.user.id,
        command=command,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    db.add(record)
    try:
        db.flush()
        result = operation()
        if hasattr(result, "model_dump"):
            response_body = result.model_dump(mode="json")  # type: ignore[union-attr]
        elif isinstance(result, dict):
            response_body = json.loads(json.dumps(result, ensure_ascii=False, default=str))
        else:
            response_body = {"result": str(result)}
        record.status_code = 200
        record.response_body = response_body
        record.completed_at = datetime.now(UTC)
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        raise APIError(409, "CONCURRENT_CONFLICT", "命令发生并发冲突，请重试") from exc
    except Exception:
        db.rollback()
        raise
