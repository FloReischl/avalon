from types import SimpleNamespace

import pytest

from avalon.backend.commands.agent import AgentInviteCommand


def test_agent_invite_help_uses_provided_agent_configuration_without_side_effects() -> None:
    agents = (
        SimpleNamespace(key="default", name="Default"),
        SimpleNamespace(key="hedwig", name="Hedwig"),
    )
    command = AgentInviteCommand(None, agents)  # type: ignore[arg-type]

    help_text = command.get_help()

    assert "/agent invite <agent>" in help_text
    assert "Invites an agent into the current chat." in help_text
    assert "Default" in help_text
    assert "Hedwig" in help_text
    assert agents == (
        SimpleNamespace(key="default", name="Default"),
        SimpleNamespace(key="hedwig", name="Hedwig"),
    )


def test_agent_invite_help_handles_empty_agent_configuration() -> None:
    command = AgentInviteCommand(None, ())  # type: ignore[arg-type]

    assert "Available agents:\n  (none)" in command.get_help()


def test_agent_assignment_api_uses_shared_assignment_operation(
    monkeypatch,
) -> None:
    from avalon.backend.api.routes import chats as chats_route
    from avalon.shared.api_schemas import SetChatAgentRequest
    from avalon.backend.persistence.models import Agent, Chat

    class Repository:
        def __init__(self) -> None:
            self.chat = Chat(id=7, title="Chat", agent_id=1)
            self.agents = {
                "default": Agent(id=1, key="default", name="Default", icon=""),
                "deejane": Agent(id=2, key="deejane", name="DeeJane", icon=""),
            }

        def get_chat(self, chat_id: int):
            return self.chat if chat_id == 7 else None

        def get_agent_by_key(self, key: str):
            return self.agents.get(key)

        def assign_agent(self, chat_id: int, agent_id: int):
            if chat_id != 7:
                return False
            self.chat.agent_id = agent_id
            return True

    repository = Repository()
    state = SimpleNamespace(agents=(SimpleNamespace(key="deejane", name="DeeJane"),))
    monkeypatch.setattr(chats_route, "get_avalon_state", lambda: state)

    response = chats_route.set_chat_agent(
        7, SetChatAgentRequest(agent_key="deejane"), repository,
    )

    assert response.chat_id == 7
    assert response.agent_key == "deejane"
    assert repository.chat.agent_id == 2


@pytest.mark.asyncio
async def test_agent_invite_keeps_ambiguous_name_error_behavior() -> None:
    command = AgentInviteCommand(
        None,  # type: ignore[arg-type]
        (
            SimpleNamespace(key="hedwig", name="Hedwig"),
            SimpleNamespace(key="helena", name="Helena"),
        ),
    )

    with pytest.raises(ValueError, match="Ambiguous agent name"):
        await command.execute("he", SimpleNamespace(chat_id=7))


def test_agent_assignment_api_rejects_an_active_chat_operation(monkeypatch) -> None:
    from fastapi import HTTPException
    from avalon.backend.api.routes import chats as chats_route
    from avalon.shared.api_schemas import SetChatAgentRequest
    from avalon.backend.services.chat_operations import ChatOperationRegistry

    registry = ChatOperationRegistry()
    monkeypatch.setattr(chats_route, "chat_operations", registry)
    assert registry.try_acquire(7)

    with pytest.raises(HTTPException) as exc_info:
        chats_route.set_chat_agent(
            7,
            SetChatAgentRequest(agent_key="deejane"),
            SimpleNamespace(),
        )

    assert exc_info.value.status_code == 409
    registry.release(7)
