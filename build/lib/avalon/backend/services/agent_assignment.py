"""Shared chat-agent assignment operation."""

from avalon.backend.agents_config import AgentConfig
from avalon.backend.persistence.chat_repository import ChatRepository


class AgentUnavailableError(ValueError):
    """Raised when the selected agent is not configured and available."""


class ChatAgentAssignmentService:
    """Assign configured agents to persistent chats."""

    def __init__(
        self,
        repository: ChatRepository,
        agents: tuple[AgentConfig, ...],
    ) -> None:
        self._repository = repository
        self._agents = agents

    def resolve(self, selector: str, *, allow_name_prefix: bool) -> AgentConfig:
        normalized = selector.strip().casefold()
        if not normalized:
            raise AgentUnavailableError("Unknown agent")

        exact_key = next(
            (agent for agent in self._agents if agent.key.casefold() == normalized),
            None,
        )
        if exact_key is not None:
            return exact_key
        if not allow_name_prefix:
            raise AgentUnavailableError("Unknown agent")

        matches = [
            agent for agent in self._agents
            if agent.name.casefold().startswith(normalized)
        ]
        if len(matches) > 1:
            raise AgentUnavailableError("Ambiguous agent name")
        if not matches:
            raise AgentUnavailableError("Unknown agent")
        return matches[0]

    def assign(self, chat_id: int, agent_key: str) -> AgentConfig:
        target = self.resolve(agent_key, allow_name_prefix=False)
        chat = self._repository.get_chat(chat_id)
        if chat is None:
            raise LookupError(f"Chat {chat_id} does not exist.")
        persisted = self._repository.get_agent_by_key(target.key)
        if persisted is None:
            raise RuntimeError(f"Configured agent '{target.key}' was not reconciled.")
        if chat.agent_id == persisted.id:
            return target
        if not self._repository.assign_agent(chat_id, persisted.id):
            raise LookupError(f"Chat {chat_id} does not exist.")
        return target
