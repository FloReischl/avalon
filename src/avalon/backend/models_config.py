"""Administrative per-user configuration of selectable LLMs."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

from avalon.backend.config import LlmConfig


MODELS_CONFIG_PATH = Path("~/.avalon/models.yaml").expanduser()
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class StrictModelsConfigModel(BaseModel):
    """Reject unknown administrative configuration fields."""

    model_config = ConfigDict(extra="forbid")


class ModelConfig(StrictModelsConfigModel):
    """One explicitly configured selectable Ollama model."""

    key: NonEmptyStr
    model: NonEmptyStr
    num_ctx: int = Field(strict=True, gt=0)
    tool_support: bool = Field(strict=True)
    long_term_memory: bool = Field(strict=True)
    visible: bool = Field(strict=True)
    think_mode: StrictBool | Literal["auto"] | None = None

    def to_llm_config(self, base_url: str) -> LlmConfig:
        return LlmConfig(
            key=self.key,
            base_url=base_url,
            model=self.model,
            num_ctx=self.num_ctx,
            tool_support=self.tool_support,
            visible=self.visible,
            think_mode=self.think_mode,
        )


class OllamaServerConfig(StrictModelsConfigModel):
    """One configured Ollama server and its selectable models."""

    key: NonEmptyStr
    base_url: NonEmptyStr
    models: list[ModelConfig] = Field(min_length=1)


class ModelsConfig(StrictModelsConfigModel):
    """Validated administrative LLM catalog."""

    ollama_servers: list[OllamaServerConfig] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_models(self) -> Self:
        keys = [
            model.key
            for server in self.ollama_servers
            for model in server.models
        ]
        if len(keys) != len(set(keys)):
            raise ValueError("Model keys must be unique.")
        if "default" not in keys:
            raise ValueError("Required model 'default' is missing.")
        return self

    @property
    def llm_models(self) -> tuple[LlmConfig, ...]:
        return tuple(
            model.to_llm_config(server.base_url)
            for server in self.ollama_servers
            for model in server.models
        )

    def model_by_key(self, key: str) -> LlmConfig:
        """Resolve a configured model and its server by key."""
        for model in self.llm_models:
            if model.key == key:
                return model
        raise ValueError(f"Model key {key!r} is not configured.")


_models_config: ModelsConfig | None = None


def load_models_config(path: Path = MODELS_CONFIG_PATH) -> ModelsConfig:
    """Load and fully validate one models configuration file."""
    raw = path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw)
    return ModelsConfig.model_validate(data)


def initialize_models_config(path: Path = MODELS_CONFIG_PATH) -> ModelsConfig:
    """Load the process-local models configuration exactly once."""
    global _models_config

    if _models_config is None:
        _models_config = load_models_config(path)
    return _models_config


def get_models_config() -> ModelsConfig:
    """Return the initialized process-local models configuration."""
    if _models_config is None:
        raise RuntimeError("Models configuration has not been initialized.")
    return _models_config
