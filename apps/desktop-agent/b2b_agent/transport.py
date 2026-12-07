from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class AgentTask:
    task_id: str
    group_id: str
    kind: str
    payload: dict[str, Any]
    expires_at: str
    lease_token: str


class AgentClient:
    def __init__(
        self,
        base_url: str,
        device_key: str,
        *,
        client: httpx.Client | None = None,
        timeout_seconds: float = 20,
    ) -> None:
        self._client = client or httpx.Client(
            base_url=base_url,
            timeout=timeout_seconds,
            headers={"X-Device-Key": device_key},
        )
        if client is not None:
            self._client.headers["X-Device-Key"] = device_key

    def _data(self, response: httpx.Response) -> Any:
        response.raise_for_status()
        return response.json()["data"]

    def heartbeat(
        self,
        *,
        software_version: str,
        capabilities: dict[str, object],
        wechat_version: str | None = None,
    ) -> dict[str, Any]:
        return self._data(
            self._client.post(
                "/api/v1/agent/heartbeat",
                json={
                    "software_version": software_version,
                    "wechat_version": wechat_version,
                    "capabilities": capabilities,
                },
            )
        )

    def sync_messages(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        return self._data(
            self._client.post(
                "/api/v1/agent/messages/batch",
                json={"schema_version": 1, "events": events},
            )
        )

    def claim_task(self) -> AgentTask | None:
        data = self._data(self._client.post("/api/v1/agent/tasks/claim"))
        if data is None:
            return None
        return AgentTask(**data)

    def report_result(
        self,
        task: AgentTask,
        *,
        status: str,
        evidence: dict[str, Any],
        error_code: str | None = None,
    ) -> dict[str, Any]:
        return self._data(
            self._client.post(
                f"/api/v1/agent/tasks/{task.task_id}/result",
                json={
                    "lease_token": task.lease_token,
                    "status": status,
                    "evidence": evidence,
                    "error_code": error_code,
                },
            )
        )
