from dataclasses import dataclass
from enum import StrEnum


class CapabilityName(StrEnum):
    LIST_GROUPS = "list_visible_groups"
    RESOLVE_GROUP = "resolve_group"
    LISTEN = "listen"
    READ_RECENT = "read_recent"
    HISTORY = "read_history"
    SEND_TEXT = "send_text"
    SEND_FILE = "send_file"
    MENTION = "mention"
    CREATE_GROUP = "create_group"
    INVITE_MEMBERS = "invite_members"
    LIST_MEMBERS = "list_members"
    DOWNLOAD_ATTACHMENT = "download_attachment"


@dataclass(frozen=True)
class CapabilityEvidence:
    documented: bool = False
    user_reported: bool = False
    tested: bool = False
    enabled: bool = False

    @property
    def safe_to_use(self) -> bool:
        return self.tested and self.enabled


@dataclass(frozen=True)
class CapabilityMatrix:
    values: dict[CapabilityName, CapabilityEvidence]

    @classmethod
    def mock_all_enabled(cls) -> "CapabilityMatrix":
        return cls(
            values={
                name: CapabilityEvidence(
                    documented=True,
                    user_reported=True,
                    tested=True,
                    enabled=True,
                )
                for name in CapabilityName
            }
        )

    @classmethod
    def wxautox4_pending_verification(cls) -> "CapabilityMatrix":
        documented = {
            CapabilityName.LIST_GROUPS,
            CapabilityName.RESOLVE_GROUP,
            CapabilityName.LISTEN,
            CapabilityName.READ_RECENT,
            CapabilityName.HISTORY,
            CapabilityName.SEND_TEXT,
            CapabilityName.SEND_FILE,
            CapabilityName.MENTION,
            CapabilityName.CREATE_GROUP,
            CapabilityName.INVITE_MEMBERS,
            CapabilityName.DOWNLOAD_ATTACHMENT,
        }
        return cls(
            values={
                name: CapabilityEvidence(
                    documented=name in documented,
                    user_reported=name in documented,
                    tested=False,
                    enabled=False,
                )
                for name in CapabilityName
            }
        )

    def require(self, name: CapabilityName) -> CapabilityEvidence:
        evidence = self.values.get(name, CapabilityEvidence())
        if not evidence.safe_to_use:
            raise PermissionError(f"能力 {name.value} 尚未完成启用门禁")
        return evidence
