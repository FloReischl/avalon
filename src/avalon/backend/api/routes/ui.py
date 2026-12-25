"""Frontend-specific runtime configuration endpoint."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from avalon.shared.api_schemas import (
    UiAnimationResponse,
    UiCompanionResponse,
    UiConfigResponse,
    AgentTokenResponse,
    UiSpriteRegionResponse,
    UiStandardImageResponse,
    UserSettingsUpdateRequest,
)
from avalon.backend.state import get_avalon_state
from avalon.backend.user_settings import get_user_settings, save_user_settings
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.api.routes.chats import get_authorization_repository
from avalon.backend.mcp.security import bearer_token_for_agent


router = APIRouter(prefix="/ui", tags=["ui"])

_UI_ASSET_CACHE_TOKEN = uuid4().hex


def _absolute_url(request: Request, path: str) -> str:
    return str(request.base_url).rstrip("/") + path


def _companion_asset_url(
    request: Request,
    path: str,
    agent_key: str,
) -> str:
    return (
        f"{_absolute_url(request, path)}"
        f"?agent_key={agent_key}&v={_UI_ASSET_CACHE_TOKEN}-{agent_key}"
    )


def agent_portrait_asset_url(
    request: Request,
    agent_key: str,
) -> str:
    return (
        f"{_absolute_url(request, f'/api/v1/assets/portraits/agents/{agent_key}')}"
        f"?v={_UI_ASSET_CACHE_TOKEN}-{agent_key}"
    )


@router.get("/config", response_model=UiConfigResponse)
async def ui_config(
    request: Request,
    repository: AuthorizationRepository = Depends(get_authorization_repository),
    agent_key: str = "default",
) -> UiConfigResponse:
    """Return only configuration intentionally exposed to the frontend."""
    state = get_avalon_state()
    selected_agent = state.get_agent(agent_key) or state.get_agent("default")
    agent = repository.get_agent_by_key(state.user_config.chat.agent_key)
    if agent is None:
        raise RuntimeError("Configured default chat agent does not exist.")
    agent_token = bearer_token_for_agent(agent.id)

    return UiConfigResponse(
        name=state.user_config.name,
        agentBearerToken=agent_token,
        defaultAgentKey=state.user_config.chat.agent_key,
        companionZoom=get_user_settings().companion_zoom,
        companion=UiCompanionResponse(
            greetingAudioUrl=_companion_asset_url(
                request,
                "/api/v1/assets/companion/greeting",
                selected_agent.key,
            ),
            standard=UiStandardImageResponse(
                url=_companion_asset_url(
                    request,
                    "/api/v1/assets/companion/images/standard",
                    selected_agent.key,
                ),
            ),
            animations=[
                UiAnimationResponse(
                    key=animation.key,
                    category=animation.category,
                    spriteSetUrl=_companion_asset_url(
                        request,
                        f"/api/v1/assets/companion/images/{animation.key}",
                        selected_agent.key,
                    ),
                    sprites=[
                        UiSpriteRegionResponse(
                            x=sprite.x,
                            y=sprite.y,
                            width=sprite.width,
                            height=sprite.height,
                        )
                        for sprite in animation.sprites
                    ],
                )
                for animation in selected_agent.images.animations
            ],
        ),
    )


@router.get("/token", response_model=AgentTokenResponse)
async def ui_agent_token(
    agent_id: int|None = None,
    agent_key: str|None = None,
    repository: AuthorizationRepository = Depends(get_authorization_repository),
) -> AgentTokenResponse:
    """Return a fresh local bearer token for one persisted agent."""
    if not agent_id and not agent_key:
        raise HTTPException(status_code=400, detail="Either agent_id or agent_key must be passed.")
    if agent_id and agent_key:
        raise HTTPException(status_code=400, detail="Either agent_id or agent_key must be passed.")

    if agent_id:
        if repository.get_agent_by_id(agent_id) is None:
            raise HTTPException(status_code=404, detail=f"Agent with id '{agent_id}' does not exist.")
    else:
        agent = repository.get_agent_by_key(str(agent_key))
        if not agent:
            raise HTTPException(status_code=404, detail=f"Agent with key '{agent_key}' does not exist.")
        agent_id = agent.id

    return AgentTokenResponse(
        agentBearerToken=bearer_token_for_agent(agent_id)
    )


@router.put("/settings")
async def update_user_settings(body: UserSettingsUpdateRequest) -> dict:
    """Update user settings (e.g. companion zoom)."""
    zoom = body.companion_zoom if body.companion_zoom is not None else body.companionZoom
    if zoom is None:
        raise ValueError("companion_zoom or companionZoom is required.")
    save_user_settings(zoom)
    return {"status": "ok", "companion_zoom": zoom}
