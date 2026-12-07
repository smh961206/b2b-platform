from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from b2b_agent.capabilities import CapabilityMatrix


@dataclass(frozen=True)
class VisibleGroup:
    group_id: str
    display_name: str
    member_count: int | None = None
    stable_external_id: str | None = None


@dataclass(frozen=True)
class IncomingMessage:
    event_id: str
    local_seq: int
    group_id: str
    sender_ref: str | None
    sender_display_name: str
    occurred_at: datetime
    captured_at: datetime
    kind: str
    body: str | None
    history_flag: bool = False


@dataclass(frozen=True)
class OutgoingResult:
    verified: bool
    result_code: str
    evidence: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class AdapterHealth:
    online: bool
    adapter: str
    version: str
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    detail: str = ""


class WeChatAdapter(Protocol):
    capabilities: CapabilityMatrix
    version: str

    def list_visible_groups(self) -> list[VisibleGroup]: ...

    def resolve_group(self, group_id: str) -> VisibleGroup: ...

    def send_text(self, group_id: str, text: str) -> OutgoingResult: ...

    def health(self) -> AdapterHealth: ...
