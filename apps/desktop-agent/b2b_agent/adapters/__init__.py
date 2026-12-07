from .base import AdapterHealth, IncomingMessage, OutgoingResult, VisibleGroup
from .mock import MockWeChatAdapter
from .wxautox4 import WxautoX4Adapter

__all__ = [
    "AdapterHealth",
    "IncomingMessage",
    "MockWeChatAdapter",
    "OutgoingResult",
    "VisibleGroup",
    "WxautoX4Adapter",
]
