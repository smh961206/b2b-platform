from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class WeChatGroupCreate(BaseModel):
    relationship_id: UUID
    display_name: str = Field(min_length=2, max_length=160)
    provider_group_ref: str | None = Field(default=None, max_length=200)


class GroupEvidenceUpdate(BaseModel):
    provider_group_ref: str = Field(min_length=1, max_length=200)
    display_name: str | None = Field(default=None, max_length=160)
    expected_version: int = Field(ge=1)


class GroupMemberAdd(BaseModel):
    identity_id: UUID
    member_id: UUID


class BindingChallengeRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)
    stable_external_id: str | None = Field(default=None, max_length=160)
    member_id: UUID | None = None


class BindingChallengeResponse(BaseModel):
    binding_id: UUID
    challenge_code: str
    expires_at: datetime
    warning: str


class BindingVerifyRequest(BaseModel):
    challenge_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    software_version: str = Field(min_length=1, max_length=40)
    wechat_version: str | None = Field(default=None, max_length=40)
    capabilities: dict[str, object] = Field(default_factory=dict)
    group_id: UUID | None = None


class HeartbeatRequest(BaseModel):
    software_version: str = Field(min_length=1, max_length=40)
    wechat_version: str | None = Field(default=None, max_length=40)
    capabilities: dict[str, object] = Field(default_factory=dict)


class InboundEvent(BaseModel):
    event_id: UUID
    local_seq: int = Field(ge=1)
    group_id: UUID
    sender_ref: str | None = Field(default=None, max_length=160)
    sender_display_name: str = Field(min_length=1, max_length=120)
    occurred_at: datetime
    captured_at: datetime
    kind: str = Field(min_length=1, max_length=40)
    body: str | None = Field(default=None, max_length=20000)
    history_flag: bool = False


class InboundBatchRequest(BaseModel):
    schema_version: int = Field(ge=1, le=1)
    events: list[InboundEvent] = Field(min_length=1, max_length=100)


class AgentResultRequest(BaseModel):
    lease_token: str = Field(min_length=16, max_length=128)
    status: str
    evidence: dict[str, object] = Field(default_factory=dict)
    error_code: str | None = Field(default=None, max_length=100)


class SendTaskCreate(BaseModel):
    kind: str = "SEND_TEXT"
    text: str | None = Field(default=None, max_length=10000)
    blob_ref: str | None = Field(default=None, max_length=500)
    expires_in_minutes: int = Field(default=10, ge=1, le=120)

    @field_validator("kind")
    @classmethod
    def validate_kind(cls, value: str) -> str:
        if value not in {"SEND_TEXT", "SEND_FILE"}:
            raise ValueError("不支持的发送任务类型")
        return value
