from typing import Any


class APIError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def not_found(resource: str = "资源") -> APIError:
    """Return 404 for both absent and unauthorized resources to avoid ID probing."""
    return APIError(404, "NOT_FOUND", f"{resource}不存在")


def forbidden(message: str = "无权执行此操作") -> APIError:
    return APIError(403, "PERMISSION_DENIED", message)


def conflict(message: str, details: Any = None) -> APIError:
    return APIError(409, "CONFLICT", message, details)
