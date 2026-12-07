import hashlib
from datetime import UTC, datetime

from b2b_agent.adapters.base import (
    AdapterHealth,
    OutgoingResult,
    VisibleGroup,
)
from b2b_agent.capabilities import CapabilityMatrix


class MockWeChatAdapter:
    """Deterministic adapter with no network or real WeChat side effects."""

    version = "mock-1"

    def __init__(self, groups: list[VisibleGroup] | None = None) -> None:
        self._groups = {
            group.group_id: group
            for group in groups
            or [
                VisibleGroup(
                    group_id="mock-group-supplier-demo",
                    display_name="合成上游群",
                    member_count=4,
                    stable_external_id="mock-group-supplier-demo",
                ),
                VisibleGroup(
                    group_id="mock-group-customer-demo",
                    display_name="合成下游群",
                    member_count=4,
                    stable_external_id="mock-group-customer-demo",
                ),
            ]
        }
        self.sent: list[dict[str, object]] = []
        self.capabilities = CapabilityMatrix.mock_all_enabled()

    def list_visible_groups(self) -> list[VisibleGroup]:
        return list(self._groups.values())

    def resolve_group(self, group_id: str) -> VisibleGroup:
        try:
            return self._groups[group_id]
        except KeyError as exc:
            raise LookupError("合成群不存在") from exc

    def send_text(self, group_id: str, text: str) -> OutgoingResult:
        self.capabilities.require(
            __import__(
                "b2b_agent.capabilities", fromlist=["CapabilityName"]
            ).CapabilityName.SEND_TEXT
        )
        group = self.resolve_group(group_id)
        evidence_id = hashlib.sha256(
            f"{group.group_id}:{text}:{datetime.now(UTC).isoformat()}".encode()
        ).hexdigest()[:16]
        self.sent.append(
            {
                "group_id": group.group_id,
                "text": text,
                "evidence_id": evidence_id,
            }
        )
        return OutgoingResult(
            verified=True,
            result_code="MOCK_SENT_VERIFIED",
            evidence={"mock_evidence_id": evidence_id},
        )

    def health(self) -> AdapterHealth:
        return AdapterHealth(
            online=True,
            adapter="mock",
            version=self.version,
            detail="本地模拟，不连接微信",
        )
