from typing import Literal

from ._base import McpClientBase


class ContentClient(McpClientBase):
    async def create_audio(self, content: str, output_file: str, voice: Literal["default", "annett", "gabriele", "josie", "dorothea", "manfred", "peter", "fast", "podcast", "carina"] = "default", *, timeout: float | None = None) -> None:
        await self._empty("content.create-audio", {"content": content, "output_file": output_file, "voice": voice}, timeout=timeout)
