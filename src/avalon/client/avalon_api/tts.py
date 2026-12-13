from collections.abc import AsyncIterator
import struct

from .schemas import TtsPlaybackEndedRequest, TtsRequest

from ._base import ApiClientBase


class TtsClient(ApiClientBase):
    async def synthesize(self, request: TtsRequest, *, timeout: float | None = None) -> bytes:
        return await self._bytes_post(path="tts", body=request, timeout=timeout)

    async def synthesize_streaming(self, request: TtsRequest, *, timeout: float | None = None) -> AsyncIterator[bytes]:
        """Yield WAV chunks and end the playback lifecycle when consumption stops.

        Close the iterator explicitly if it is not consumed to completion.
        """
        response = await self._http.request_api(
            sub_path="tts/streaming", method="post", json=self._body(request), timeout=timeout, stream=True
        )
        playback_id = response.headers.get("X-Avalon-TTS-Playback-ID")
        iterator = response.aiter_bytes()
        buffer = bytearray()

        async def read_exact(size: int) -> bytes:
            while len(buffer) < size:
                try:
                    buffer.extend(await anext(iterator))
                except StopAsyncIteration:
                    raise RuntimeError("TTS stream ended unexpectedly.") from None
            data = bytes(buffer[:size])
            del buffer[:size]
            return data

        try:
            while True:
                size = struct.unpack("!I", await read_exact(4))[0]
                if size == 0:
                    return
                if size == 0xFFFFFFFF:
                    length = struct.unpack("!I", await read_exact(4))[0]
                    detail = (await read_exact(length)).decode("utf-8", errors="replace")
                    raise RuntimeError(detail)
                yield await read_exact(size)
        finally:
            await response.aclose()
            if playback_id is not None:
                await self.playback_ended(TtsPlaybackEndedRequest(playback_id=playback_id), timeout=timeout)

    async def playback_ended(
        self, request: TtsPlaybackEndedRequest, *, timeout: float | None = None
    ) -> None:
        await self._empty(method="post", path="tts/playback-ended", body=request, timeout=timeout)
