"""Ollama text-generation runtime adapter."""

import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import httpx

from avalon.backend.config import LlmConfig
from avalon.backend.runtime.base import ModelRuntime
from avalon.backend.state import AvalonState, get_avalon_state

logger = logging.getLogger(__name__)

OLLAMA_KEEP_ALIVE = "12h"


def _normalize_qwen_text_tool_call(
    model: str, message: dict[str, object]
) -> dict[str, object]:
    """Map Qwen2.5-Coder's text-JSON tool call to Ollama's native shape.

    Some Qwen2.5-Coder variants return the JSON object requested by their
    Modelfile as assistant content, without the ``<tool_call>`` delimiters
    Ollama needs to populate ``tool_calls``. Only accept one complete and
    unambiguous call object; all other assistant content remains text.
    """
    is_qwen_coder = model == "qwen2.5-coder" or model.startswith(
        "qwen2.5-coder:"
    )
    if not is_qwen_coder or message.get("tool_calls"):
        return message

    content = message.get("content")
    if not isinstance(content, str):
        return message
    try:
        call = json.loads(content)
    except json.JSONDecodeError:
        return message

    if (
        not isinstance(call, dict)
        or set(call) != {"name", "arguments"}
        or not isinstance(call["name"], str)
        or not isinstance(call["arguments"], dict)
    ):
        return message

    return {
        **message,
        "content": "",
        "tool_calls": [{"function": call}],
    }


class OllamaRuntime(ModelRuntime):
    """Ollama adapter for text-only local language models."""

    def __init__(
        self,
        state_provider: Callable[[], AvalonState] | None = None,
        *,
        model: LlmConfig | None = None,
        think_support: bool | None = None,
        use_model_think_default: bool = True,
    ) -> None:
        self._state_provider = state_provider
        self._model = model
        self._model_think_support = think_support
        self._use_model_think_default = use_model_think_default

    def _state(self) -> AvalonState:
        return (
            self._state_provider()
            if self._state_provider is not None
            else get_avalon_state()
        )

    @asynccontextmanager
    async def _inference_model(self, model: LlmConfig | None = None) -> AsyncIterator[LlmConfig]:
        state = self._state()
        if state.llm_switch_active:
            raise RuntimeError("LLM switch is in progress.")
        state.begin_llm_inference()
        try:
            yield model if model is not None else self._model or state.current_llm
        finally:
            state.end_llm_inference()

    async def warm_up(self) -> None:
        await self.generate_text("Hallo")

    async def get_think_support(self, model: LlmConfig) -> bool:
        """Read model capabilities when the active model is selected."""
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{model.base_url}/api/show", json={"model": model.model}
                )
                response.raise_for_status()
                return "thinking" in response.json().get("capabilities", [])
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            logger.exception("[ollama] model capability lookup failed for %s", model.model)
            raise RuntimeError(f"Ollama error: {exc}") from exc

    def _think_parameter(self, think_mode: bool | None) -> dict[str, bool]:
        if self._model is not None and think_mode is None and self._use_model_think_default:
            think_mode = self._model.think_mode
        if think_mode == "auto":
            think_mode = None
        supports_think = self._model_think_support if self._model is not None else self._state().think_support
        if think_mode is not None and supports_think:
            return {"think": think_mode}
        return {}

    async def generate_text(self, message: str) -> str:
        return await self.generate_text_messages(
            [{"role": "user", "content": message}]
        )

    async def generate_text_messages(
        self,
        messages: list[dict[str, str]],
        *,
        think_mode: bool | None = None,
        output_json_schema: dict[str, object] | None = None,
    ) -> str:
        async with self._inference_model() as model:
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(
                        f"{model.base_url}/api/chat",
                        json={
                            "model": model.model,
                            "messages": messages,
                            "stream": False,
                            "keep_alive": OLLAMA_KEEP_ALIVE,
                            "options": {"num_ctx": model.num_ctx},
                            **self._think_parameter(think_mode),
                            **({"format": output_json_schema} if output_json_schema is not None else {}),
                        },
                    )
                    response.raise_for_status()
                    response_message = response.json().get("message")
                    if not isinstance(response_message, dict):
                        raise ValueError("Invalid Ollama response")
                    text = response_message.get("content")
                    if not isinstance(text, str) or not text.strip():
                        raise ValueError("Invalid Ollama response")
                    return text
            except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
                logger.exception("[ollama] text message generation failed for model %s", model.model)
                raise RuntimeError(f"Ollama error: {exc}") from exc

    async def generate_text_stream(
        self,
        messages: list[dict[str, str]],
        *,
        think: bool | None = None,
        model: LlmConfig | None = None,
        response_schema: dict | None = None,
    ) -> AsyncIterator[str]:
        explicit_model = model is not None
        async with self._inference_model(model) as model:
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    request = {
                        "model": model.model,
                        "messages": messages,
                        "stream": True,
                        "keep_alive": OLLAMA_KEEP_ALIVE,
                        "options": {"num_ctx": model.num_ctx},
                    }
                    if response_schema is not None:
                        request["format"] = response_schema
                    if explicit_model and think is False:
                        request["think"] = False
                    else:
                        request.update(self._think_parameter(think))
                    async with client.stream(
                        "POST",
                        f"{model.base_url}/api/chat",
                        json=request,
                    ) as response:
                        response.raise_for_status()
                        received_content = False
                        async for line in response.aiter_lines():
                            if not line:
                                continue
                            message = json.loads(line).get("message")
                            if not isinstance(message, dict):
                                raise ValueError("Invalid Ollama stream response")
                            text = message.get("content")
                            if text is None:
                                continue
                            if not isinstance(text, str):
                                raise ValueError("Invalid Ollama stream response")
                            if text:
                                received_content = True
                                yield text
                        if not received_content:
                            raise ValueError("Ollama stream response was empty")
            except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
                logger.exception("[ollama] text stream generation failed for model %s", model.model)
                raise RuntimeError(f"Ollama error: {exc}") from exc

    async def generate_tool_response_stream(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]],
        *,
        think_mode: bool | None = None,
    ) -> AsyncIterator[dict[str, object]]:
        """Stream one native Ollama tool-capable turn.

        Qwen2.5-Coder text-JSON tool calls must be buffered until the complete
        assistant message is available so they can be normalized without
        leaking the tool-call JSON as visible assistant text.
        """
        async with self._inference_model() as model:
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    async with client.stream(
                        "POST",
                        f"{model.base_url}/api/chat",
                        json={
                            "model": model.model,
                            "messages": messages,
                            "tools": tools,
                            "stream": True,
                            "keep_alive": OLLAMA_KEEP_ALIVE,
                            "options": {"num_ctx": model.num_ctx},
                            **self._think_parameter(think_mode),
                        },
                    ) as response:
                        response.raise_for_status()

                        is_qwen_coder = model.model == "qwen2.5-coder" or model.model.startswith(
                            "qwen2.5-coder:"
                        )
                        qwen_content: list[str] = []
                        qwen_tool_calls: list[object] = []

                        async for line in response.aiter_lines():
                            if not line:
                                continue

                            message = json.loads(line).get("message")
                            if not isinstance(message, dict):
                                raise ValueError("Invalid Ollama tool stream response")

                            content = message.get("content")
                            if content is not None and not isinstance(content, str):
                                raise ValueError("Invalid Ollama tool stream response")

                            tool_calls = message.get("tool_calls")
                            if tool_calls is not None and not isinstance(tool_calls, list):
                                raise ValueError("Invalid Ollama tool stream response")

                            if is_qwen_coder:
                                if content:
                                    qwen_content.append(content)
                                if tool_calls:
                                    qwen_tool_calls.extend(tool_calls)
                                continue

                            if content or tool_calls:
                                yield message

                        if is_qwen_coder:
                            complete_message: dict[str, object] = {
                                "content": "".join(qwen_content),
                            }
                            if qwen_tool_calls:
                                complete_message["tool_calls"] = qwen_tool_calls

                            normalized = _normalize_qwen_text_tool_call(
                                model.model, complete_message
                            )
                            if normalized.get("content") or normalized.get("tool_calls"):
                                yield normalized
            except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
                logger.exception("[ollama] tool response stream failed for model %s", model.model)
                raise RuntimeError(f"Ollama error: {exc}") from exc

    async def generate_tool_response(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]],
        *,
        think_mode: bool | None = None,
    ) -> dict[str, object]:
        """Run one non-streaming native Ollama tool-calling turn."""
        async with self._inference_model() as model:
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(
                        f"{model.base_url}/api/chat",
                        json={
                            "model": model.model,
                            "messages": messages,
                            "tools": tools,
                            "stream": False,
                            "keep_alive": OLLAMA_KEEP_ALIVE,
                            "options": {"num_ctx": model.num_ctx},
                            **self._think_parameter(think_mode),
                        },
                    )
                    response.raise_for_status()
                    message = response.json().get("message")
                    if not isinstance(message, dict):
                        raise ValueError("Invalid Ollama tool response")
                    return _normalize_qwen_text_tool_call(model.model, message)
            except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
                logger.exception("[ollama] tool response generation failed for model %s", model.model)
                raise RuntimeError(f"Ollama error: {exc}") from exc
