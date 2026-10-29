"""Tests for stateless LLM text inference."""

import pytest
from fastapi import HTTPException

from app.api.routes import llm
from app.api.schemas import LlmTextMessage, LlmTextRequest


@pytest.mark.asyncio
async def test_generate_text_passes_messages_without_chat_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_messages: list[dict[str, str]] | None = None

    async def fake_generate_text_messages(
        self,
        messages: list[dict[str, str]],
    ) -> str:
        nonlocal captured_messages
        captured_messages = messages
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
        ]
    )

    response = await llm.generate_text(request)

    assert response.content == "Workflow response"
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
        from app.config import LlmConfig

        self.llms = (
            LlmConfig(key="default", base_url="http://notebook:11434", model="test:default", num_ctx=32768, tool_support=True),
            LlmConfig(key="qwen", base_url="http://server:11434", model="test:qwen", num_ctx=16384, tool_support=True),
        )
        self.current_llm = self.llms[0]
        self.llm_inference_active = False
        self.llm_switch_active = False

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
async def test_get_llm_returns_configured_models_and_active_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = FakeLlmState()
    monkeypatch.setattr(llm, "get_avalon_state", lambda: state)

    response = await llm.get_llm()

    assert response.model_dump() == {
        "active_model": "default",
        "models": [
            {"key": "default", "model": "test:default"},
            {"key": "qwen", "model": "test:qwen"},
        ],
    }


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
