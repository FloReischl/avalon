from types import SimpleNamespace

from app.commands.agent import AgentInviteCommand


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
