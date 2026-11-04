"""HITL check for workflow-submitted agent text messages.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_hitl_agent_messages.py -v -s
"""

from uuid import uuid4

import pytest

from hitl_client import HITLTestClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_agent_message_is_persisted_and_notifies_event_channel() -> None:
    async with HITLTestClient(agent_key="default") as client:
        agents = (await client.get("/api/v1/agents")).json()
        default_agent = next(agent for agent in agents if agent["key"] == "default")
        chats = (await client.get("/api/v1/chats")).json()
        chat = next(chat for chat in chats if chat["agent_id"] == default_agent["id"])
        message = f"HITL agent message {uuid4()}"

        async with client._active_http.stream("GET", "/api/v1/events") as events:
            events.raise_for_status()
            lines = events.aiter_lines()
            while await anext(lines) != "event: chats_changed":
                pass

            response = await client.post(
                f"/api/v1/chats/{chat['id']}/messages", json={"message": message}
            )
            assert response.status_code == 204
            assert response.content == b""

            detail = (await client.get(f"/api/v1/chats/{chat['id']}")).json()
            persisted = next(item for item in detail["messages"] if item["content"] == message)
            assert persisted["kind"] == "text"
            assert persisted["role"] == "assistant"
            assert persisted["agent_id"] == default_agent["id"]

            while await anext(lines) != "event: chats_changed":
                pass

    print({"chat_id": chat["id"], "message": message, "persisted": persisted})


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
