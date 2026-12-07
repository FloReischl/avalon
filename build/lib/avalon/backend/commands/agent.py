from avalon.backend.agents_config import AgentConfig
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.services.agent_assignment import (
    AgentUnavailableError,
    ChatAgentAssignmentService,
)

from .base import CommandContext


class AgentInviteCommand:
    """Assign one configured agent to the current chat."""

    key = "agent invite"

    def __init__(
        self,
        repository: ChatRepository,
        agents: tuple[AgentConfig, ...],
    ) -> None:
        self._repository = repository
        self._agents = agents

    def get_help(self) -> str:
        agents = "\n".join(f"  {agent.name}" for agent in self._agents)
        if not agents:
            agents = "  (none)"
        return (
            "/agent invite <agent>\n\n"
            "Invites an agent into the current chat.\n\n"
            f"Available agents:\n{agents}"
        )

    async def execute(
        self,
        payload: str,
        context: CommandContext | None = None,
    ) -> str:
        if context is None:
            raise RuntimeError("Agent invite requires a chat context.")

        assignment = ChatAgentAssignmentService(self._repository, self._agents)
        try:
            target = assignment.resolve(payload, allow_name_prefix=True)
        except AgentUnavailableError as exc:
            if str(exc) == "Ambiguous agent name":
                raise ValueError(str(exc)) from exc
            return str(exc)
        assignment.assign(context.chat_id, target.key)
        return f"Agent {target.name} invited."

