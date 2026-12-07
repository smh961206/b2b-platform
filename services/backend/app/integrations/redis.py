from typing import Any

from redis import Redis

from app.core.config import get_settings


def redis_client() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def redis_health() -> dict[str, Any]:
    client = redis_client()
    try:
        return {"reachable": bool(client.ping())}
    except Exception as exc:
        return {"reachable": False, "error": type(exc).__name__}
