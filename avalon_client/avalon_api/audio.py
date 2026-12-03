from collections.abc import AsyncIterator

from app.api.schemas import (
    AudioCallStartRequest,
    AudioCallStatusResponse,
    AudioResponseRequest,
)

from ._base import ApiClientBase


class AudioClient(ApiClientBase):
    async def end_call(self, *, timeout: float | None = None) -> AudioCallStatusResponse:
        return await self._model(
            AudioCallStatusResponse, method="post", path="audio/call/end", timeout=timeout
        )

    async def consume_call_speech(self, *, timeout: float | None = None) -> dict:
        return await self._json(
            method="post", path="audio/call/speech/consume", timeout=timeout
        )

    async def start_call(
        self, request: AudioCallStartRequest, *, timeout: float | None = None
    ) -> AudioCallStatusResponse:
        return await self._model(
            AudioCallStatusResponse,
            method="post",
            path="audio/call/start",
            body=request,
            timeout=timeout,
        )

    async def get_call_status(
        self, *, timeout: float | None = None
    ) -> AudioCallStatusResponse:
        return await self._model(
            AudioCallStatusResponse, method="get", path="audio/call/status", timeout=timeout
        )

    async def complete_call_turn(
        self, *, timeout: float | None = None
    ) -> AudioCallStatusResponse:
        return await self._model(
            AudioCallStatusResponse,
            method="post",
            path="audio/call/turn/complete",
            timeout=timeout,
        )

    async def create_dialog_turn(
        self, request: AudioResponseRequest, *, timeout: float | None = None
    ) -> AsyncIterator[bytes]:
        async for chunk in self._stream_post(
            path="audio/dialog/turn", body=request, timeout=timeout
        ):
            yield chunk

    async def abort_recording(self, *, timeout: float | None = None) -> None:
        await self._empty(method="post", path="audio/recording/abort", timeout=timeout)

    async def start_recording(self, *, timeout: float | None = None) -> None:
        await self._empty(method="post", path="audio/recording/start", timeout=timeout)

    async def stop_recording(
        self, request: AudioResponseRequest, *, timeout: float | None = None
    ) -> AsyncIterator[bytes]:
        async for chunk in self._stream_post(
            path="audio/recording/stop", body=request, timeout=timeout
        ):
            yield chunk
