from ._base import McpClientBase


class MusicClient(McpClientBase):
    async def play_tracks(self, track_ids: list[int], *, timeout: float | None = None) -> None:
        await self._empty("music.play_tracks", {"track_ids": track_ids}, timeout=timeout)
