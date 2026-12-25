import asyncio
import json
import struct

import httpx
import pytest
from pydantic import ValidationError

from avalon.client import AvalonClient
from avalon.client.avalon_api.schemas import (
    AgentResponse,
    LlmTextRequest,
    AudioResponseRequest,
    ChatRequest,
    RenameChatRequest,
    ScheduledTaskRequest,
    TtsRequest,
    WorkflowAgentMessageRequest,
    WorkflowConfirmationRequest,
    WorkflowRuntimeUpdateRequest,
)


def run(coro):
    return asyncio.run(coro)


def mock_transport(handler):
    async def handle(request):
        if request.url.path == "/api/v1/ui/token" and not request.url.params.get("agent_id") and request.url.params.get("agent_key") == "test-agent":
            return httpx.Response(200, json={"agentBearerToken": "test-token"})
        return await handler(request)

    return httpx.MockTransport(handle)


def test_llm_client_sends_output_json_schema():
    schema = {"type": "object", "properties": {"name": {"type": "string"}}}

    async def handler(request):
        assert request.url.path == "/api/v1/llm/text"
        assert json.loads(request.content) == {
            "messages": [{"role": "user", "content": "Name?"}],
            "output_json_schema": schema,
        }
        return httpx.Response(200, json={"content": '{"name":"Avalon"}'})

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        try:
            response = await client.api.llm.generate_text(LlmTextRequest(
                messages=[{"role": "user", "content": "Name?"}],
                output_json_schema=schema,
            ))
            assert response.content == '{"name":"Avalon"}'
        finally:
            await client.close()

    run(exercise())


def test_tts_stream_reads_fragmented_frames_and_releases_playback():
    seen = []
    payload = struct.pack("!I", 3) + b"one" + struct.pack("!I", 3) + b"two" + struct.pack("!I", 0)

    class Blocks(httpx.AsyncByteStream):
        async def __aiter__(self):
            for byte in payload:
                yield bytes([byte])

    async def handler(request):
        seen.append(request)
        if request.url.path.endswith("/streaming"):
            return httpx.Response(200, headers={"X-Avalon-TTS-Playback-ID": "abc"}, stream=Blocks())
        return httpx.Response(204)

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        assert [chunk async for chunk in client.api.tts.synthesize_streaming(TtsRequest(text="Hallo"))] == [b"one", b"two"]
        await client.close()

    run(exercise())
    assert seen[0].url.path == "/api/v1/tts/streaming"
    assert seen[1].url.path == "/api/v1/tts/playback-ended"
    assert json.loads(seen[1].content) == {"playback_id": "abc"}


def test_tts_stream_error_is_reported_after_received_audio():
    detail = b"model failed"
    payload = struct.pack("!I", 3) + b"one" + struct.pack("!II", 0xffffffff, len(detail)) + detail
    seen = []

    async def handler(request):
        seen.append(request.url.path)
        if request.url.path.endswith("/streaming"):
            return httpx.Response(200, headers={"X-Avalon-TTS-Playback-ID": "abc"}, content=payload)
        return httpx.Response(204)

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        received = []
        with pytest.raises(RuntimeError, match="model failed"):
            async for chunk in client.api.tts.synthesize_streaming(TtsRequest(text="Hallo")):
                received.append(chunk)
        assert received == [b"one"]
        await client.close()

    run(exercise())
    assert seen[-1] == "/api/v1/tts/playback-ended"


def test_typed_api_methods_send_paths_parameters_and_models():
    seen = []

    async def handler(request):
        seen.append(request)
        if request.url.path == "/api/v1/agents":
            return httpx.Response(200, json=[{"id": 1, "key": "fri", "name": "Frieda", "icon": "f", "portrait_url": "/p", "persona": "persona", "instructions": "instructions", "voice": "josie"}])
        if request.url.path == "/api/v1/chats/2":
            return httpx.Response(200, json={"id": 2, "title": "Neu", "pinned": False, "agent_id": 1, "created_at": "2026-01-01T00:00:00Z"})
        if request.url.path == "/api/v1/tasks":
            return httpx.Response(201, json={"id": 3, "name": "T", "task_type": "prompt", "agent_id": 1, "schedule_type": "daily", "schedule_time": "08:00", "next_execution_at": "2026-01-01T00:00:00Z"})
        raise AssertionError(request.url.path)

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        assert await client.api.agents.get_all() == [AgentResponse(id=1, key="fri", name="Frieda", icon="f", portrait_url="/p", persona="persona", instructions="instructions", voice="josie")]
        assert (await client.api.chats.rename(chat_id=2, request=RenameChatRequest(title="Neu"))).title == "Neu"
        task = await client.api.tasks.create(ScheduledTaskRequest(name="T", task_type="prompt", agent_id=1, schedule_type="daily", schedule_time="08:00"))
        assert task.id == 3
        await client.close()

    run(exercise())
    assert seen[1].method == "PATCH"
    assert seen[1].content == b'{"title":"Neu"}'
    assert seen[2].method == "POST"


def test_binary_stream_empty_upload_and_errors_are_preserved():
    async def handler(request):
        if request.url.path == "/api/v1/assets/companion/greeting":
            return httpx.Response(200, content=b"audio")
        if request.url.path == "/api/v1/events":
            return httpx.Response(200, content=b"data: ping\n\n")
        if request.url.path == "/api/v1/runtime/warm-up":
            return httpx.Response(204)
        if request.url.path == "/api/v1/messages/8/attachments":
            assert b'name="file"' in request.content
            return httpx.Response(201, json={"id": 1, "original_file_name": "x.txt", "mime_type": "text/plain", "size": 1, "created_at": "2026-01-01T00:00:00Z"})
        return httpx.Response(500, request=request)

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        assert await client.api.assets.get_companion_greeting() == b"audio"
        assert await client.api.runtime.warm_up() is None
        assert (await client.api.attachments.upload(message_id=8, file=b"x", filename="x.txt", content_type="text/plain")).id == 1
        with pytest.raises(httpx.HTTPStatusError):
            await client.api.agents.get_all()
        await client.close()

    run(exercise())


def test_invalid_json_response_keeps_pydantic_error():
    async def handler(_):
        return httpx.Response(200, json=[{"id": "wrong"}])

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        with pytest.raises(ValidationError):
            await client.api.agents.get_all()
        await client.close()

    run(exercise())


def test_workflow_confirmation_contracts_and_agent_message():
    seen = []

    async def handler(request):
        seen.append(request)
        if request.url.path.endswith("/pending"):
            return httpx.Response(200, content=b"null" if handler.pending is None else json.dumps(handler.pending))
        if request.url.path.endswith("/confirmation"):
            return httpx.Response(200, json=[{"approved": True}])
        if request.url.path.endswith("/runtime"):
            return httpx.Response(200, json={"changed": handler.changed})
        if request.url.path.endswith("/agent-message"):
            return httpx.Response(204)
        raise AssertionError(request.url.path)

    handler.pending = {"id": "confirm-1", "execution_id": 7, "schema": {"type": "object"}, "rows": []}
    handler.changed = True

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        pending = await client.api.workflow_executions.get_pending_confirmations()
        assert pending is not None and pending.confirmation_schema == {"type": "object"}
        handler.pending = None
        assert await client.api.workflow_executions.get_pending_confirmations() is None
        assert await client.api.workflow_executions.request_confirmation(
            execution_id=7,
            request=WorkflowConfirmationRequest(schema={"title": "Confirm"}, rows=[]),
        ) == [{"approved": True}]
        assert (await client.api.workflow_executions.update_runtime(
            execution_id=7, request=WorkflowRuntimeUpdateRequest(state="completed")
        )).changed is True
        handler.changed = False
        assert not (await client.api.workflow_executions.update_runtime(
            execution_id=7, request=WorkflowRuntimeUpdateRequest(state="completed")
        )).changed
        assert await client.api.workflow_executions.create_agent_message(
            execution_id=7, request=WorkflowAgentMessageRequest(message="Done")
        ) is None
        await client.close()

    run(exercise())
    assert json.loads(seen[2].content) == {"schema": {"title": "Confirm"}, "rows": []}
    assert seen[-1].method == "POST"
    assert seen[-1].url.path == "/api/v1/workflow-executions/7/agent-message"
    assert json.loads(seen[-1].content) == {"message": "Done"}


def test_chat_and_audio_stream_responses_are_incremental_and_close_early():
    seen = []
    closed = []

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"data: one\n\n"
            yield b"data: two\n\n"

        async def aclose(self):
            closed.append(True)

    async def handler(request):
        seen.append(request)
        return httpx.Response(200, stream=Stream())

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        requests = (
            client.api.chat.create_response(ChatRequest(message="Hi")),
            client.api.audio.create_dialog_turn(AudioResponseRequest(messages=[])),
            client.api.audio.stop_recording(AudioResponseRequest(messages=[])),
        )
        for response in requests:
            assert await anext(response) == b"data: one\n\n"
            await response.aclose()
        await client.close()

    run(exercise())
    assert [request.method for request in seen] == ["POST", "POST", "POST"]
    assert [request.url.path for request in seen] == [
        "/api/v1/chat", "/api/v1/audio/dialog/turn", "/api/v1/audio/recording/stop",
    ]
    assert len(closed) == 3


def test_search_omits_unset_parameters_and_token_accepts_both_identifiers():
    seen = []

    async def handler(request):
        seen.append(request)
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"total": 0, "results": []})
        return httpx.Response(200, json={"agentBearerToken": "token"})

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        await client.api.chats.search()
        await client.api.chats.search(q="term", sort="recent")
        assert (await client.api.ui.get_token(agent_id=3)).agentBearerToken == "token"
        assert (await client.api.ui.get_token(agent_key="fri")).agentBearerToken == "token"
        await client.close()

    run(exercise())
    assert seen[0].url.query == b""
    assert seen[1].url.query == b"q=term&sort=recent"
    assert seen[2].url.query == b"agent_id=3"
    assert seen[3].url.query == b"agent_key=fri"


def test_streaming_endpoints_propagate_http_errors():
    async def handler(request):
        return httpx.Response(500, request=request)

    async def exercise():
        client = AvalonClient(agent_key="test-agent", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=mock_transport(handler))
        with pytest.raises(httpx.HTTPStatusError):
            await anext(client.api.chat.create_response(ChatRequest(message="Hi")))
        with pytest.raises(httpx.HTTPStatusError):
            await anext(client.api.audio.create_dialog_turn(AudioResponseRequest()))
        with pytest.raises(httpx.HTTPStatusError):
            await anext(client.api.audio.stop_recording(AudioResponseRequest()))
        await client.close()

    run(exercise())
