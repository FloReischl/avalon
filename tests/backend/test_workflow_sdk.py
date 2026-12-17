"""Focused contracts for the workflow micro-SDK confirmation call."""

import asyncio
import json

import httpx
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from mcp import types as mcp_types


import avalon.workflows.client as client_module
from avalon.workflows import (
    AvalonWorkflowClient,
    ConfirmationCancelled,
    ConfirmationTable,
)




CONFIRMATION = {
    "schema": {"title": "Review", "columns": [{"key": "title", "type": "str"}]},
    "rows": [{"title": "Original"}],
}
RESULT = [{"title": "Edited", "avalon_confirmation": "approved"}]



STATS = {"all_messages_count": 3, "inbox_messages_count": 2, "inbox_unread_count": 1,
         "oldest_message_date": None, "newest_message_date": None, "oldest_inbox_message_date": None}
MESSAGE = {"message_id": "message-1", "thread_id": "thread-1", "internal_date": "2026-10-01T00:00:00Z",
           "subject": "Hello", "sender": "sender@example.test", "is_read": False}
MAIL = {"message_id": "message-1", "is_read": False, "internal_date": "2026-10-01T00:00:00Z",
        "subject": "Hello", "sender": {"name": "Sender", "email_address": "sender@example.test"},
        "thread_id": "thread-1", "body_mime_type": "text/plain", "body_content": "Hello", "attachments": []}
ATTACHMENT = {"file_name": "file.txt", "mime_type": "text/plain", "content_base64": "Ynl0ZXM="}


def workflow_client() -> AvalonWorkflowClient:
    return AvalonWorkflowClient(
        {
            "avalon": {
                "backend_url": "http://avalon.test:8095/",
                "workflow_execution_id": 42,
                "agent_key": "parent-agent",
            }
        }
    )


class FakeResponse:
    def __init__(self, status_code: int, body: object) -> None:
        self.status_code = status_code
        self.body = body


def install_fake_http(monkeypatch, response: FakeResponse) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/ui/token":
            assert request.url.params["agent_key"] == "parent-agent"
            return httpx.Response(200, json={"agentBearerToken": "parent-agent-token"})
        calls.append({"url": str(request.url), "json": json.loads(request.content),
                      "authorization": request.headers.get("authorization"),
                      "timeout": request.extensions["timeout"]["read"]})
        return httpx.Response(response.status_code, json=response.body)

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    return calls


def test_confirm_posts_unmodified_input_with_runtime_auth_and_returns_rows(monkeypatch) -> None:
    calls = install_fake_http(monkeypatch, FakeResponse(200, RESULT))

    assert asyncio.run(workflow_client().confirm(CONFIRMATION)
) == RESULT
    assert calls == [{
        "url": "http://avalon.test:8095/api/v1/workflow-executions/42/confirmation",
        "json": CONFIRMATION,
        "authorization": "Bearer parent-agent-token",
        "timeout": 3600,
    }]


def test_confirm_accepts_confirmation_table(monkeypatch) -> None:
    calls = install_fake_http(monkeypatch, FakeResponse(200, RESULT))
    table = (
        ConfirmationTable("Review")
        .column("title", str, editable=True)
        .column("publish", bool)
    )
    table.rows.add(["Original", True])

    assert asyncio.run(workflow_client().confirm(table)) == RESULT
    assert calls[0]["json"] == table.to_dict()


def test_confirm_maps_only_the_explicit_cancel_response(monkeypatch) -> None:

    install_fake_http(monkeypatch, FakeResponse(409, {"detail": "workflow_confirmation_cancelled"}))

    with pytest.raises(ConfirmationCancelled):
        asyncio.run(workflow_client().confirm(CONFIRMATION)
)


def test_confirm_keeps_validation_and_other_runtime_errors(monkeypatch) -> None:
    response = FakeResponse(400, {"detail": "invalid confirmation input"})
    install_fake_http(monkeypatch, response)

    with pytest.raises(httpx.HTTPStatusError, match="400"):
        asyncio.run(workflow_client().confirm(CONFIRMATION)
)


def test_confirm_does_not_treat_other_conflicts_as_cancel(monkeypatch) -> None:
    response = FakeResponse(409, {"detail": "Workflow execution is not running."})
    install_fake_http(monkeypatch, response)

    with pytest.raises(httpx.HTTPStatusError, match="409"):
        asyncio.run(workflow_client().confirm(CONFIRMATION)
)


def test_confirm_propagates_transport_errors_without_retry(monkeypatch) -> None:
    attempts = 0

    real_client = httpx.AsyncClient

    def fail(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise OSError("connection lost")

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(fail), **kwargs))

    with pytest.raises(OSError, match="connection lost"):
        asyncio.run(workflow_client().confirm(CONFIRMATION)
)
    assert attempts == 1


def test_llm_uses_agent_persona_and_instructions_from_envelope() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    client = AvalonWorkflowClient({"avalon": {
        "backend_url": "http://avalon.test",
        "workflow_execution_id": 42,
        "agent_key": "parent-agent",
        "agent_persona": "Persona",
        "agent_instructions": "Instructions",
    }})
    generate = AsyncMock(return_value=SimpleNamespace(content="Answer"))
    client.api.llm.generate_text = generate

    async def run():
        try:
            assert await client.llm("Question") == "Answer"
        finally:
            await client.close()

    asyncio.run(run())
    messages = generate.await_args.args[0].messages
    assert [(message.role, message.content) for message in messages] == [
        ("system", "Persona"), ("system", "Instructions"), ("user", "Question")
    ]


def test_audio_voice_and_typed_news_are_preserved(monkeypatch) -> None:
    from unittest.mock import AsyncMock
    from avalon.shared.service_models import NewsContentResponse, NewsSearchResult

    client = workflow_client()
    call = AsyncMock(side_effect=[None, {"result": [{"title": "News", "url": "https://example.test", "snippet": "Text", "published_date": None, "score": 1}]}, {"result": [{"url": "https://example.test", "content": "Article"}]}])
    monkeypatch.setattr(client._avalon.http, "request_mcp_json", call)
    assert call.await_args_list[0].args == ("call_tool", "content.create-audio", {"content": "Hallo", "output_file": "/tmp/test.mp3", "voice": "josie"})
    assert call.await_args_list[1].args == ("call_tool", "news.ai_search", {"query": "topic", "days": 1, "max_results": 5})
    assert call.await_args_list[2].args == ("call_tool", "news.ai_fetch", {"urls": ["https://example.test"], "query": "topic"})
    assert isinstance(news[0], NewsSearchResult)
    assert news[0].snippet == "Text"
    assert isinstance(content[0], NewsContentResponse)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no"])
