"""Tests for automatic per-turn thinking decisions."""

import logging
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from avalon.backend.services import think_mode_decision
from avalon.backend.services.think_mode_decision import ThinkModeDecision
from avalon.backend.models_config import ModelConfig
from avalon.shared.api_schemas import AudioCallStartRequest, AudioResponseRequest, ChatRequest


@pytest.fixture
def decision():
    model = SimpleNamespace(base_url="http://host/", model="analysis", num_ctx=4096)
    models = SimpleNamespace(model_by_key=Mock(return_value=model))
    service = ThinkModeDecision(models)
    return service


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [True, False])
async def test_analysis_request_and_decision(decision, monkeypatch, caplog, value):
    calls = []

    async def post(self, url, *, json):
        calls.append((url, json))
        return httpx.Response(200, json={"message": {"content": f'{{"think": {str(value).lower()}}}'}},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    with caplog.at_level(logging.INFO):
        assert await decision.decide("Frage") is value
    url, payload = calls[0]
    assert url == "http://host/api/chat"
    decision._models_config.model_by_key.assert_called_once_with("avalon_prompt_analysis")
    assert payload["model"] == "analysis"
    assert payload["options"]["num_ctx"] == 4096
    assert payload["keep_alive"] == "12h"
    assert payload["think"] is False
    assert payload["format"] == {"type": "object", "properties": {"think": {"type": "boolean"}},
                                 "required": ["think"], "additionalProperties": False}
    assert f"Think mode decision: {str(value).lower()}" in caplog.text
    assert "inference took" in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("prompt_len,previous_len,include_context,analyze", [
    (99, 3999, True, True), (99, 4000, False, True),
    (100, 1, False, True), (4000, 1, False, True), (4001, 1, False, False),
])
async def test_length_boundaries(decision, monkeypatch, prompt_len, previous_len, include_context, analyze):
    calls = []

    async def post(self, url, *, json):
        calls.append(json)
        return httpx.Response(200, json={"message": {"content": '{"think": false}'}},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = await decision.decide("p" * prompt_len, ("v" * previous_len, ""))
    assert result is not analyze
    assert bool(calls) is analyze
    assert decision._models_config.model_by_key.call_count == int(analyze)
    if analyze:
        content = calls[0]["messages"][1]["content"]
        assert ("Vorherige Nutzeranfrage:" in content) is include_context
        assert content.endswith("Aktuelle Anfrage:\n" + "p" * prompt_len)


@pytest.mark.asyncio
async def test_configured_limits_and_missing_previous_turn(decision, monkeypatch):
    calls = []
    monkeypatch.setattr(think_mode_decision, "settings", replace(think_mode_decision.settings,
                        think_mode_short_prompt_chars=2, think_mode_long_prompt_chars=3))

    async def post(self, url, *, json):
        calls.append(json)
        return httpx.Response(200, json={"message": {"content": '{"think": true}'}},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert await decision.decide("a") is True
    assert "Vorherige Nutzeranfrage:" not in calls[0]["messages"][1]["content"]
    assert await decision.decide("abcd") is True
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_invalid_responses_are_retried(decision, monkeypatch, caplog):
    responses = iter(['{"think": 1}', '{"think": false, "extra": 1}', '{"think": true}'])

    async def post(self, url, *, json):
        return httpx.Response(200, json={"message": {"content": next(responses)}},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    with caplog.at_level(logging.INFO):
        assert await decision.decide("Frage") is True
    assert caplog.text.count("inference took") == 3
    assert caplog.text.count("Think mode analysis failed") == 2


@pytest.mark.asyncio
async def test_failure_after_three_attempts_propagates(decision, monkeypatch, caplog):
    calls = 0

    async def post(self, url, *, json):
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    with caplog.at_level(logging.INFO), pytest.raises(httpx.ConnectError, match="offline"):
        await decision.decide("Frage")
    assert calls == 3
    assert caplog.text.count("inference took") == 3
    assert caplog.text.count("Think mode analysis failed") == 3


def test_auto_is_accepted_by_model_and_turn_inputs():
    model = ModelConfig(key="test", model="test", num_ctx=1000, tool_support=True,
                        long_term_memory=False, visible=True, think_mode="auto")
    assert model.to_llm_config("http://host").think_mode == "auto"
    assert ChatRequest(message="Hallo", think_mode="auto").think_mode == "auto"
    assert AudioResponseRequest(think_mode="auto").think_mode == "auto"
    assert AudioCallStartRequest(think_mode="auto").think_mode == "auto"
    with pytest.raises(ValueError):
        ChatRequest(message="Hallo", think_mode="true")
