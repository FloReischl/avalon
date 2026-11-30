"""Text-chat streaming endpoint."""

import json
from dataclasses import replace
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.schemas import ChatRequest
from app.commands.factory import build_command_registry
from app.persistence.chat_repository import ChatRepository
from app.persistence.authorization_repository import AuthorizationRepository
from app.persistence.database import (
    create_database_engine,
    create_session_factory,
)
from app.runtime.ollama import OllamaRuntime
from app.services.chat import (
    ChatCompressionFailedError,
    ChatAgentUnavailableError,
    ChatNotFoundError,
    ChatService,
    ChatTurn,
)
from app.mcp.client import HttpMcpToolClient
from app.services.tool_runner import ToolRunner
from app.services.chat_operations import ChatOperation, chat_operations
from app.state import get_avalon_state
from app.state import get_audio_call_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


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


def get_chat_service():
    """Create the text-chat service for one request."""
    engine = create_database_engine()
    repository = ChatRepository(create_session_factory(engine))

    try:
        state = get_avalon_state()
        tool_runner = (
            ToolRunner(OllamaRuntime(), HttpMcpToolClient, repository)
            if state.current_llm.tool_support
            else None
        )
        yield ChatService(
            OllamaRuntime(),
            repository,
            build_command_registry(state, repository),
            tool_runner=tool_runner,
            agents=state.agents,

        )
    finally:
        engine.dispose()


def format_sse_event(event: str, data: dict[str, str]) -> str:
    """Format one Avalon server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def stream_chat_response(
    service: ChatService,
    turn: ChatTurn,
    operation_chat_id: int | None = None,
    operation: ChatOperation | None = None,
) -> AsyncIterator[str]:
    """Translate one persistent chat turn into the Avalon SSE protocol."""
    try:
        yield format_sse_event("chat", {"id": str(turn.chat_id)})

        response_text = ""
        try:
            async for chunk in service.stream_response(turn):
                response_text += chunk
                yield format_sse_event("chunk", {"text": chunk})
        except Exception as exc:
            logger.error("[chat] response stream failed: %s", exc)
            service.persist_stream_error(turn, exc)
            yield format_sse_event("error", {})
            return

        yield format_sse_event("done", {})
        await service.finalize_turn(turn)
        call_state = get_audio_call_state()
        status = call_state.get_status()
        if status.active and status.chat_id == turn.chat_id:
            call_state.queue_speech(response_text)
    finally:
        if operation is not None:
            operation.release()
        elif operation_chat_id is not None:
            chat_operations.release(operation_chat_id)


@router.post("")
async def create_chat_response(
    request: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> StreamingResponse:
    """Persist and stream one text-chat turn as Avalon SSE events."""
    operation_chat_id = request.chat_id
    operation: ChatOperation | None = None
    if operation_chat_id is not None:
        operation = chat_operations.try_acquire_operation(operation_chat_id)
        if operation is None:
            raise HTTPException(status_code=409, detail="Chat has an active operation.")
    try:
        message = request.message.strip()
        def start_turn() -> ChatTurn:
            return (
                service.start_turn(request.chat_id, message, request.agent_key)
                if request.agent_key is not None
                else service.start_turn(request.chat_id, message)
            )

        if operation_chat_id is None:
            turn, operation = chat_operations.create_and_acquire_operation(
                start_turn,
                lambda created_turn: created_turn.chat_id,
            )
            operation_chat_id = turn.chat_id
        else:
            turn = start_turn()
    except ChatNotFoundError as exc:
        if operation is not None:
            operation.release()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ChatCompressionFailedError as exc:
        if operation is not None:
            operation.release()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ChatAgentUnavailableError as exc:
        if operation is not None:
            operation.release()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        if operation is not None:
            operation.release()
        raise

    call_status = get_audio_call_state().get_status()
    turn = replace(turn, think_mode=request.think_mode)
    if call_status.active and call_status.chat_id == turn.chat_id:
        get_audio_call_state().set_turn_active(True)

    assert operation is not None
    return ChatStreamingResponse(
        stream_chat_response(service, turn, operation=operation),
        media_type="text/event-stream",
        operation=operation,
    )
