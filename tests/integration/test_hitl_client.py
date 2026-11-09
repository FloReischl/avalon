"""Unit tests for deterministic HITL test infrastructure behavior."""

import pytest

from avalon_client import AvalonClient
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


def test_client_rejects_combined_authentication() -> None:
    with pytest.raises(ValueError, match="mutually exclusive"):
        AvalonClient(agent_key="default", bearer_token="token")


@pytest.mark.asyncio
async def test_client_context_closes_transport(monkeypatch) -> None:
    client = AvalonClient(agent_key="default")
    close_transport = client.http.close
    closed = False

    async def close() -> None:
        nonlocal closed
        closed = True
        await close_transport()

    monkeypatch.setattr(client.http, "close", close)

    async with client as active_client:
        assert active_client is client

    assert closed
