"""Unit tests for deterministic HITL test infrastructure behavior."""

import pytest

import hitl_client
from hitl_client import HITLTestClient, get_bearer_token
from hitl_tests import activate_hitl_tests, is_hitl_tests_active


@pytest.mark.parametrize("value", ["1", "yes", "true", "YES", "True"])
def test_hitl_tests_active_for_supported_values(monkeypatch, value: str) -> None:
    monkeypatch.setenv("AVALON_RUN_HITL_INTEGRATION", value)

    assert is_hitl_tests_active()


@pytest.mark.parametrize("value", [None, "0", "no", "enabled"])
def test_hitl_tests_inactive_for_other_values(monkeypatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv("AVALON_RUN_HITL_INTEGRATION", raising=False)
    else:
        monkeypatch.setenv("AVALON_RUN_HITL_INTEGRATION", value)

    assert not is_hitl_tests_active()


def test_activate_hitl_tests_sets_environment_variable(monkeypatch) -> None:
    monkeypatch.delenv("AVALON_RUN_HITL_INTEGRATION", raising=False)

    activate_hitl_tests()

    assert is_hitl_tests_active()


@pytest.mark.parametrize(
    ("agent_id", "agent_key"), [(None, None), (1, "default")]
)
def test_client_rejects_invalid_agent_identity(
    agent_id: int | None, agent_key: str | None
) -> None:
    with pytest.raises(ValueError, match="exactly one"):
        HITLTestClient(agent_id=agent_id, agent_key=agent_key)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("agent_id", "agent_key"), [(None, None), (1, "default")]
)
async def test_get_bearer_token_rejects_invalid_agent_identity(
    agent_id: int | None, agent_key: str | None
) -> None:
    with pytest.raises(ValueError, match="exactly one"):
        await get_bearer_token(agent_id=agent_id, agent_key=agent_key)


@pytest.mark.asyncio
async def test_client_closes_http_client_when_context_entry_fails(monkeypatch) -> None:
    closed = False

    class FakeAsyncClient:
        async def aclose(self) -> None:
            nonlocal closed
            closed = True

    async def fail_token_lookup(*args, **kwargs) -> str:
        raise RuntimeError("token lookup failed")

    monkeypatch.setattr(hitl_client.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    monkeypatch.setattr(hitl_client, "_get_bearer_token", fail_token_lookup)

    with pytest.raises(RuntimeError, match="token lookup failed"):
        async with HITLTestClient(agent_key="default"):
            pass

    assert closed


@pytest.mark.asyncio
async def test_call_tool_json_awaits_the_mcp_call(monkeypatch) -> None:
    client = HITLTestClient(agent_key="default")

    class Result:
        content = [type("Content", (), {"type": "text", "text": '{"value": 1}'})()]

    async def call_tool(*args, **kwargs) -> Result:
        return Result()

    monkeypatch.setattr(client, "call_tool", call_tool)

    assert await client.call_tool_json("test.tool") == {"value": 1}
