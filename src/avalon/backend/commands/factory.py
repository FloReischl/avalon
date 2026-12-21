from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.state import AvalonState

from .agent import AgentInviteCommand
from .help import HelpCommand
from .registry import CommandRegistry


def build_command_registry(
    state: AvalonState,
    repository: ChatRepository | None = None,
) -> CommandRegistry:

    """Build the process command set against the current runtime state."""
    registry = CommandRegistry()
    if repository is not None:
        registry.register(AgentInviteCommand(repository, state.agents))
    registry.register(HelpCommand(registry))
    return registry
