from app.agents_config import AgentConfig
from app.persistence.chat_repository import ChatRepository
from app.user_config import get_user_config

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

        selector = payload.strip()
        target = self._resolve_agent(selector)
        if target is None:
            return "Unknown agent"

        chat = self._repository.get_chat(context.chat_id)
        if chat is None:
            raise RuntimeError(f"Chat {context.chat_id} does not exist.")

        persisted = self._repository.get_agent_by_key(target.key)
        if persisted is None:
            raise RuntimeError(
                f"Configured agent '{target.key}' was not reconciled."
            )

        if not self._repository.assign_agent(context.chat_id, persisted.id):
            raise RuntimeError(f"Chat {context.chat_id} does not exist.")

        return f"Agent {target.name} invited."

    def _resolve_agent(self, selector: str) -> AgentConfig | None:
        if not selector:
            return None

        normalized = selector.casefold()

        exact_key = next(
            (
                agent
                for agent in self._agents
                if agent.key.casefold() == normalized
            ),
            None,
        )
        if exact_key is not None:
            return exact_key

        matches = [
            agent
            for agent in self._agents
            if agent.name.casefold().startswith(normalized)
        ]
        if len(matches) > 1:
            raise ValueError("Ambiguous agent name")
        if not matches:
            return None
        return matches[0]

    def _configured_agent(self, key: str) -> AgentConfig | None:
        normalized = key.casefold()
        return next(
            (
                agent
                for agent in self._agents
                if agent.key.casefold() == normalized
            ),
            None,
        )


