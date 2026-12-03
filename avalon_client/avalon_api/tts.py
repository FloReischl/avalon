from app.api.schemas import TtsPlaybackEndedRequest, TtsRequest

from ._base import ApiClientBase


class TtsClient(ApiClientBase):
    async def synthesize(self, request: TtsRequest, *, timeout: float | None = None) -> bytes:
        return await self._bytes_post(path="tts", body=request, timeout=timeout)

    async def playback_ended(
        self, request: TtsPlaybackEndedRequest, *, timeout: float | None = None
    ) -> None:
        await self._empty(method="post", path="tts/playback-ended", body=request, timeout=timeout)
