"""Backend streaming response and shared API schemas."""

from fastapi.responses import StreamingResponse
from avalon.backend.services.chat_operations import ChatOperation


class ChatStreamingResponse(StreamingResponse):
    """Release a chat operation even when ASGI stops the response early."""

    def __init__(self, *args, operation: ChatOperation, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._operation = operation

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._operation.release()


