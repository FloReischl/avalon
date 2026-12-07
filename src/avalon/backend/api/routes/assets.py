"""Configured avatar and portrait asset endpoints."""

import logging
import mimetypes
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from avalon.backend.agents_config import get_agents_config
from avalon.backend.avatars_config import resolve_avatar_asset_path
from avalon.backend.state import get_avalon_state
from avalon.backend.user_config import get_user_config
from avalon.backend.user_settings import get_user_settings


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assets", tags=["assets"])


def _get_media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".png":
        return "image/png"
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".webp":
        return "image/webp"
    if suffix == ".svg":
        return "image/svg+xml"
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "image/png"


def _serve_portrait(target_path: Path | None, identifier: str) -> FileResponse:
    portrait_path = target_path
    if portrait_path is None or not portrait_path.is_file():
        logger.warning(
            "Portrait for %s unavailable (%s), falling back to unknown agent portrait.",
            identifier,
            portrait_path,
        )
        portrait_path = get_user_config().ui.unknown_agent_portrait
    else:
        try:
            with portrait_path.open("rb"):
                pass
        except OSError as exc:
            logger.warning(
                "Portrait for %s not readable (%s: %s), falling back to unknown agent portrait.",
                identifier,
                portrait_path,
                exc,
            )
            portrait_path = get_user_config().ui.unknown_agent_portrait

    media_type = _get_media_type(portrait_path)
    return FileResponse(portrait_path, media_type=media_type)


@router.get("/avatar/images/{key}")
async def avatar_image(key: str) -> FileResponse:
    """Return one configured image of the effective avatar by logical key."""
    avatar = get_avalon_state().current_avatar
    images = avatar.images

    if key == "standard":
        asset = images.standard
    else:
        animation = next(
            (
                animation
                for animation in images.animations
                if animation.key == key
            ),
            None,
        )
        if animation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Avatar image not found.",
            )
        asset = animation.sprite_set

    path = resolve_avatar_asset_path(avatar.base_path, asset)
    return FileResponse(path)


@router.get("/avatar/greeting")
async def avatar_greeting_audio() -> FileResponse:
    """Return the configured greeting audio of the effective avatar."""
    avatar = get_avalon_state().current_avatar

    try:
        path = resolve_avatar_asset_path(
            avatar.base_path,
            avatar.greeting_audio,
        )
    except ValueError as exc:
        logger.exception("[avatar-assets] greeting audio unavailable")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Avatar greeting audio not found.",
        ) from exc

    return FileResponse(path)


@router.get("/portraits/user")
async def user_portrait() -> FileResponse:
    """Return the user portrait image or fallback to unknown agent portrait."""
    settings = get_user_settings()
    return _serve_portrait(settings.user_portrait, identifier="user")


@router.get("/portraits/agents/{agent_key}")
async def agent_portrait(agent_key: str) -> FileResponse:
    """Return the configured agent portrait or fallback to unknown agent portrait."""
    agents_config = get_agents_config()
    normalized = agent_key.casefold()
    agent = next(
        (a for a in agents_config.agents if a.key.casefold() == normalized),
        None,
    )
    target_path = agent.portrait if agent is not None else None
    return _serve_portrait(target_path, identifier=f"agent '{agent_key}'")
