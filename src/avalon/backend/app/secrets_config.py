"""Process-local configuration for confidential backend credentials."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError


SECRETS_CONFIG_PATH = Path("~/.avalon/security/secrets.json").expanduser()

NonEmptyStr = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class TavilySecretsConfig(BaseModel):
    """Credentials required for the Tavily integration."""

    model_config = ConfigDict(extra="allow")

    api_key: NonEmptyStr = Field(alias="api-key")


class SecretsConfig(BaseModel):
    """Validated backend secrets."""

    model_config = ConfigDict(extra="allow")

    tavily: TavilySecretsConfig


_secrets_config: SecretsConfig | None = None


def load_secrets_config(path: Path = SECRETS_CONFIG_PATH) -> SecretsConfig:
    """Load and fully validate one secrets configuration file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in secrets configuration {path}: {error.msg}") from error
    try:
        return SecretsConfig.model_validate(data)
    except ValidationError as error:
        fields = ", ".join(
            ".".join(str(part) for part in item["loc"])
            for item in error.errors()
        )
        raise ValueError(
            f"Invalid secrets configuration {path}; invalid or missing fields: {fields}"
        ) from None


def initialize_secrets_config(path: Path = SECRETS_CONFIG_PATH) -> SecretsConfig:
    """Load the process-local secrets configuration exactly once."""
    global _secrets_config

    if _secrets_config is None:
        _secrets_config = load_secrets_config(path)
    return _secrets_config


def get_secrets_config() -> SecretsConfig:
    """Return the initialized process-local secrets configuration."""
    if _secrets_config is None:
        raise RuntimeError("Secrets configuration has not been initialized.")
    return _secrets_config
