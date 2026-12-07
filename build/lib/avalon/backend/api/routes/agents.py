"""Agent management endpoints."""

from fastapi import APIRouter, Depends

from avalon.backend.api.routes.chats import get_chat_repository
from avalon.shared.api_schemas import AgentResponse
from avalon.backend.persistence.chat_repository import ChatRepository

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentResponse])
def list_agents(
    repository: ChatRepository = Depends(get_chat_repository),
) -> list[AgentResponse]:
    """Return all configured and reconciled agents."""
    return [
        AgentResponse(
            id=agent.id,
            key=agent.key,
            name=agent.name,
            icon=agent.icon,
            portrait_url=f"/api/v1/assets/portraits/agents/{agent.key}",
        )
        for agent in repository.list_agents()
    ]
