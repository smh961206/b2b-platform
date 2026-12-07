import pytest

from b2b_agent.adapters import MockWeChatAdapter, WxautoX4Adapter
from b2b_agent.adapters.wxautox4 import AdapterSafetyError
from b2b_agent.transport import AgentClient


def test_mock_adapter_has_no_external_side_effect_and_verifies_locally() -> None:
    adapter = MockWeChatAdapter()
    group = adapter.list_visible_groups()[0]
    result = adapter.send_text(group.group_id, "合成测试")
    assert result.verified
    assert result.result_code == "MOCK_SENT_VERIFIED"
    assert adapter.sent[0]["group_id"] == group.group_id
    assert adapter.resolve_group(group.group_id) == group


def test_wxautox4_is_disabled_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WXAUTO_ENABLED", raising=False)
    adapter = WxautoX4Adapter()
    with pytest.raises(AdapterSafetyError, match="未启用"):
        adapter.send_text("unknown", "must-not-send")
    assert not adapter.health().online


def test_agent_client_sets_device_identity_header() -> None:
    client = AgentClient("http://agent.invalid", "dev_test_secret")
    assert client._client.headers["X-Device-Key"] == "dev_test_secret"
