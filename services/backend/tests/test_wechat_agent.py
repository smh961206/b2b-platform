from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from tests.conftest import API


def test_identity_binding_and_group_member_mapping(client: TestClient, login_headers) -> None:
    headers = login_headers()
    me = client.get(f"{API}/auth/me", headers=headers).json()["data"]
    membership_id = me["current_membership_id"]
    group = client.get(f"{API}/wechat/groups", headers=headers).json()["data"][0]

    challenge = client.post(
        f"{API}/wechat/bindings/challenge",
        headers={**headers, "Idempotency-Key": f"binding-{uuid4()}"},
        json={
            "display_name": "合成管理员微信",
            "stable_external_id": f"wx-synthetic-{uuid4()}",
        },
    )
    assert challenge.status_code == 200, challenge.text
    data = challenge.json()["data"]
    binding_id = data["binding_id"]
    identity_id = data["identity_id"]

    wrong = client.post(
        f"{API}/wechat/bindings/{binding_id}/verify",
        headers={**headers, "Idempotency-Key": f"verify-wrong-{uuid4()}"},
        json={"challenge_code": "000000"},
    )
    assert wrong.status_code == 400

    verify = client.post(
        f"{API}/wechat/bindings/{binding_id}/verify",
        headers={**headers, "Idempotency-Key": f"verify-ok-{uuid4()}"},
        json={"challenge_code": data["challenge_code"]},
    )
    assert verify.status_code == 200, verify.text

    mapping = client.post(
        f"{API}/wechat/groups/{group['id']}/members",
        headers={**headers, "Idempotency-Key": f"map-member-{uuid4()}"},
        json={"identity_id": identity_id, "member_id": membership_id},
    )
    assert mapping.status_code == 200, mapping.text
    assert mapping.json()["data"]["status"] == "VERIFIED"


def test_wechat_only_contact_can_be_bound_without_web_account(
    client: TestClient, login_headers
) -> None:
    headers = login_headers()
    supplier_relationship = next(
        item
        for item in client.get(f"{API}/relationships", headers=headers).json()["data"]
        if item["direction"] == "SUPPLIER"
    )
    contact = client.post(
        f"{API}/members/wechat-contacts",
        headers={**headers, "Idempotency-Key": f"contact-{uuid4()}"},
        json={
            "org_id": supplier_relationship["partner_org_id"],
            "name": f"仅微信联系人-{uuid4().hex[:6]}",
            "title": "供应商业务",
        },
    )
    assert contact.status_code == 200, contact.text
    member_id = contact.json()["data"]["member_id"]
    assert contact.json()["data"]["login_enabled"] is False

    challenge = client.post(
        f"{API}/wechat/bindings/challenge",
        headers={**headers, "Idempotency-Key": f"contact-binding-{uuid4()}"},
        json={
            "display_name": "合成联系人微信",
            "stable_external_id": f"wx-contact-{uuid4()}",
            "member_id": member_id,
        },
    )
    assert challenge.status_code == 200, challenge.text
    challenge_data = challenge.json()["data"]
    verify = client.post(
        f"{API}/wechat/bindings/{challenge_data['binding_id']}/verify",
        headers={**headers, "Idempotency-Key": f"contact-verify-{uuid4()}"},
        json={"challenge_code": challenge_data["challenge_code"]},
    )
    assert verify.status_code == 200, verify.text

    identities = client.get(f"{API}/wechat/identities", headers=headers).json()["data"]
    assert any(item["member_id"] == member_id for item in identities)

    revoke = client.post(
        f"{API}/wechat/bindings/{challenge_data['binding_id']}/revoke",
        headers={**headers, "Idempotency-Key": f"contact-revoke-{uuid4()}"},
        json={"reason": "合成解绑测试"},
    )
    assert revoke.status_code == 200, revoke.text
    identities_after = client.get(f"{API}/wechat/identities", headers=headers).json()["data"]
    assert not any(item["member_id"] == member_id for item in identities_after)


def test_agent_protocol_unknown_result_is_not_retried(client: TestClient, login_headers) -> None:
    headers = login_headers()
    group = client.get(f"{API}/wechat/groups", headers=headers).json()["data"][0]
    device_response = client.post(
        f"{API}/wechat/devices",
        headers={**headers, "Idempotency-Key": f"device-{uuid4()}"},
        json={
            "name": "测试 Mock Agent",
            "software_version": "0.1.0",
            "wechat_version": "mock",
            "capabilities": {"mock": True, "send_text": True},
            "group_id": group["id"],
        },
    )
    assert device_response.status_code == 200, device_response.text
    device_key = device_response.json()["data"]["device_key"]
    device_headers = {"X-Device-Key": device_key}

    heartbeat = client.post(
        f"{API}/agent/heartbeat",
        headers=device_headers,
        json={
            "software_version": "0.1.0",
            "wechat_version": "mock",
            "capabilities": {"mock": True, "send_text": True},
        },
    )
    assert heartbeat.status_code == 200, heartbeat.text
    assert heartbeat.json()["data"]["assigned_groups"][0]["group_id"] == group["id"]

    event_id = uuid4()
    now = datetime.now(UTC).isoformat()
    inbound_body = {
        "schema_version": 1,
        "events": [
            {
                "event_id": str(event_id),
                "local_seq": 1,
                "group_id": group["id"],
                "sender_ref": f"wx-{uuid4()}",
                "sender_display_name": "合成群成员",
                "occurred_at": now,
                "captured_at": now,
                "kind": "TEXT",
                "body": "这是合成 Mock 消息",
                "history_flag": False,
            }
        ],
    }
    inbound = client.post(f"{API}/agent/messages/batch", headers=device_headers, json=inbound_body)
    assert inbound.status_code == 200, inbound.text
    assert inbound.json()["data"]["accepted"] == [str(event_id)]
    duplicate = client.post(
        f"{API}/agent/messages/batch", headers=device_headers, json=inbound_body
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["data"]["duplicates"] == [str(event_id)]

    queued = client.post(
        f"{API}/wechat/groups/{group['id']}/send-tasks",
        headers={**headers, "Idempotency-Key": f"send-{uuid4()}"},
        json={
            "kind": "SEND_TEXT",
            "text": "合成 Mock 发送任务",
            "expires_in_minutes": 10,
        },
    )
    assert queued.status_code == 200, queued.text
    task_id = queued.json()["data"]["task_id"]

    claim = client.post(f"{API}/agent/tasks/claim", headers=device_headers)
    assert claim.status_code == 200
    claimed = claim.json()["data"]
    assert claimed["task_id"] == task_id

    result = client.post(
        f"{API}/agent/tasks/{task_id}/result",
        headers=device_headers,
        json={
            "lease_token": claimed["lease_token"],
            "status": "UNKNOWN",
            "evidence": {"mock": "delivery_state_unknown"},
            "error_code": "MOCK_TIMEOUT",
        },
    )
    assert result.status_code == 200, result.text
    assert result.json()["data"]["retry_safe"] is False

    reclaim = client.post(f"{API}/agent/tasks/claim", headers=device_headers)
    assert reclaim.status_code == 200
    assert reclaim.json()["data"] is None
