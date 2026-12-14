"""Validated agent and permission configuration."""

from __future__ import annotations

import json
import locale
import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, field_validator, model_validator
from avalon.backend.tts.base import get_voice_name


PROJECT_ROOT = Path(__file__).resolve().parents[3]
logger = logging.getLogger(__name__)

AGENTS_CONFIG_PATH = Path("~/.avalon/agents.yaml").expanduser()
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _resolve_runtime_path(path: Path) -> Path:
    expanded = path.expanduser()
    if not expanded.is_absolute():
        expanded = PROJECT_ROOT / expanded
    return expanded.resolve()


def _nonempty_path(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        raise ValueError("Asset path must not be empty.")
    return value


class StrictAgentsConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PermissionCatalogConfig(StrictAgentsConfigModel):
    context: NonEmptyStr
    key: NonEmptyStr


class PermissionSetConfig(StrictAgentsConfigModel):
    scope: JsonValue = Field(default_factory=list)
    validity_type: Literal["permanent", "duration", "range"]
    default_expiry: int = Field(ge=0)

    @property
    def canonical_scope(self) -> str:
        """Persist scope as stable JSON while deliberately preserving its semantics."""
        return json.dumps(
            self.scope, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )


class AgentPermissionConfig(StrictAgentsConfigModel):
    permission_catalog: PermissionCatalogConfig
    permission_set: PermissionSetConfig


class SpriteRegion(StrictAgentsConfigModel):
    x: int = Field(ge=0, strict=True)
    y: int = Field(ge=0, strict=True)
    width: int = Field(gt=0, strict=True)
    height: int = Field(gt=0, strict=True)

    @model_validator(mode="before")
    @classmethod
    def parse_compact_region(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            if len(value) != 4:
                raise ValueError("Sprite region must contain exactly x, y, width, height.")
            return dict(zip(("x", "y", "width", "height"), value))
        return value


class AgentAnimationConfig(StrictAgentsConfigModel):
    key: NonEmptyStr
    category: NonEmptyStr
    sprite_set: Path = Field(alias="sprite-set")
    sprites: list[SpriteRegion] = Field(min_length=1)

    _validate_sprite_path = field_validator("sprite_set", mode="before")(_nonempty_path)

    @field_validator("sprite_set")
    @classmethod
    def normalize_sprite_set(cls, value: Path) -> Path:
        return _resolve_runtime_path(value)


class AgentImagesConfig(StrictAgentsConfigModel):
    default: Path
    portrait: Path
    animations: list[AgentAnimationConfig] = Field(min_length=1)

    _validate_image_paths = field_validator("default", "portrait", mode="before")(_nonempty_path)

    @field_validator("default", "portrait")
    @classmethod
    def normalize_image(cls, value: Path) -> Path:
        return _resolve_runtime_path(value)

    @model_validator(mode="after")
    def validate_animations(self) -> Self:
        keys = [animation.key for animation in self.animations]
        if len(keys) != len(set(keys)):
            raise ValueError("Animation keys must be unique within one agent.")
        if "standard" in keys:
            raise ValueError("Animation key 'standard' is reserved.")
        missing = {"listening", "speaking", "thinking"}.difference(keys)
        if missing:
            raise ValueError(f"Required animations are missing: {', '.join(sorted(missing))}")
        return self


class AgentAudioConfig(StrictAgentsConfigModel):
    voice: NonEmptyStr
    greeting: Path

    _validate_greeting_path = field_validator("greeting", mode="before")(_nonempty_path)

    @field_validator("greeting")
    @classmethod
    def normalize_greeting(cls, value: Path) -> Path:
        return _resolve_runtime_path(value)


class AgentConfig(StrictAgentsConfigModel):
    name: NonEmptyStr
    key: NonEmptyStr
    icon: str = Field(default="", max_length=1)
    persona: NonEmptyStr
    instructions: NonEmptyStr
    permissions: list[AgentPermissionConfig] = Field(default_factory=list)
    audio: AgentAudioConfig
    images: AgentImagesConfig


class AgentsConfig(StrictAgentsConfigModel):
    agents: list[AgentConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_identities(self) -> Self:
        agent_keys = [agent.key.casefold() for agent in self.agents]
        if len(agent_keys) != len(set(agent_keys)):
            raise ValueError("Agent keys must be unique case-insensitively.")

        for agent in self.agents:
            identities = [
                (
                    permission.permission_catalog.context,
                    permission.permission_catalog.key,
                    permission.permission_set.canonical_scope,
                )
                for permission in agent.permissions
            ]
            if len(identities) != len(set(identities)):
                raise ValueError(
                    f"Permission identities must be unique for agent '{agent.key}'."
                )
        return self


_agents_config: AgentsConfig | None = None


def load_agents_config(path: Path = AGENTS_CONFIG_PATH) -> AgentsConfig:
    """Load and fully validate the authoritative agent configuration."""
    raw = path.read_text(encoding="utf-8")
    config = AgentsConfig.model_validate(yaml.safe_load(raw))
    today = datetime.now().date()

    def replace_birthdate(match: re.Match[str]) -> str:
        value = match.group(1).strip()
        try:
            birthdate = date.fromisoformat(value)
        except ValueError:
            previous_locale = locale.setlocale(locale.LC_TIME)
            try:
                locale.setlocale(locale.LC_TIME, "")
                birthdate = datetime.strptime(value, "%x").date()
            except ValueError:
                logger.warning("Invalid birthdate %r in agent instructions", value)
                return match.group(0)
            finally:
                locale.setlocale(locale.LC_TIME, previous_locale)
        age = today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))
        return f"<age>{age}</age>"

    for agent in config.agents:
        agent.instructions = re.sub(r"<birthdate>(.*?)</birthdate>", replace_birthdate, agent.instructions, flags=re.DOTALL)
    return config


def initialize_agents_config(path: Path = AGENTS_CONFIG_PATH) -> AgentsConfig:
    """Load the process-local agent configuration exactly once."""
    global _agents_config
    if _agents_config is None:
        config = load_agents_config(path)
        if not any(agent.key.casefold() == "default" for agent in config.agents):
            raise ValueError("Required agent 'default' is missing.")
        for agent in config.agents:
            try:
                get_voice_name(agent.audio.voice)
            except KeyError as exc:
                raise ValueError(f"Unknown voice '{agent.audio.voice}' for agent '{agent.key}'.") from exc
            for asset in (agent.images.default, *(animation.sprite_set for animation in agent.images.animations)):
                if not asset.is_file():
                    raise ValueError(f"Agent image is missing: {asset}")
        _agents_config = config
    return _agents_config


def get_agents_config() -> AgentsConfig:
    """Return the initialized process-local agent configuration."""
    if _agents_config is None:
        raise RuntimeError("Agent configuration has not been initialized.")
    return _agents_config
