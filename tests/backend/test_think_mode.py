import json

import pytest
from pydantic import ValidationError

from avalon.shared.api_schemas import AudioCallStartRequest, AudioResponseRequest, ChatRequest, LlmTextRequest
from avalon.backend.config import LlmConfig
from avalon.backend.models_config import ModelConfig
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.services.audio_call import AudioCallState
from avalon.backend.services.audio_text_chat import AudioStreamEvent


@pytest.mark.parametrize("value", [True, False, None])
def test_model_configuration(value):
    config = ModelConfig(key="default", model="x", num_ctx=10, tool_support=True,
                         long_term_memory=False, think_mode=value)
    assert config.to_llm_config("http://ollama").think_mode is value


def test_missing_and_invalid_model_configuration():
    data = dict(key="default", model="x", num_ctx=10, tool_support=True, long_term_memory=False)
    assert ModelConfig(**data).think_mode is None
    with pytest.raises(ValidationError):
        ModelConfig(**data, think_mode="true")


@pytest.mark.parametrize("schema,fields", [
    (ChatRequest, {"message": "hello"}),
    (LlmTextRequest, {"messages": [{"role": "user", "content": "hello"}]}),
    (AudioResponseRequest, {}),
    (AudioCallStartRequest, {}),
])
def test_request_validation(schema, fields):
    assert schema(**fields).think_mode is None
    assert schema(**fields, think_mode=False).think_mode is False
    with pytest.raises(ValidationError):
        schema(**fields, think_mode="false")


@pytest.mark.asyncio
@pytest.mark.parametrize("capabilities,expected", [(["completion", "thinking"], True), (["completion"], False)])
async def test_capability_lookup(httpx_mock, capabilities, expected):
    model = LlmConfig("default", "http://ollama", "model", 100)
    httpx_mock.add_response(method="POST", url="http://ollama/api/show",
                            match_json={"model": "model"}, json={"capabilities": capabilities})
    assert await OllamaRuntime().get_think_support(model) is expected


class RuntimeState:
    current_llm = LlmConfig("default", "http://ollama", "model", 100)
    llm_switch_active = False

    def __init__(self, support):
        self.think_support = support

    def begin_llm_inference(self):
        pass

    def end_llm_inference(self):
        pass


@pytest.mark.asyncio
@pytest.mark.parametrize("support,mode,expected", [
    (True, True, True), (True, False, False), (True, None, None),
    (False, True, None), (False, False, None),
])
@pytest.mark.parametrize("method", ["text", "stream", "tools", "tools_nonstream"])
async def test_ollama_serialization(httpx_mock, support, mode, expected, method):
    state = RuntimeState(support)
    runtime = OllamaRuntime(lambda: state)
    if method in ("text", "tools_nonstream"):
        httpx_mock.add_response(json={"message": {"content": "ok"}})
        if method == "text":
            await runtime.generate_text_messages([], think_mode=mode)
        else:
            await runtime.generate_tool_response([], [], think_mode=mode)
    else:
        httpx_mock.add_response(content=b'{"message":{"content":"ok"}}\n')
        if method == "stream":
            assert [x async for x in runtime.generate_text_stream([], think=mode)] == ["ok"]
        else:
            assert [x async for x in runtime.generate_tool_response_stream([], [], think_mode=mode)] == [{"content": "ok"}]
    payload = json.loads(httpx_mock.get_request().content)
    if expected is None:
        assert "think" not in payload
    else:
        assert payload["think"] is expected


def test_call_preserves_mode_until_end():
    state = AudioCallState()
    state.start(7, False)
    state.bind_chat(7)
    assert state.think_mode is False
    state.end()
    assert state.think_mode is None


@pytest.mark.asyncio
@pytest.mark.parametrize("dialog", [False, True])
async def test_audio_stream_passes_request_mode(dialog):
    from avalon.backend.api.routes.audio import stream_audio_response, stream_dialog_response

    class Service:
        async def stream_response_with_transcription(self, messages, chat_id, *, think_mode):
            assert think_mode is False
            yield AudioStreamEvent(kind="assistant", text="ok")

        stream_dialog_response_with_transcription = stream_response_with_transcription

    stream = stream_dialog_response if dialog else stream_audio_response
    events = [event async for event in stream(Service(), [], 1, False)]
    assert any("ok" in event for event in events)


@pytest.mark.asyncio
async def test_chat_service_passes_mode_to_runtime():
    from avalon.backend.services.chat import ChatService, ChatTurn

    class Runtime:
        async def generate_text_stream(self, messages, *, think):
            assert think is False
            yield "ok"

    class Repository:
        def get_agent_id(self, chat_id):
            return None

        def add_message(self, *args, **kwargs):
            pass

    service = ChatService.__new__(ChatService)
    service._runtime = Runtime()
    service._repository = Repository()
    service._tool_runner = None
    turn = ChatTurn(chat_id=1, messages=[], think_mode=False)
    assert [chunk async for chunk in service.stream_response(turn)] == ["ok"]


@pytest.mark.asyncio
async def test_call_start_captures_mode(monkeypatch):
    from avalon.backend.api.routes import audio

    state = AudioCallState()
    monkeypatch.setattr(audio, "get_audio_call_state", lambda: state)

    async def warm_up(self):
        pass

    class Service:
        async def warm_up_stt(self):
            pass

        async def set_audio_call_active(self, active):
            assert active

    monkeypatch.setattr(audio.OllamaRuntime, "warm_up", warm_up)
    await audio.start_audio_call(AudioCallStartRequest(chat_id=7, think_mode=False), Service())
    assert state.think_mode is False


@pytest.mark.asyncio
async def test_tool_runner_passes_mode_to_runtime():
    from avalon.backend.services.tool_runner import ToolRunner

    class Runtime:
        async def generate_tool_response_stream(self, messages, tools, *, think_mode):
            assert think_mode is True
            yield {"content": "ok"}

    class Client:
        async def list_tools(self):
            return []

    runner = ToolRunner(Runtime(), lambda *_: Client())
    runner._tool_definition_cache.clear()
    assert [part async for part in runner.stream_response(1, [], "chat", 1, think_mode=True)] == ["ok"]
    runner._tool_definition_cache.clear()
