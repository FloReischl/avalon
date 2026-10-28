"""HITL test for `/llm set qwen` through the running Avalon chat API.

Prerequisites: start Avalon on http://127.0.0.1:8095, start Ollama, and configure
and locally install both the `qwen` model and the model active before this test.
Run manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_hitl_llm_switch.py -v -s

A successful run switches to Qwen, receives a non-empty normal chat response,
verifies the configured Ollama model reported by the backend, and restores the
original model.
"""

import json
from dataclasses import dataclass

import pytest

from hitl_client import HITLTestClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not is_hitl_tests_active(),
        reason=HITL_SKIP_REASON,
    ),
]


@dataclass(frozen=True)
class ChatResponse:
    chat_id: int
    text: str


def _chat_response(response_text: str) -> ChatResponse:
    """Parse the regular Avalon chat SSE response and reject protocol errors."""
    chat_id: int | None = None
    chunks: list[str] = []
    completed = False

    for raw_event in response_text.split("\n\n"):
        if not raw_event:
            continue
        fields = dict(line.split(": ", 1) for line in raw_event.splitlines())
        event = fields.get("event")
        data = fields.get("data")
        if event is None or data is None:
            raise AssertionError(f"Invalid chat SSE event: {raw_event!r}")

        if event == "chat":
            payload = json.loads(data)
            received_chat_id = payload.get("id")
            if not isinstance(received_chat_id, str) or not received_chat_id.isdecimal():
                raise AssertionError(f"Invalid chat ID event: {data!r}")
            chat_id = int(received_chat_id)
        elif event == "chunk":
            payload = json.loads(data)
            text = payload.get("text")
            if not isinstance(text, str):
                raise AssertionError(f"Invalid chat chunk event: {data!r}")
            chunks.append(text)
        elif event == "done":
            if data != "{}":
                raise AssertionError(f"Invalid done event: {data!r}")
            completed = True
        elif event == "error":
            raise AssertionError(f"Chat generation failed: {data}")
        else:
            raise AssertionError(f"Unexpected chat SSE event: {event!r}")

    if chat_id is None:
        raise AssertionError("Chat response did not include a chat ID.")
    if not completed:
        raise AssertionError("Chat response did not complete successfully.")
    return ChatResponse(chat_id=chat_id, text="".join(chunks))


async def _send_chat(
    client: HITLTestClient,
    message: str,
    *,
    chat_id: int | None = None,
) -> ChatResponse:
    payload: dict[str, object] = {"message": message}
    if chat_id is not None:
        payload["chat_id"] = chat_id
    response = await client.post("/api/v1/chat", json=payload, timeout=120.0)
    return _chat_response(response.text)


def _configured_runtime_model(status: dict[str, object], key: str) -> str:
    models = status.get("models")
    if not isinstance(models, list):
        raise AssertionError(f"Invalid LLM status models: {models!r}")
    for model in models:
        if isinstance(model, dict) and model.get("key") == key:
            runtime_model = model.get("model")
            if isinstance(runtime_model, str) and runtime_model:
                return runtime_model
    raise AssertionError(f"LLM status does not contain configured model {key!r}.")


@pytest.mark.asyncio
async def test_chat_command_switches_to_qwen_and_restores_original_model() -> None:
    async with HITLTestClient(agent_key="standard") as client:
        original_status = (await client.get("/api/v1/llm")).json()
        if not isinstance(original_status, dict):
            raise AssertionError("Initial LLM status is not an object.")
        original_key = original_status.get("active_model")
        if not isinstance(original_key, str) or not original_key:
            raise AssertionError(f"Invalid active LLM key: {original_key!r}")
        qwen_runtime_model = _configured_runtime_model(original_status, "qwen")

        command_response = await _send_chat(client, "/llm set qwen")
        assert command_response.text.strip() in {
            f"'qwen' ({qwen_runtime_model}) activated.",
            "'qwen' already active.",
        }

        qwen_status = (await client.get("/api/v1/llm")).json()
        assert qwen_status.get("active_model") == "qwen"
        assert _configured_runtime_model(qwen_status, "qwen") == qwen_runtime_model

        chat_response = await _send_chat(
            client,
            "Antworte mit einem kurzen Satz auf Deutsch.",
            chat_id=command_response.chat_id,
        )
        assert chat_response.text.strip(), "Qwen returned an empty chat response."
        post_chat_status = (await client.get("/api/v1/llm")).json()
        assert post_chat_status.get("active_model") == "qwen"
        assert _configured_runtime_model(post_chat_status, "qwen") == qwen_runtime_model

        if original_key != "qwen":
            restore_response = await _send_chat(
                client,
                f"/llm set {original_key}",
                chat_id=command_response.chat_id,
            )
            assert restore_response.text.strip() == (
                f"'{original_key}' ({_configured_runtime_model(original_status, original_key)}) activated."
            )

        assert (await client.get("/api/v1/llm")).json().get("active_model") == original_key


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
