from ._base import McpClientBase


class FileClient(McpClientBase):
    async def copy(self, source: str, destination: str, *, timeout: float | None = None) -> None:
        await self._empty("file.copy", {"source": source, "destination": destination}, timeout=timeout)
