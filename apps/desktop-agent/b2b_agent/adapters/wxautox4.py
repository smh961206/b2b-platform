import importlib
import os
from typing import Any

from b2b_agent.adapters.base import (
    AdapterHealth,
    OutgoingResult,
    VisibleGroup,
)
from b2b_agent.capabilities import CapabilityMatrix, CapabilityName


class AdapterSafetyError(RuntimeError):
    pass


class WxautoX4Adapter:
    """Capability-gated wxautox4 Plus adapter.

    The SDK is loaded lazily on Windows. This repository does not ship or activate
    a commercial wxautox4 installation, and unverified operations are disabled.
    """

    def __init__(self, *, explicitly_enabled: bool = False) -> None:
        self.version = "wxautox4-plus-unverified"
        self.capabilities = CapabilityMatrix.wxautox4_pending_verification()
        self._enabled = explicitly_enabled and os.getenv("WXAUTO_ENABLED") == "true"
        self._sdk: Any = None

    def _require_enabled(self) -> None:
        if not self._enabled:
            raise AdapterSafetyError("wxautox4 Plus 未启用；必须先归档兼容版本、商业授权和实测证据")

    def _load_sdk(self) -> Any:
        self._require_enabled()
        if self._sdk is None:
            try:
                self._sdk = importlib.import_module("wxautox4")
            except ImportError as exc:
                raise AdapterSafetyError("wxautox4 包未安装或当前不是 Windows 环境") from exc
        return self._sdk

    def list_visible_groups(self) -> list[VisibleGroup]:
        self._require_enabled()
        self.capabilities.require(CapabilityName.LIST_GROUPS)
        self._load_sdk()
        raise AdapterSafetyError("等待真实设备契约测试后实现")

    def resolve_group(self, group_id: str) -> VisibleGroup:
        del group_id
        self._require_enabled()
        self.capabilities.require(CapabilityName.RESOLVE_GROUP)
        self._load_sdk()
        raise AdapterSafetyError("等待真实设备契约测试后实现")

    def send_text(self, group_id: str, text: str) -> OutgoingResult:
        del group_id, text
        self._require_enabled()
        self.capabilities.require(CapabilityName.SEND_TEXT)
        self._load_sdk()
        raise AdapterSafetyError("真实发送需单独启用并通过目标群二次核验")

    def health(self) -> AdapterHealth:
        return AdapterHealth(
            online=self._enabled,
            adapter="wxautox4",
            version=self.version,
            detail="仅在 Windows 交互桌面可用；当前能力默认关闭",
        )
