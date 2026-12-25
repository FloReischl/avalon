"""Editable per-user Avalon user settings (e.g. companion zoom)."""

from __future__ import annotations

from pathlib import Path
import sys
import yaml
import logging
from pydantic import BaseModel, Field, field_validator
from typing import Self

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
USER_SETTINGS_PATH = Path("~/.avalon/user-settings.yaml").expanduser()


def _resolve_runtime_path(path: Path) -> Path:
    expanded = path.expanduser()
    if not expanded.is_absolute():
        expanded = PROJECT_ROOT / expanded
    return expanded.resolve()


def _resolve_default_portrait() -> Path | None:
    try:
        from avalon.backend.user_config import get_user_config

        return get_user_config().ui.unknown_agent_portrait
    except RuntimeError:
        return None


class UserSettings(BaseModel):
    """Validated user settings."""

    companion_zoom: float = Field(default=1.0, ge=0.5, le=1.5)
    user_portrait: Path | None = None

    @field_validator("user_portrait", mode="after")
    @classmethod
    def normalize_user_portrait(cls, value: Path | None) -> Path | None:
        if value is None:
            return None
        return _resolve_runtime_path(value)


def load_user_settings(path: Path = USER_SETTINGS_PATH) -> UserSettings:
    """Load and fully validate one user settings file."""
    fallback_portrait = _resolve_default_portrait()

    if not path.is_file():
        return UserSettings(companion_zoom=1.0, user_portrait=fallback_portrait)

    try:
        raw = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
    except Exception as e:
        logger.exception("Error parsing user settings file %s: %s", path, e)
        sys.exit(1)

    if data is None:
        return UserSettings(companion_zoom=1.0, user_portrait=fallback_portrait)

    if not isinstance(data, dict):
        logger.error("Error: user settings file %s must contain a mapping.", path)
        sys.exit(1)

    zoom_val = data.get("companion_zoom", 1.0)
    if zoom_val is None:
        zoom_val = 1.0

    if not isinstance(zoom_val, (int, float)) or isinstance(zoom_val, bool):
        logger.error(
            "Error: companion_zoom in %s must be a number between 0.5 and 1.5, got %r",
            path,
            zoom_val,
        )
        sys.exit(1)

    zoom = float(zoom_val)
    if not (0.5 <= zoom <= 1.5):
        logger.error(
            "Error: companion_zoom in %s must be between 0.5 and 1.5, got %s",
            path,
            zoom,
        )
        sys.exit(1)

    user_portrait_val = data.get("user_portrait")
    if user_portrait_val is None:
        user_portrait = fallback_portrait
    elif not isinstance(user_portrait_val, (str, Path)):
        logger.error(
            "Error: user_portrait in %s must be a string or path, got %r",
            path,
            user_portrait_val,
        )
        sys.exit(1)
    else:
        user_portrait = _resolve_runtime_path(Path(user_portrait_val))

    return UserSettings(companion_zoom=zoom, user_portrait=user_portrait)


def save_user_settings(
    companion_zoom: float,
    path: Path | None = None,
    user_portrait: Path | str | None = None,
) -> UserSettings:
    """Persist companion_zoom while preserving other existing user settings."""
    target_path = path if path is not None else USER_SETTINGS_PATH
    if not (0.5 <= companion_zoom <= 1.5):
        raise ValueError(f"companion_zoom must be between 0.5 and 1.5, got {companion_zoom}")

    extra = {}
    if target_path.is_file():
        raw = target_path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        if data is not None:
            if not isinstance(data, dict):
                raise ValueError(f"User settings file {target_path} must contain a mapping.")
            extra = dict(data)

    extra["companion_zoom"] = float(companion_zoom)
    if user_portrait is not None:
        extra["user_portrait"] = str(user_portrait)

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(yaml.safe_dump(extra, sort_keys=False), encoding="utf-8")

    global _user_settings
    _user_settings = load_user_settings(target_path)
    return _user_settings


_user_settings: UserSettings | None = None


def initialize_user_settings(path: Path = USER_SETTINGS_PATH) -> UserSettings:
    """Load the process-local user settings exactly once."""
    global _user_settings

    if _user_settings is None:
        _user_settings = load_user_settings(path)
    return _user_settings


def get_user_settings() -> UserSettings:
    """Return the initialized process-local user settings."""
    global _user_settings
    if _user_settings is None:
        _user_settings = load_user_settings()
    return _user_settings
