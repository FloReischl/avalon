"""Tests for stateless LLM text inference."""

import pytest
from fastapi import HTTPException

from avalon.backend.api.routes import llm
from avalon.shared.api_schemas import LlmTextMessage, LlmTextRequest


@pytest.mark.asyncio
@pytest.mark.parametrize("schema", [None, {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}])
async def test_generate_text_passes_messages_without_chat_context(
    monkeypatch: pytest.MonkeyPatch, schema: dict | None,
) -> None:
    captured_schema = None
    captured_messages: list[dict[str, str]] | None = None
    captured_mode = None

    async def fake_generate_text_messages(
        self,
        messages: list[dict[str, str]],
        *, think_mode: bool | None = None, output_json_schema: dict | None = None,
    ) -> str:
        nonlocal captured_messages, captured_mode, captured_schema
        captured_schema = output_json_schema
        captured_messages = messages
        captured_mode = think_mode
        return "Workflow response"

    monkeypatch.setattr(
        llm.OllamaRuntime,
        "generate_text_messages",
        fake_generate_text_messages,
    )

    request = LlmTextRequest(
        messages=[
            LlmTextMessage(role="system", content="Workflow instructions"),
            LlmTextMessage(role="user", content="Process payload"),
        ], think_mode=False, output_json_schema=schema
    )

    response = await llm.generate_text(request)

    assert response.content == "Workflow response"
    assert captured_mode is False
    assert captured_schema == schema
    assert captured_messages == [
        {"role": "system", "content": "Workflow instructions"},
        {"role": "user", "content": "Process payload"},
    ]


@pytest.mark.asyncio
async def test_generate_text_maps_runtime_failure_to_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_generate_text_messages(
        self,
        messages: list[dict[str, str]],
        *, think_mode: bool | None = None, output_json_schema: dict | None = None,
    ) -> str:
        raise RuntimeError("Ollama unavailable")

    monkeypatch.setattr(
        llm.OllamaRuntime,
        "generate_text_messages",
        fake_generate_text_messages,
    )

    request = LlmTextRequest(
        messages=[LlmTextMessage(role="user", content="Hallo")]
    )

    with pytest.raises(HTTPException) as exc_info:
        await llm.generate_text(request)

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "LLM text inference failed."

class FakeLlmState:
    def __init__(self) -> None:
        from avalon.backend.config import LlmConfig

        self.llms = (
            LlmConfig(key="default", base_url="http://notebook:11434", model="test:default", num_ctx=32768, tool_support=True),
            LlmConfig(key="qwen", base_url="http://server:11434", model="test:qwen", num_ctx=16384, tool_support=True),
        )
        self.current_llm = self.llms[0]
        self.llm_inference_active = False
        self.llm_switch_active = False
        self.think_support = False

    def get_llm(self, key: str):
        return next((model for model in self.llms if model.key == key), None)

    def begin_llm_switch(self) -> None:
        self.llm_switch_active = True

    def end_llm_switch(self) -> None:
        self.llm_switch_active = False

    def set_current_llm(self, key: str) -> bool:
        model = self.get_llm(key)
        if model is None:
            return False
        self.current_llm = model
        return True


@pytest.mark.asyncio
@pytest.mark.parametrize("model_key, expected_key", [(None, "default"), ("qwen", "qwen")])
async def test_text_inference_uses_requested_model_without_changing_global_selection(
    monkeypatch: pytest.MonkeyPatch, model_key: str | None, expected_key: str,
) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)
    events = []

    async def get_think_support(self, model):
        events.append(("capabilities", model.key))
        return True

    async def generate(self, messages, *, think_mode=None, output_json_schema=None):
        events.append(("inference", self._model.key if self._model else state.current_llm.key))
        if self._model:
            assert self._think_parameter(False) == {"think": False}
            assert self._think_parameter(None) == {}
        return "answer"

    monkeypatch.setattr(llm.OllamaRuntime, "get_think_support", get_think_support)
    monkeypatch.setattr(llm.OllamaRuntime, "generate_text_messages", generate)
    result = await llm.generate_text(LlmTextRequest(
        messages=[LlmTextMessage(role="user", content="Hello")], model_key=model_key,
    ))

    assert result.content == "answer"
    assert events == ([("capabilities", "qwen")] if model_key else []) + [("inference", expected_key)]
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_text_inference_rejects_unknown_model_before_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)
    generated = False

    async def generate(self, messages, *, think_mode=None, output_json_schema=None):
        nonlocal generated
        generated = True
        return "answer"

    monkeypatch.setattr(llm.OllamaRuntime, "generate_text_messages", generate)
    with pytest.raises(HTTPException) as exc_info:
        await llm.generate_text(LlmTextRequest(
            messages=[LlmTextMessage(role="user", content="Hello")], model_key="unknown",
        ))
    assert exc_info.value.status_code == 400
    assert state.current_llm.key == "default"
    assert not generated


@pytest.mark.asyncio
async def test_text_inference_uses_selected_model_during_other_inference(monkeypatch: pytest.MonkeyPatch) -> None:
    state = FakeLlmState()
    state.llm_inference_active = True
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)
    async def get_think_support(self, model):
        return False

    async def generate(self, messages, *, think_mode=None, output_json_schema=None):
        assert self._model.key == "qwen"
        return "answer"

    monkeypatch.setattr(llm.OllamaRuntime, "get_think_support", get_think_support)
    monkeypatch.setattr(llm.OllamaRuntime, "generate_text_messages", generate)
    result = await llm.generate_text(LlmTextRequest(
        messages=[LlmTextMessage(role="user", content="Hello")], model_key="qwen",
    ))
    assert result.content == "answer"
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_reading_model_capabilities_does_not_change_active_model(monkeypatch: pytest.MonkeyPatch) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    async def supports_thinking(self, model):
        assert model.key == "qwen"
        return True

    monkeypatch.setattr(llm.OllamaRuntime, "get_think_support", supports_thinking)
    result = await llm.get_llm("qwen")
    assert result.active_model == "qwen"
    assert result.think_support is True
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_get_llm_returns_configured_models_and_active_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    response = await llm.get_llm()

    assert response.model_dump() == {
        "active_model": "default",
        "think_support": False,
        "think_mode": None,
        "models": [
            {"key": "default", "model": "test:default"},
            {"key": "qwen", "model": "test:qwen"},
        ],
    }


@pytest.mark.asyncio
async def test_hidden_model_is_omitted_from_list_but_remains_addressable(monkeypatch):
    from dataclasses import replace

    state = FakeLlmState()
    state.llms = (state.llms[0], replace(state.llms[1], visible=False))
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    response = await llm.get_llm()

    assert [model.key for model in response.models] == ["default"]
    assert state.get_llm("qwen").visible is False


@pytest.mark.asyncio
async def test_status_reports_effective_think_default(monkeypatch):
    from dataclasses import replace

    state = FakeLlmState()
    state.current_llm = replace(state.current_llm, think_mode=False)
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)
    assert (await llm.get_llm()).think_mode is None
    state.think_support = True
    result = await llm.get_llm()
    assert result.think_support is True
    assert result.think_mode is False


@pytest.mark.asyncio
async def test_set_llm_uses_shared_command_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)
    switched_keys: list[str] = []

    async def fake_switch(self, key: str) -> str:
        switched_keys.append(key)
        state.set_current_llm(key)
        return "activated"

    monkeypatch.setattr(llm.LlmCommand, "switch", fake_switch)

    response = await llm.set_llm(llm.SetLlmRequest(key="qwen"))

    assert switched_keys == ["qwen"]
    assert response.active_model == "qwen"


@pytest.mark.asyncio
async def test_set_llm_maps_unknown_key_to_client_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    with pytest.raises(HTTPException) as exc_info:
        await llm.set_llm(llm.SetLlmRequest(key="missing"))

    assert exc_info.value.status_code == 400
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_set_llm_rejects_switch_during_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = FakeLlmState()
    state.llm_inference_active = True
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    with pytest.raises(HTTPException) as exc_info:
        await llm.set_llm(llm.SetLlmRequest(key="qwen"))

    assert exc_info.value.status_code == 409
    assert state.current_llm.key == "default"
