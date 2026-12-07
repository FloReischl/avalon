"""Validated agent and permission configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, field_validator, model_validator


PROJECT_ROOT = Path(__file__).resolve().parents[3]
AGENTS_CONFIG_PATH = Path("~/.avalon/agents.yaml").expanduser()
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _resolve_runtime_path(path: Path) -> Path:
    expanded = path.expanduser()
    if not expanded.is_absolute():
        expanded = PROJECT_ROOT / expanded
    return expanded.resolve()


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


class AgentConfig(StrictAgentsConfigModel):
    name: NonEmptyStr
    key: NonEmptyStr
    icon: str = Field(default="", max_length=1)
    portrait: Path
    persona: NonEmptyStr
    instructions: NonEmptyStr
    permissions: list[AgentPermissionConfig] = Field(default_factory=list)

    @field_validator("portrait", mode="after")
    @classmethod
    def normalize_portrait(cls, value: Path) -> Path:
        return _resolve_runtime_path(value)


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
    return AgentsConfig.model_validate(yaml.safe_load(raw))


def initialize_agents_config(path: Path = AGENTS_CONFIG_PATH) -> AgentsConfig:
    """Load the process-local agent configuration exactly once."""
    global _agents_config
    if _agents_config is None:
        _agents_config = load_agents_config(path)
    return _agents_config


def get_agents_config() -> AgentsConfig:
    """Return the initialized process-local agent configuration."""
    if _agents_config is None:
        raise RuntimeError("Agent configuration has not been initialized.")
    return _agents_config
