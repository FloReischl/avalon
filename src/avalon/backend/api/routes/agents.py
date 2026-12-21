"""Agent management endpoints."""

from fastapi import APIRouter, Depends

from avalon.backend.api.routes.chats import get_chat_repository
from avalon.shared.api_schemas import AgentResponse
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.state import get_avalon_state
from avalon.backend.tts.base import DEFAULT_VOICE

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentResponse])
def list_agents(
    repository: ChatRepository = Depends(get_chat_repository),
) -> list[AgentResponse]:
    """Return all configured and reconciled agents."""
    state = get_avalon_state()
    result = []
    for agent in repository.list_agents():
        configured = state.get_agent(agent.key)
        if configured is None:
            continue
        result.append(AgentResponse(
            id=agent.id,
            key=agent.key,
            name=agent.name,
            icon=agent.icon,
            portrait_url=f"/api/v1/assets/portraits/agents/{agent.key}",
            persona=configured.persona,
            instructions=configured.instructions,
            voice=configured.audio.voice if configured.audio else DEFAULT_VOICE
        ))
    return result
