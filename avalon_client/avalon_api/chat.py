from collections.abc import AsyncIterator

from app.api.schemas import ChatRequest

from ._base import ApiClientBase


class ChatClient(ApiClientBase):
    async def create_response(
        self, request: ChatRequest, *, timeout: float | None = None
    ) -> AsyncIterator[bytes]:
        async for chunk in self._stream_post(path="chat", body=request, timeout=timeout):
            yield chunk
