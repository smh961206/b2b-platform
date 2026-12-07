from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.deps import DatabaseSession, DeviceContext
from app.api.responses import envelope
from app.core.exceptions import APIError, conflict
from app.domain.enums import (
    AgentTaskStatus,
    DeviceStatus,
    GroupMemberStatus,
    GroupStatus,
)
from app.domain.wechat.models import (
    GroupMember,
    RobotGroupAssignment,
    WeChatGroup,
    WeChatMessage,
)
from app.domain.workflow.models import AgentTask, InboxEvent
from app.modules.wechat.schemas import HeartbeatRequest, InboundBatchRequest
from app.modules.wechat.service import get_or_create_identity

router = APIRouter(prefix="/agent", tags=["agent"])
PROTOCOL_VERSION = 1


@router.post("/heartbeat")
def heartbeat(
    payload: HeartbeatRequest,
    request: Request,
    device_context: DeviceContext,
    db: DatabaseSession,
) -> dict[str, object]:
    device, _ = device_context
    device.last_heartbeat_at = datetime.now(UTC)
    device.software_version = payload.software_version
    device.wechat_version = payload.wechat_version
    device.capabilities = payload.capabilities
    if device.status == DeviceStatus.OFFLINE:
        device.status = DeviceStatus.ACTIVE
    assigned_groups = list(
        db.scalars(
            select(WeChatGroup)
            .join(
                RobotGroupAssignment,
                RobotGroupAssignment.group_id == WeChatGroup.id,
            )
            .where(
                RobotGroupAssignment.device_id == device.id,
                RobotGroupAssignment.active.is_(True),
            )
        )
    )
    db.commit()
    return envelope(
        request,
        {
            "schema_version": PROTOCOL_VERSION,
            "server_time": datetime.now(UTC).isoformat(),
            "device_id": str(device.id),
            "assigned_groups": [
                {
                    "group_id": str(group.id),
                    "display_name": group.display_name,
                    "provider_group_ref": group.provider_group_ref,
                    "status": group.status.value,
                }
                for group in assigned_groups
                if group.status == GroupStatus.ACTIVE
            ],
            "real_side_effects_allowed": False,
        },
    )


@router.post("/messages/batch")
def ingest_messages(
    payload: InboundBatchRequest,
    request: Request,
    device_context: DeviceContext,
    db: DatabaseSession,
) -> dict[str, object]:
    device, _ = device_context
    accepted: list[str] = []
    duplicates: list[str] = []
    rejected: list[dict[str, str]] = []
    assigned_group_ids = set(
        db.scalars(
            select(RobotGroupAssignment.group_id).where(
                RobotGroupAssignment.device_id == device.id,
                RobotGroupAssignment.active.is_(True),
            )
        )
    )
    for event in payload.events:
        if event.group_id not in assigned_group_ids:
            rejected.append({"event_id": str(event.event_id), "code": "GROUP_NOT_ASSIGNED"})
            continue
        group = db.get(WeChatGroup, event.group_id)
        if group is None or group.status != GroupStatus.ACTIVE:
            rejected.append({"event_id": str(event.event_id), "code": "GROUP_NOT_ACTIVE"})
            continue
        duplicate = db.scalar(
            select(WeChatMessage.id).where(
                WeChatMessage.device_id == device.id,
                WeChatMessage.source_event_key == str(event.event_id),
            )
        )
        if duplicate:
            duplicates.append(str(event.event_id))
            continue
        inbox_duplicate = db.scalar(
            select(InboxEvent.id).where(
                InboxEvent.consumer == f"agent:{device.id}",
                InboxEvent.event_id == event.event_id,
            )
        )
        if inbox_duplicate:
            duplicates.append(str(event.event_id))
            continue
        identity = None
        if event.sender_ref:
            identity = get_or_create_identity(
                db,
                display_name=event.sender_display_name,
                stable_external_id=event.sender_ref,
            )
        message = WeChatMessage(
            group_id=group.id,
            device_id=device.id,
            source_event_key=str(event.event_id),
            provider_id=None,
            sender_identity_id=identity.id if identity else None,
            sender_display_name=event.sender_display_name,
            occurred_at=event.occurred_at,
            captured_at=event.captured_at,
            received_at=datetime.now(UTC),
            kind=event.kind,
            body=event.body,
            history_flag=event.history_flag,
        )
        db.add(message)
        if identity is not None:
            group_member = db.scalar(
                select(GroupMember).where(
                    GroupMember.group_id == group.id,
                    GroupMember.identity_id == identity.id,
                )
            )
            if group_member is None:
                db.add(
                    GroupMember(
                        group_id=group.id,
                        identity_id=identity.id,
                        status=GroupMemberStatus.OBSERVED,
                        joined_at=datetime.now(UTC),
                    )
                )
        db.add(
            InboxEvent(
                consumer=f"agent:{device.id}",
                event_id=event.event_id,
                event_type="wechat.message.received",
                result={"group_id": str(group.id)},
            )
        )
        accepted.append(str(event.event_id))
    device.last_heartbeat_at = datetime.now(UTC)
    db.commit()
    return envelope(
        request,
        {
            "accepted": accepted,
            "duplicates": duplicates,
            "rejected": rejected,
            "committed": True,
        },
    )


@router.post("/tasks/claim")
def claim_task(
    request: Request,
    device_context: DeviceContext,
    db: DatabaseSession,
) -> dict[str, object]:
    device, _ = device_context
    now = datetime.now(UTC)
    task = db.scalar(
        select(AgentTask)
        .join(
            RobotGroupAssignment,
            RobotGroupAssignment.group_id == AgentTask.group_id,
        )
        .where(
            AgentTask.device_id == device.id,
            AgentTask.status.in_([AgentTaskStatus.QUEUED, AgentTaskStatus.FAILED_RETRYABLE]),
            AgentTask.expires_at > now,
            RobotGroupAssignment.device_id == device.id,
            RobotGroupAssignment.active.is_(True),
        )
        .order_by(AgentTask.created_at.asc())
        .with_for_update(skip_locked=True)
    )
    if task is None:
        return envelope(request, None)
    task.status = AgentTaskStatus.LEASED
    task.lease_token = uuid4().hex + uuid4().hex
    task.lease_expires_at = now + timedelta(minutes=2)
    task.attempts += 1
    task.device_id = device.id
    db.commit()
    return envelope(
        request,
        {
            "task_id": str(task.id),
            "group_id": str(task.group_id),
            "kind": task.kind.value,
            "payload": task.payload,
            "expires_at": task.expires_at.isoformat(),
            "lease_token": task.lease_token,
        },
    )


@router.post("/tasks/{task_id}/result")
def report_task_result(
    task_id: UUID,
    payload: dict[str, object],
    request: Request,
    device_context: DeviceContext,
    db: DatabaseSession,
) -> dict[str, object]:
    device, _ = device_context
    task = db.get(AgentTask, task_id)
    if task is None or task.device_id != device.id:
        raise APIError(404, "NOT_FOUND", "任务不存在")
    if payload.get("lease_token") != task.lease_token:
        raise conflict("任务租约不匹配")
    target_status = str(payload.get("status", ""))
    allowed = {
        AgentTaskStatus.SENDING,
        AgentTaskStatus.SENT_VERIFIED,
        AgentTaskStatus.FAILED_RETRYABLE,
        AgentTaskStatus.UNKNOWN,
    }
    try:
        new_status = AgentTaskStatus(target_status)
    except ValueError:
        raise APIError(422, "INVALID_STATUS", "任务结果状态无效") from None
    if new_status not in allowed:
        raise APIError(422, "INVALID_STATUS", "设备不能设置该任务状态")
    if new_status == AgentTaskStatus.UNKNOWN:
        task.status = AgentTaskStatus.UNKNOWN
        task.last_error = str(payload.get("error_code") or "UNKNOWN_EXTERNAL_RESULT")
        task.lease_token = None
        task.result_evidence = payload.get("evidence") if isinstance(payload, dict) else {}
    else:
        task.status = new_status
        if new_status == AgentTaskStatus.SENT_VERIFIED:
            task.lease_token = None
            task.lease_expires_at = None
            task.result_evidence = payload.get("evidence") if isinstance(payload, dict) else {}
    db.commit()
    return envelope(
        request,
        {
            "task_id": str(task.id),
            "status": task.status.value,
            "retry_safe": task.status != AgentTaskStatus.UNKNOWN,
        },
    )
