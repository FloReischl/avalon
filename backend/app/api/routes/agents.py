"""Agent management endpoints."""

from fastapi import APIRouter, Depends

from app.api.routes.chats import get_chat_repository
from app.api.schemas import AgentResponse
from app.persistence.chat_repository import ChatRepository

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
