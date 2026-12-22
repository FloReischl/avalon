"""Contracts for FIFO inference ownership and deferred work."""

import asyncio
from types import SimpleNamespace

import pytest

from avalon.backend.services.inference_queue import InferenceQueue
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.backend.main import AgentBearerMiddleware, InferenceQueueMiddleware
import avalon.backend.main as main_module
import avalon.backend.mcp.server as mcp_server_module
from avalon.backend.mcp.security import bearer_token_for_agent, current_invocation_id
from avalon.backend.mcp.server import AuthorizedMcpServer
from avalon.backend.services.chat import ChatService, ChatTurn


@pytest.mark.asyncio
async def test_waiting_turn_starts_after_deferred_operations_in_fifo_order():
    queue = InferenceQueue()
    events = []
    first, owner = await queue.acquire()

    async def deferred():
        events.append("deferred")

    first.defer(deferred)

    async def waiting(name):
        turn, is_owner = await queue.acquire()
        events.append(name)
        queue.release(turn, is_owner)

    second = asyncio.create_task(waiting("second"))
    await asyncio.sleep(0)
    third = asyncio.create_task(waiting("third"))
    await asyncio.sleep(0)
    await first.finish()
    queue.release(first, owner)
    await asyncio.gather(second, third)

    assert events == ["deferred", "second", "third"]


@pytest.mark.asyncio
async def test_only_matching_invocation_can_join_active_turn():
    queue = InferenceQueue()
    first, owner = await queue.acquire()
    nested, nested_owner = await queue.acquire(first.invocation_id)
    assert nested is first
    assert not nested_owner
    queue.release(nested, nested_owner)

    waiting = asyncio.create_task(queue.acquire("unrelated"))
    await asyncio.sleep(0)
    assert not waiting.done()
    queue.release(first, owner)
    second, second_owner = await waiting
    assert second is not first
    queue.release(second, second_owner)


@pytest.mark.asyncio
async def test_cancelled_waiter_does_not_block_next_turn():
    queue = InferenceQueue()
    first, owner = await queue.acquire()
    waiting = asyncio.create_task(queue.acquire())
    await asyncio.sleep(0)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    queue.release(first, owner)
    turn, is_owner = await asyncio.wait_for(queue.acquire(), 1)
    queue.release(turn, is_owner)


@pytest.mark.asyncio
async def test_response_finishes_before_deferred_and_next_request(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    events = []
    deferred_started = asyncio.Event()
    release_deferred = asyncio.Event()

    async def app(scope, receive, send):
        await receive()
        name = scope["name"]
        events.append(name)
        if name == "first":
            async def deferred():
                events.append("deferred")
                deferred_started.set()
                await release_deferred.wait()
            current_inference_turn.get().defer(deferred)
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    middleware = InferenceQueueMiddleware(app)

    async def run(name):
        incoming = asyncio.Queue()
        await incoming.put({"type": "http.request", "body": b"{}"})
        async def send(message):
            events.append(name + " response")
        await middleware({"type": "http", "method": "POST", "path": "/api/v1/chat", "headers": [], "name": name}, incoming.get, send)

    first = asyncio.create_task(run("first"))
    await deferred_started.wait()
    second = asyncio.create_task(run("second"))
    await asyncio.sleep(0)
    assert events == ["first", "first response", "deferred"]
    release_deferred.set()
    await asyncio.gather(first, second)
    assert events == ["first", "first response", "deferred", "second", "second response"]


@pytest.mark.asyncio
async def test_disconnected_waiting_request_is_removed(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    first, owner = await queue.acquire()
    incoming = asyncio.Queue()
    await incoming.put({"type": "http.request", "body": b"{}"})
    called = False

    async def app(scope, receive, send):
        nonlocal called
        called = True

    middleware = InferenceQueueMiddleware(app)
    request = asyncio.create_task(middleware(
        {"type": "http", "method": "POST", "path": "/api/v1/chat", "headers": []},
        incoming.get, lambda message: None,
    ))
    await asyncio.sleep(0)
    await incoming.put({"type": "http.disconnect"})
    await asyncio.wait_for(request, 1)
    queue.release(first, owner)
    assert not called
    next_turn, next_owner = await asyncio.wait_for(queue.acquire(), 1)
    queue.release(next_turn, next_owner)


@pytest.mark.asyncio
async def test_cancelled_running_chat_releases_queue(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    incoming = asyncio.Queue()
    await incoming.put({"type": "http.request", "body": b"{}"})
    started = asyncio.Event()
    stopped = asyncio.Event()
    deferred_finished = asyncio.Event()

    async def app(scope, receive, send):
        await receive()
        async def deferred():
            deferred_finished.set()
        current_inference_turn.get().defer(deferred)
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    request = asyncio.create_task(InferenceQueueMiddleware(app)(
        {"type": "http", "method": "POST", "path": "/api/v1/chat", "headers": []},
        incoming.get, lambda message: None,
    ))
    await started.wait()
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    assert stopped.is_set()
    assert deferred_finished.is_set()
    turn, owner = await asyncio.wait_for(queue.acquire(), 1)
    queue.release(turn, owner)


@pytest.mark.asyncio
async def test_nested_llm_request_uses_existing_invocation(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    first, owner = await queue.acquire()
    incoming = asyncio.Queue()
    await incoming.put({"type": "http.request", "body": b"{}"})
    observed = []

    async def app(scope, receive, send):
        await receive()
        observed.append(current_inference_turn.get())

    middleware = InferenceQueueMiddleware(app)
    await asyncio.wait_for(middleware({
        "type": "http", "method": "POST", "path": "/api/v1/llm/text",
        "headers": [(b"x-avalon-invocation-id", first.invocation_id.encode())],
    }, incoming.get, lambda message: None), 1)
    assert observed == [first]
    queue.release(first, owner)


@pytest.mark.asyncio
async def test_mcp_call_and_workflow_llm_join_same_main_turn(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)
    main_turn, owner = await queue.acquire()
    token = current_invocation_id.set(main_turn.invocation_id)
    seen = []

    async def llm_app(scope, receive, send):
        await receive()
        seen.append(current_inference_turn.get())

    async def capability(name, arguments, context):
        seen.append(current_inference_turn.get())
        incoming = asyncio.Queue()
        await incoming.put({"type": "http.request", "body": b"{}"})
        await InferenceQueueMiddleware(llm_app)({
            "type": "http", "method": "POST", "path": "/api/v1/llm/text",
            "headers": [(b"x-avalon-invocation-id", main_turn.invocation_id.encode())],
        }, incoming.get, lambda message: None)
        return "ok"

    server = AuthorizedMcpServer("test")
    monkeypatch.setattr(server, "_call_tool_authorized", capability)
    try:
        assert await asyncio.wait_for(server.call_tool("workflow.execute", {}), 1) == "ok"
        assert seen == [main_turn, main_turn]
    finally:
        current_invocation_id.reset(token)
        queue.release(main_turn, owner)


@pytest.mark.asyncio
async def test_chat_finalization_preserves_deferred_registration_order(monkeypatch):
    events = []

    class Compression:
        async def compress_if_needed(self, chat_id):
            events.append("compression")

    service = ChatService(object(), object(), compression_service=Compression())

    async def title(chat_id):
        events.append("title")

    async def summary():
        events.append("summary")

    monkeypatch.setattr(service, "_try_auto_title", title)
    queue = InferenceQueue()
    inference_turn, owner = await queue.acquire()
    inference_turn.defer(summary)
    token = current_inference_turn.set(inference_turn)
    try:
        await service.finalize_turn(ChatTurn(chat_id=42, messages=[]))
        assert events == []
        await inference_turn.finish()
        assert events == ["summary", "compression", "title"]
    finally:
        current_inference_turn.reset(token)
        queue.release(inference_turn, owner)


@pytest.mark.asyncio
async def test_direct_mcp_response_precedes_deferred_work(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(main_module, "inference_queue", queue)
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)
    events = []
    server = AuthorizedMcpServer("test")

    async def capability(name, arguments, context):
        async def deferred():
            events.append("deferred")
        current_inference_turn.get().defer(deferred)
        return "ok"

    monkeypatch.setattr(server, "_call_tool_authorized", capability)

    async def app(scope, receive, send):
        request = SimpleNamespace(headers={}, scope=scope)
        context = SimpleNamespace(request_context=SimpleNamespace(request=request))
        assert await server.call_tool("web.httpx_fetch", {}, context) == "ok"
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def send(message):
        if message["type"] == "http.response.body":
            events.append("response")

    scope = {
        "type": "http", "method": "POST", "path": "/mcp",
        "headers": [(b"authorization", f"Bearer {bearer_token_for_agent(1)}".encode())],
    }
    await AgentBearerMiddleware(app)(scope, None, send)
    assert events == ["response", "deferred"]
    turn, owner = await asyncio.wait_for(queue.acquire(), 1)
    queue.release(turn, owner)


@pytest.mark.asyncio
async def test_failed_mcp_call_completes_registered_work_and_releases_queue(monkeypatch):
    queue = InferenceQueue()
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)
    completed = []
    server = AuthorizedMcpServer("test")

    async def capability(name, arguments, context):
        async def deferred():
            completed.append("done")
        current_inference_turn.get().defer(deferred)
        raise RuntimeError("tool failed")

    monkeypatch.setattr(server, "_call_tool_authorized", capability)
    with pytest.raises(RuntimeError, match="tool failed"):
        await server.call_tool("web.httpx_fetch", {})
    assert completed == ["done"]
    turn, owner = await asyncio.wait_for(queue.acquire(), 1)
    queue.release(turn, owner)
