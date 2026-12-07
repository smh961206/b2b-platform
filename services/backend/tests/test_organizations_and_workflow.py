from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.domain.enums import GroupStatus
from app.domain.wechat.models import WeChatGroup
from app.services.event_worker import dispatch_outbox_batch
from tests.conftest import API


def test_idempotent_organization_and_dual_role_relationships(
    client: TestClient, login_headers
) -> None:
    headers = login_headers()
    suffix = uuid4().hex[:8]
    organization_body = {
        "name": f"双角色合成企业-{suffix}",
        "legal_name": f"双角色合成企业（{suffix}）有限公司",
    }
    idempotency_key = f"create-org-{suffix}"

    first = client.post(
        f"{API}/organizations",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json=organization_body,
    )
    assert first.status_code == 200, first.text
    second = client.post(
        f"{API}/organizations",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json=organization_body,
    )
    assert second.status_code == 200
    assert second.json()["data"]["id"] == first.json()["data"]["id"]

    organizations_before_relationship = client.get(f"{API}/organizations", headers=headers).json()[
        "data"
    ]
    created_organization = next(
        item
        for item in organizations_before_relationship
        if item["id"] == first.json()["data"]["id"]
    )
    assert created_organization["is_relation_bound"] is False

    conflict = client.post(
        f"{API}/organizations",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json={
            "name": f"不同参数-{suffix}",
            "legal_name": f"不同参数（{suffix}）有限公司",
        },
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    partner_id = first.json()["data"]["id"]
    created_relationships: list[str] = []
    for direction in ("SUPPLIER", "CUSTOMER"):
        response = client.post(
            f"{API}/relationships",
            headers={**headers, "Idempotency-Key": f"{direction}-{suffix}"},
            json={
                "partner_org_id": partner_id,
                "direction": direction,
                "code": f"{direction[:3]}-{suffix.upper()}",
            },
        )
        assert response.status_code == 200, response.text
        created_relationships.append(response.json()["data"]["id"])

    assert len(set(created_relationships)) == 2
    projected = client.get(f"{API}/relationships", headers=headers).json()["data"]
    created = [item for item in projected if item["id"] in created_relationships]
    assert {item["direction"] for item in created} == {"SUPPLIER", "CUSTOMER"}

    with SessionLocal() as db:
        db.add_all(
            [
                WeChatGroup(
                    relationship_id=UUID(relationship_id),
                    provider_group_ref=f"mock-dual-{relationship_id}",
                    display_name=f"双角色独立群-{index}",
                    status=GroupStatus.ACTIVE,
                    verified_at=datetime.now(UTC),
                )
                for index, relationship_id in enumerate(created_relationships)
            ]
        )
        db.commit()


def test_only_one_active_group_per_relationship(client: TestClient, login_headers) -> None:
    headers = login_headers()
    supplier_relationship = next(
        item
        for item in client.get(f"{API}/relationships", headers=headers).json()["data"]
        if item["direction"] == "SUPPLIER"
    )
    with SessionLocal() as db:
        db.add(
            WeChatGroup(
                relationship_id=UUID(supplier_relationship["id"]),
                provider_group_ref="mock-second-active",
                display_name="不应存在的第二有效群",
                status=GroupStatus.ACTIVE,
                verified_at=datetime.now(UTC),
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_outbox_and_inbox_dispatch_are_idempotent(client: TestClient, login_headers) -> None:
    headers = login_headers()
    suffix = uuid4().hex[:8]
    organization = client.post(
        f"{API}/organizations",
        headers={**headers, "Idempotency-Key": f"worker-org-{suffix}"},
        json={
            "name": f"事件合成企业-{suffix}",
            "legal_name": f"事件合成企业（{suffix}）有限公司",
        },
    )
    assert organization.status_code == 200
    relationship = client.post(
        f"{API}/relationships",
        headers={**headers, "Idempotency-Key": f"worker-rel-{suffix}"},
        json={
            "partner_org_id": organization.json()["data"]["id"],
            "direction": "SUPPLIER",
            "code": f"EVT-{suffix.upper()}",
        },
    )
    assert relationship.status_code == 200, relationship.text

    with SessionLocal() as db:
        first_count = dispatch_outbox_batch(db)
        second_count = dispatch_outbox_batch(db)
    assert first_count >= 1
    assert second_count == 0

    outbox = client.get(f"{API}/operations/outbox", headers=headers).json()["data"]
    relationship_events = [item for item in outbox if item["event_type"] == "relationship.created"]
    assert len(relationship_events) == 1
    assert relationship_events[0]["status"] == "PUBLISHED"
