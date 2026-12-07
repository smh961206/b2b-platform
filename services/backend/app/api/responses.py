from typing import Any

from fastapi import Request


def envelope(request: Request, data: Any) -> dict[str, Any]:
    return {
        "request_id": getattr(request.state, "request_id", None),
        "data": data,
    }
