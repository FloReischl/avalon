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


def test_workflow_client_passes_invocation_id_and_non_interactive_headers(monkeypatch) -> None:
    received = {}

    def make_client(**kwargs):
        received.update(kwargs)
        return object()

    monkeypatch.setattr(client_module, "AvalonClient", make_client)
    AvalonWorkflowClient({"avalon": {
        "backend_url": "http://avalon.test", "workflow_execution_id": 42,
        "agent_key": "parent-agent", "invocation_id": "turn-1", "non_interactive": True,
    }})

    assert received["default_headers"] == {
        "X-Avalon-Non-Interactive": "true", "X-Avalon-Invocation-ID": "turn-1",
    }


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


def test_llm_loads_agent_once_and_preserves_overrides() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    client = workflow_client()
    agent = SimpleNamespace(key="parent-agent", persona="Persona", instructions="Instructions")
    get_all = AsyncMock(return_value=[agent])
    generate = AsyncMock(return_value=SimpleNamespace(content="Answer"))
    client.api.agents.get_all = get_all
    client.api.llm.generate_text = generate

    async def run():
        try:
            assert await client.llm("Explicit", persona=None, instructions="Custom", output_json_schema={"type": "object"}, model_key="qwen") == "Answer"
            get_all.assert_not_awaited()
            assert await client.llm("Question") == "Answer"
            assert await client.llm("Again", persona="Other") == "Answer"
            assert await client.get_agent() is agent
        finally:
            await client.close()

    asyncio.run(run())
    get_all.assert_awaited_once_with(timeout=3600)
    assert generate.await_args_list[0].args[0].output_json_schema == {"type": "object"}
    assert generate.await_args_list[0].args[0].model_key == "qwen"
    assert generate.await_args_list[1].args[0].output_json_schema is None
    assert generate.await_args_list[1].args[0].model_key is None
    messages = [call.args[0].messages for call in generate.await_args_list]
    assert [(m.role, m.content) for m in messages[0]] == [
        ("system", "Custom"), ("user", "Explicit")
    ]
    assert [(m.role, m.content) for m in messages[1]] == [
        ("system", "Persona"), ("system", "Instructions"), ("user", "Question")
    ]
    assert [(m.role, m.content) for m in messages[2]] == [
        ("system", "Other"), ("system", "Instructions"), ("user", "Again")
    ]


def test_get_agent_shares_concurrent_load_and_reports_missing_agent() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    client = workflow_client()
    agent = SimpleNamespace(key="parent-agent", persona="Persona", instructions="Instructions")

    async def fetch(*, timeout):
        await asyncio.sleep(0)
        return [agent]

    get_all = AsyncMock(side_effect=fetch)
    client.api.agents.get_all = get_all

    async def run():
        try:
            assert await asyncio.gather(client.get_agent(), client.get_agent()) == [agent, agent]
            get_all.assert_awaited_once()
        finally:
            await client.close()

    asyncio.run(run())

    missing = workflow_client()
    missing.api.agents.get_all = AsyncMock(return_value=[])

    async def run_missing():
        try:
            with pytest.raises(LookupError, match="Agent 'parent-agent' does not exist"):
                await missing.get_agent()
        finally:
            await missing.close()

    asyncio.run(run_missing())


def test_get_agent_uses_official_agents_api() -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/ui/token":
            assert request.url.params["agent_key"] == "parent-agent"
            return httpx.Response(200, json={"agentBearerToken": "token"})
        assert request.url.path == "/api/v1/agents"
        assert request.headers["Authorization"] == "Bearer token"
        return httpx.Response(200, json=[
            {"id": 1, "key": "other", "name": "Other", "icon": "", "portrait_url": "", "persona": "Other", "instructions": "Other", "voice": "josie"},
            {"id": 2, "key": "parent-agent", "name": "Parent", "icon": "", "portrait_url": "", "persona": "Persona", "instructions": "Instructions", "voice": "gabriele"},
        ])

    async def run():
        client = workflow_client()
        await client.client.http._http.aclose()
        client.client.http._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            agent = await client.get_agent()
            assert (agent.key, agent.persona, agent.instructions, agent.voice) == ("parent-agent", "Persona", "Instructions", "gabriele")
            assert await client.get_agent() is agent
        finally:
            await client.close()

    asyncio.run(run())
    assert len(requests) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no"])
