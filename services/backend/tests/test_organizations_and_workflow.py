from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.domain.enums import (
    GroupStatus,
    OrganizationStatus,
    OrganizationType,
    RelationshipDirection,
    RelationshipStatus,
)
from app.domain.organizations.models import BusinessRelationship, Organization
from app.domain.wechat.models import WeChatGroup
from app.services.event_worker import dispatch_outbox_batch
from tests.conftest import API


def test_atomic_partner_relationship_and_single_identity(client: TestClient, login_headers) -> None:
    headers = login_headers()
    suffix = uuid4().hex[:8]
    body = {
        "name": f"原子合作企业-{suffix}",
        "legal_name": f"原子合作企业（{suffix}）有限公司",
        "direction": "SUPPLIER",
    }
    idempotency_key = f"create-partner-{suffix}"

    first = client.post(
        f"{API}/partner-relationships",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json=body,
    )
    assert first.status_code == 200, first.text
    first_data = first.json()["data"]
    assert first_data["code"].startswith("SUP-")
    assert len(first_data["code"].split("-")[2]) == 6

    second = client.post(
        f"{API}/partner-relationships",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json=body,
    )
    assert second.status_code == 200
    assert second.json()["data"]["id"] == first_data["id"]
    assert second.json()["data"]["code"] == first_data["code"]

    created_organization = next(
        item
        for item in client.get(f"{API}/organizations", headers=headers).json()["data"]
        if item["id"] == first_data["partner_org_id"]
    )
    assert created_organization["is_relation_bound"] is True
    assert created_organization["relationship_direction"] == "SUPPLIER"
    assert created_organization["relationship_code"] == first_data["code"]

    idempotency_conflict = client.post(
        f"{API}/partner-relationships",
        headers={**headers, "Idempotency-Key": idempotency_key},
        json={
            "name": f"不同参数-{suffix}",
            "legal_name": f"不同参数（{suffix}）有限公司",
            "direction": "CUSTOMER",
        },
    )
    assert idempotency_conflict.status_code == 409
    assert idempotency_conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    repeated_identity = client.post(
        f"{API}/relationships",
        headers={**headers, "Idempotency-Key": f"repeat-{suffix}"},
        json={
            "partner_org_id": first_data["partner_org_id"],
            "direction": "CUSTOMER",
        },
    )
    assert repeated_identity.status_code == 409
    assert repeated_identity.json()["error"]["code"] == "CONFLICT"

    with SessionLocal() as db:
        db.add(
            BusinessRelationship(
                merchant_org_id=UUID(first_data["merchant_org_id"]),
                partner_org_id=UUID(first_data["partner_org_id"]),
                direction=RelationshipDirection.CUSTOMER,
                status=RelationshipStatus.ACTIVE,
                code=f"CUS-DB-{suffix.upper()}",
            )
        )
        with pytest.raises(IntegrityError):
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


def test_admin_can_archive_legacy_unlinked_organization(client: TestClient, login_headers) -> None:
    headers = login_headers()
    suffix = uuid4().hex[:8]
    with SessionLocal() as db:
        organization = Organization(
            name=f"历史未关联企业-{suffix}",
            legal_name=f"历史未关联企业（{suffix}）有限公司",
            org_type=OrganizationType.PARTNER,
            status=OrganizationStatus.ACTIVE,
        )
        db.add(organization)
        db.commit()
        organization_id = organization.id

    archive = client.post(
        f"{API}/organizations/{organization_id}/archive-unlinked",
        headers={**headers, "Idempotency-Key": f"archive-{suffix}"},
        json={"reason": "旧版流程遗留，确认无合作关系"},
    )
    assert archive.status_code == 200, archive.text
    assert archive.json()["data"]["status"] == "ARCHIVED"

    organizations = client.get(f"{API}/organizations", headers=headers).json()["data"]
    assert all(item["id"] != str(organization_id) for item in organizations)


def test_outbox_and_inbox_dispatch_are_idempotent(client: TestClient, login_headers) -> None:
    headers = login_headers()
    suffix = uuid4().hex[:8]
    relationship = client.post(
        f"{API}/partner-relationships",
        headers={**headers, "Idempotency-Key": f"worker-partner-{suffix}"},
        json={
            "name": f"事件合成企业-{suffix}",
            "legal_name": f"事件合成企业（{suffix}）有限公司",
            "direction": "SUPPLIER",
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
