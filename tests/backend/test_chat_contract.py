import asyncio
from collections.abc import AsyncIterator

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from starlette.requests import ClientDisconnect

from avalon.backend.api.routes import chat as chat_route
from avalon.backend.api.routes.chat import (
    create_chat_response,
    get_chat_service,
    stream_chat_response,
)
from avalon.shared.api_schemas import ChatRequest
from avalon.backend.main import create_app
from avalon.backend.mcp.security import bearer_token_for_agent
from avalon.backend.config import LlmConfig
from avalon.backend.services.chat import (
    ChatCompressionFailedError,
    ChatNotFoundError,
    ChatTurn,
)
from avalon.backend.services.chat_operations import ChatOperationRegistry
from avalon.backend.services.inference_queue import InferenceTurn, current_inference_turn


class FakeChatService:
    def __init__(
        self,
        chunks: list[str] | None = None,
        error: RuntimeError | None = None,
        chat_id: int = 42,
    ) -> None:
        self._chunks = chunks or []
        self._error = error
        self._chat_id = chat_id

    def start_turn(
        self,
        chat_id: int | None,
        message: str,
        agent_key: str | None = None,
        *, think_mode: bool | None = None,
    ) -> ChatTurn:
        del message

        if chat_id == 999:
            raise ChatNotFoundError("Chat 999 does not exist.")
        if chat_id == 998:
            raise ChatCompressionFailedError("chat_context_compression_failed")

        return ChatTurn(
            chat_id=chat_id or self._chat_id,
            messages=[{"role": "user", "content": "Hallo"}],
        )

    async def stream_response(
        self,
        turn: ChatTurn,
    ) -> AsyncIterator[str]:
        del turn

        for chunk in self._chunks:
            yield chunk

        if self._error is not None:
            raise self._error

    async def finalize_turn(self, turn: ChatTurn) -> None:
        """Accept optional post-response finalization."""
        del turn

    def persist_stream_error(self, turn: ChatTurn, error: Exception) -> None:
        del turn, error


@pytest.mark.parametrize(
    ("tool_support", "has_tool_runner"),
    [(False, False), (True, True)],
)
@pytest.mark.asyncio
async def test_chat_service_creates_tool_runner_only_for_tool_capable_llm(
    monkeypatch: pytest.MonkeyPatch,
    tool_support: bool,
    has_tool_runner: bool,
) -> None:
    disposed = False

    class FakeEngine:
        def dispose(self) -> None:
            nonlocal disposed
            disposed = True

    state = type(
        "State",
        (),
        {
            "current_llm": LlmConfig(
                "test", "http://notebook:11434", "example:model", 32768,
                tool_support=tool_support,
            ),
            "current_avatar": None,
            "agents": (),
            "think_support": False,
        },
    )()

    monkeypatch.setattr(chat_route, "create_database_engine", lambda: FakeEngine())
    monkeypatch.setattr(chat_route, "create_session_factory", lambda engine: object())
    monkeypatch.setattr(chat_route, "ChatRepository", lambda factory: object())
    monkeypatch.setattr(chat_route, "get_avalon_state", lambda: state)
    command_registry = object()
    monkeypatch.setattr(
        chat_route,
        "build_command_registry",
        lambda state, repository: command_registry,
    )

    service_factory = chat_route.get_chat_service(ChatRequest(message="hello"))
    service = await anext(service_factory)

    assert (service._tool_runner is not None) is has_tool_runner
    assert service._command_registry is command_registry
    assert service._compression_service.__class__.__name__ == "ContextCompressionService"

    await service_factory.aclose()
    assert disposed is True


@pytest.mark.asyncio
async def test_chat_service_uses_requested_model_without_changing_global_state(monkeypatch: pytest.MonkeyPatch) -> None:
    default = LlmConfig("default", "http://default", "default", 4096, tool_support=False)
    selected = LlmConfig("selected", "http://selected", "selected", 4096, tool_support=True)
    state = type("State", (), {
        "current_llm": default, "agents": (),
        "get_llm": lambda self, key: selected if key == "selected" else None,
    })()
    class Engine:
        def dispose(self):
            pass
    async def supports_thinking(self, model):
        assert model is selected
        return True
    monkeypatch.setattr(chat_route, "create_database_engine", Engine)
    monkeypatch.setattr(chat_route, "create_session_factory", lambda engine: object())
    monkeypatch.setattr(chat_route, "ChatRepository", lambda factory: object())
    monkeypatch.setattr(chat_route, "get_avalon_state", lambda: state)
    monkeypatch.setattr(chat_route, "build_command_registry", lambda state, repository: object())
    monkeypatch.setattr(chat_route.OllamaRuntime, "get_think_support", supports_thinking)
    factory = chat_route.get_chat_service(ChatRequest(message="hello", model_key="selected", think_mode=False))
    turn = InferenceTurn("turn")
    token = current_inference_turn.set(turn)
    try:
        service = await anext(factory)
        assert service._runtime._model is selected
        assert service._runtime._think_parameter(False) == {"think": False}
        assert service._runtime._think_parameter(None) == {}
        assert service._model_key_provider() == "selected"
        assert service._tool_runner is not None
        assert state.current_llm is default
        assert turn.runtime is service._runtime
        assert turn.think_mode is False
        await factory.aclose()
    finally:
        current_inference_turn.reset(token)


def post_chat(
    payload: dict,
    service: FakeChatService | None = None,
):
    async def request_chat():
        application = create_app()

        if service is not None:
            application.dependency_overrides[get_chat_service] = lambda: service

        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(
                "/api/v1/chat",
                json=payload,
                headers={"Authorization": f"Bearer {bearer_token_for_agent(1)}"},
            )

    return asyncio.run(request_chat())


def test_chat_streams_chat_id_chunks_and_done_event() -> None:
    response = post_chat(
        {"message": "Hallo"},
        FakeChatService(["Hallo ", "Flo"]),
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text == (
        'event: chat\ndata: {"id": "42"}\n\n'
        'event: chunk\ndata: {"text": "Hallo "}\n\n'
        'event: chunk\ndata: {"text": "Flo"}\n\n'
        "event: done\ndata: {}\n\n"
    )


@pytest.mark.asyncio
async def test_first_chat_turn_reserves_created_chat_until_stream_finishes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ChatOperationRegistry()
    monkeypatch.setattr(chat_route, "chat_operations", registry)

    response = await create_chat_response(
        ChatRequest(message="Hallo"),
        FakeChatService(["Antwort"]),  # type: ignore[arg-type]
    )

    assert not registry.try_acquire(42)
    assert [event async for event in response.body_iterator]
    assert registry.try_acquire(42)
    registry.release(42)


@pytest.mark.asyncio
async def test_chat_response_keeps_lock_until_asgi_stream_finishes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ChatOperationRegistry()
    monkeypatch.setattr(chat_route, "chat_operations", registry)
    response = await create_chat_response(
        ChatRequest(chat_id=42, message="Hallo"),
        FakeChatService(["Antwort"]),  # type: ignore[arg-type]
    )
    stream_started = asyncio.Event()
    finish_stream = asyncio.Event()

    async def receive() -> dict:
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.start":
            stream_started.set()
            await finish_stream.wait()

    task = asyncio.create_task(
        response(
            {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}},
            receive,
            send,
        )
    )
    await stream_started.wait()
    assert not registry.try_acquire(42)

    finish_stream.set()
    await task
    assert registry.try_acquire(42)
    registry.release(42)


@pytest.mark.asyncio
async def test_chat_response_releases_lock_after_asgi_client_disconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ChatOperationRegistry()
    monkeypatch.setattr(chat_route, "chat_operations", registry)
    response = await create_chat_response(
        ChatRequest(chat_id=42, message="Hallo"),
        FakeChatService(["Antwort"]),  # type: ignore[arg-type]
    )

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.body" and message.get("body"):
            raise OSError("client disconnected")

    with pytest.raises(ClientDisconnect):
        await response(
            {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}},
            receive,
            send,
        )

    assert registry.try_acquire(42)
    registry.release(42)

def test_chat_streams_command_response_as_regular_chunk() -> None:
    class CommandChatService(FakeChatService):
        def start_turn(
            self,
            chat_id: int | None,
            message: str,
            agent_key: str | None = None,
            *, think_mode: bool | None = None,
        ) -> ChatTurn:
            del message
            return ChatTurn(
                chat_id=chat_id or 42,
                messages=[],
                command_response="ok",
            )

        async def stream_response(
            self,
            turn: ChatTurn,
        ) -> AsyncIterator[str]:
            assert turn.command_response is not None
            yield turn.command_response

    response = post_chat(
        {"message": "/test echo payload"},
        CommandChatService(),
    )

    assert response.status_code == 200
    assert response.text == (
        'event: chat\ndata: {"id": "42"}\n\n'
        'event: chunk\ndata: {"text": "ok"}\n\n'
        "event: done\ndata: {}\n\n"
    )


def test_chat_continues_existing_chat() -> None:
    response = post_chat(
        {"chat_id": 7, "message": "Weiter"},
        FakeChatService(["Antwort"]),
    )

    assert response.status_code == 200
    assert response.text.startswith(
        'event: chat\ndata: {"id": "7"}\n\n'
    )


def test_chat_streams_error_event_without_done() -> None:
    response = post_chat(
        {"message": "Hallo"},
        FakeChatService(
            ["Hallo"],
            RuntimeError("runtime failed"),
        ),
    )

    assert response.status_code == 200
    assert response.text == (
        'event: chat\ndata: {"id": "42"}\n\n'
        'event: chunk\ndata: {"text": "Hallo"}\n\n'
        "event: error\ndata: {}\n\n"
    )


def test_chat_rejects_empty_message() -> None:
    response = post_chat({"message": ""}, FakeChatService())

    assert response.status_code == 422


def test_chat_rejects_unknown_chat() -> None:
    response = post_chat(
        {"chat_id": 999, "message": "Hallo"},
        FakeChatService(),
    )

    assert response.status_code == 404


def test_chat_rejects_terminal_compression_failure() -> None:
    async def request() -> None:
        with pytest.raises(HTTPException) as error:
            await create_chat_response(
                ChatRequest(chat_id=998, message="Weiter"),
                FakeChatService(),  # type: ignore[arg-type]
            )
        assert error.value.status_code == 409
        assert error.value.detail == "chat_context_compression_failed"

    asyncio.run(request())


@pytest.mark.asyncio
async def test_chat_stream_propagates_cancellation() -> None:
    started = asyncio.Event()

    class BlockingChatService:
        async def stream_response(
            self,
            turn: ChatTurn,
        ) -> AsyncIterator[str]:
            del turn
            yield "Hallo"
            started.set()
            await asyncio.Event().wait()

    turn = ChatTurn(
        chat_id=42,
        messages=[{"role": "user", "content": "Hallo"}],
    )
    stream = stream_chat_response(BlockingChatService(), turn)

    first_event = await anext(stream)
    assert first_event == 'event: chat\ndata: {"id": "42"}\n\n'

    second_event = await anext(stream)
    assert second_event == 'event: chunk\ndata: {"text": "Hallo"}\n\n'

    task = asyncio.create_task(anext(stream))
    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
