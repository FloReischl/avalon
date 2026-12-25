"""Text-chat streaming endpoint."""

import json
from dataclasses import replace
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from avalon.shared.api_schemas import ChatRequest
from avalon.backend.api.schemas import ChatStreamingResponse
from avalon.backend.commands.factory import build_command_registry
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.persistence.database import (
    create_database_engine,
    create_session_factory,
)
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.services.chat import (
    ChatCompressionFailedError,
    ChatAgentUnavailableError,
    ChatNotFoundError,
    ChatService,
    ChatTurn,
)
from avalon.backend.mcp.client import HttpMcpToolClient
from avalon.backend.services.tool_runner import ToolRunner
from avalon.backend.services.chat_operations import ChatOperation, chat_operations
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.backend.state import get_avalon_state
from avalon.backend.state import get_audio_call_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


async def get_chat_service(request: ChatRequest):
    """Create the text-chat service for one request."""
    engine = create_database_engine()
    repository = ChatRepository(create_session_factory(engine))

    try:
        state = get_avalon_state()
        model = state.get_llm(request.model_key) if request.model_key is not None else state.current_llm
        if model is None:
            raise HTTPException(status_code=400, detail=f"Unknown LLM: '{request.model_key}'.")
        think_support = await OllamaRuntime().get_think_support(model) if request.model_key is not None else state.think_support
        runtime = OllamaRuntime(model=model, think_support=think_support, use_model_think_default=False)
        turn = current_inference_turn.get()
        if turn is not None:
            turn.runtime = runtime
            turn.think_mode = None if request.think_mode == "auto" else request.think_mode
        tool_runner = (
            ToolRunner(runtime, HttpMcpToolClient, repository)
            if model.tool_support
            else None
        )
        yield ChatService(
            runtime,
            repository,
            build_command_registry(state, repository),
            tool_runner=tool_runner,
            agents=state.agents,
            model_key_provider=lambda: model.key,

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
        call_state = get_audio_call_state()
        status = call_state.get_status()
        if status.active and status.chat_id == turn.chat_id:
            await service.finalize_turn(turn, generate_title=False)
        else:
            await service.finalize_turn(turn)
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
            return service.start_turn(
                request.chat_id, message, request.agent_key,
                think_mode=request.think_mode,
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
