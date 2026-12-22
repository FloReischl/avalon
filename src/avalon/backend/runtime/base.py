"""Runtime-independent text model contracts."""

from collections.abc import AsyncIterator
from typing import Protocol

from avalon.backend.config import LlmConfig


class ModelRuntime(Protocol):
    """Contract implemented by a local text-generation runtime."""

    async def warm_up(self) -> None:
        ...

    async def generate_text(self, message: str) -> str:
        ...

    async def generate_text_messages(
        self,
        messages: list[dict[str, str]],
        *,
        think_mode: bool | None = None,
        output_json_schema: dict[str, object] | None = None,
    ) -> str:
        ...

    def generate_text_stream(
        self,
        messages: list[dict[str, str]],
        *,
        think: bool | None = None,
        model: LlmConfig | None = None,
        response_schema: dict | None = None,
    ) -> AsyncIterator[str]:
        ...
