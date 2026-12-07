from uuid import uuid4

from fastapi.testclient import TestClient

from app.seed import DEMO_PASSWORD
from tests.conftest import API


def test_health_and_authentication_logout(client: TestClient, login_headers) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["side_effects"] == "mock_only"

    bad_login = client.post(
        f"{API}/auth/login",
        json={"login_identifier": "admin@demo.local", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    headers = login_headers()
    me = client.get(f"{API}/auth/me", headers=headers)
    assert me.status_code == 200
    workspace = me.json()["data"]["workspaces"][0]
    assert workspace["organization_type"] == "MERCHANT"
    assert "member.manage" in workspace["permissions"]

    logout = client.post(f"{API}/auth/logout", headers=headers)
    assert logout.status_code == 200
    revoked = client.get(f"{API}/auth/me", headers=headers)
    assert revoked.status_code == 401
    assert revoked.json()["error"]["code"] == "SESSION_REVOKED"


def test_external_user_relationship_and_member_isolation(client: TestClient, login_headers) -> None:
    admin_headers = login_headers("admin@demo.local")
    relationships = client.get(f"{API}/relationships", headers=admin_headers).json()["data"]
    customer_relationship = next(item for item in relationships if item["direction"] == "CUSTOMER")

    supplier_headers = login_headers("supplier@demo.local")
    supplier_relationships = client.get(f"{API}/relationships", headers=supplier_headers).json()[
        "data"
    ]
    assert len(supplier_relationships) == 1
    assert supplier_relationships[0]["direction"] == "SUPPLIER"

    own_members = client.get(f"{API}/members", headers=supplier_headers)
    assert own_members.status_code == 200
    assert all(
        member["org_id"] == supplier_relationships[0]["partner_org_id"]
        for member in own_members.json()["data"]
    )

    cross_org_members = client.get(
        f"{API}/members",
        params={"org_id": customer_relationship["partner_org_id"]},
        headers=supplier_headers,
    )
    assert cross_org_members.status_code == 404

    forbidden_org = client.post(
        f"{API}/partner-relationships",
        json={
            "name": "越权企业",
            "legal_name": "越权企业有限公司",
            "direction": "SUPPLIER",
        },
        headers={**supplier_headers, "Idempotency-Key": f"forbidden-{uuid4()}"},
    )
    assert forbidden_org.status_code == 403
    assert forbidden_org.json()["error"]["code"] == "PERMISSION_DENIED"


def test_invitation_registration_and_role_scope(client: TestClient, login_headers) -> None:
    admin_headers = login_headers()
    supplier_relation = next(
        item
        for item in client.get(f"{API}/relationships", headers=admin_headers).json()["data"]
        if item["direction"] == "SUPPLIER"
    )

    invalid_scope = client.post(
        f"{API}/members/invitations",
        headers={**admin_headers, "Idempotency-Key": f"invalid-role-{uuid4()}"},
        json={
            "org_id": supplier_relation["partner_org_id"],
            "name": "错误岗位成员",
            "login_identifier": f"wrong.{uuid4().hex[:8]}@demo.local",
            "role_codes": ["customer_buyer"],
        },
    )
    assert invalid_scope.status_code == 422
    assert invalid_scope.json()["error"]["code"] == "INVALID_ROLE_SCOPE"

    login_identifier = f"new.quoter.{uuid4().hex[:8]}@demo.local"
    invitation = client.post(
        f"{API}/members/invitations",
        headers={**admin_headers, "Idempotency-Key": f"invite-{uuid4()}"},
        json={
            "org_id": supplier_relation["partner_org_id"],
            "name": "新报价员",
            "login_identifier": login_identifier,
            "role_codes": ["supplier_quoter"],
            "title": "报价",
        },
    )
    assert invitation.status_code == 200, invitation.text
    token = invitation.json()["data"]["invitation_token"]
    assert token

    register = client.post(
        f"{API}/auth/register",
        json={
            "invitation_token": token,
            "password": "NewMemberPass123!",
            "display_name": "注册报价员",
        },
    )
    assert register.status_code == 200, register.text

    login = client.post(
        f"{API}/auth/login",
        json={"login_identifier": login_identifier, "password": "NewMemberPass123!"},
    )
    assert login.status_code == 200
    new_headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
    relationships = client.get(f"{API}/relationships", headers=new_headers).json()["data"]
    assert len(relationships) == 1
    assert relationships[0]["direction"] == "SUPPLIER"


def test_member_suspension_revokes_existing_session(client: TestClient, login_headers) -> None:
    admin_headers = login_headers()
    supplier = client.post(
        f"{API}/auth/login",
        json={"login_identifier": "supplier@demo.local", "password": DEMO_PASSWORD},
    )
    assert supplier.status_code == 200
    supplier_headers = {"Authorization": f"Bearer {supplier.json()['data']['access_token']}"}
    supplier_workspace = supplier.json()["data"]["me"]["workspaces"][0]

    status_change = client.patch(
        f"{API}/members/{supplier_workspace['membership_id']}/status",
        headers={**admin_headers, "Idempotency-Key": f"suspend-{uuid4()}"},
        json={"status": "SUSPENDED", "reason": "合成离职权限测试"},
    )
    assert status_change.status_code == 200, status_change.text

    revoked = client.get(f"{API}/auth/me", headers=supplier_headers)
    assert revoked.status_code == 401
    assert revoked.json()["error"]["code"] == "SESSION_REVOKED"
