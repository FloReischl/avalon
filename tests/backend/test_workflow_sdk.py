"""Focused contracts for the workflow micro-SDK confirmation call."""

import asyncio
import json

import httpx
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from mcp import types as mcp_types

sys.path.insert(0, str(Path(__file__).parents[2] / "workflows"))

import avalon_workflows.client as client_module
from avalon_workflows import (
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
                "backend_url": "http://192.168.178.60:8095/",
                "workflow_execution_id": 42,
                "bearer_token": "parent-agent-token",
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
        "url": "http://192.168.178.60:8095/api/v1/workflow-executions/42/confirmation",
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


def test_mail_methods_delegate_to_the_matching_mcp_capability(monkeypatch) -> None:
    calls: list[tuple[str, dict[str, object]]] = []
    results: dict[str, object] = {
        "mail.get_provider_stats": STATS,
        "mail.get_messages": {"result": [MESSAGE]},
        "mail.get_messages_by_thread": {"result": [MESSAGE]},
        "mail.get_mail": MAIL,
        "mail.get_attachment": ATTACHMENT,
        "mail.get_categories": {"result": ["Project"]},
        "mail.set_categories_batch": None,
    }

    async def fake_call_tool(_operation: str, name: str, arguments: dict[str, object], **_kwargs) -> object:
        calls.append((name, arguments))
        return results.get(name)

    client = workflow_client()
    monkeypatch.setattr(client._avalon.http, "request_mcp_json", fake_call_tool)
    timestamp = datetime(2026, 10, 1, tzinfo=timezone.utc)

    assert asyncio.run(client.set_mail_provider("gmail")) is None
    assert asyncio.run(client.get_mail_provider_stats()) == STATS
    assert asyncio.run(
        client.get_mail_messages("INBOX", since=timestamp, before=None)
    ) == [MESSAGE]
    assert asyncio.run(client.get_mail_messages_by_thread("thread-1")) == [MESSAGE]
    assert asyncio.run(client.get_mail("message-1", as_text=False)) == MAIL
    assert asyncio.run(client.get_mail_attachment("message-1", "attachment-1")) == ATTACHMENT
    assert asyncio.run(client.get_mail_categories()) == ["Project"]
    assert asyncio.run(client.create_mail_categories(["Project"])) is None
    assert asyncio.run(
        client.set_mail_categories("message-1", ["Project"], archive=True, mark_unread=True)
    ) is None
    assert asyncio.run(
        client.set_mail_categories_batch([{"message_id": "message-1", "categories": ["Project"]}])
    ) is None
    assert asyncio.run(client.unset_mail_categories("message-1", ["Project"])) is None

    assert calls == [
        ("mail.set_provider", {"provider": "gmail"}),
        ("mail.get_provider_stats", {}),
        ("mail.get_messages", {"category": "INBOX", "since": "2026-10-01T00:00:00Z", "before": None}),
        ("mail.get_messages_by_thread", {"thread_id": "thread-1"}),
        ("mail.get_mail", {"message_id": "message-1", "as_text": False}),
        ("mail.get_attachment", {"message_id": "message-1", "attachment_id": "attachment-1"}),
        ("mail.get_categories", {}),
        ("mail.create_categories", {"categories": ["Project"]}),
        (
            "mail.set_categories",
            {
                "message_id": "message-1",
                "categories": ["Project"],
                "archive": True,
                "mark_unread": True,
            },
        ),
        (
            "mail.set_categories_batch",
            {
                "items": [{"message_id": "message-1", "categories": ["Project"], "archive": False, "mark_unread": None}],
            },
        ),
        ("mail.unset_categories", {"message_id": "message-1", "categories": ["Project"]}),
    ]


def test_mail_methods_preserve_mcp_errors(monkeypatch) -> None:
    async def failing_call_tool(_operation: str, _name: str, _arguments: dict[str, object], **_kwargs) -> object:
        raise RuntimeError("MCP denied the call")

    client = workflow_client()
    monkeypatch.setattr(client._avalon.http, "request_mcp_json", failing_call_tool)

    with pytest.raises(RuntimeError, match="MCP denied the call"):
        asyncio.run(client.get_mail_categories())


def test_mail_method_optional_parameters_use_the_mcp_defaults(monkeypatch) -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    async def fake_call_tool(_operation: str, name: str, arguments: dict[str, object], **_kwargs) -> object:
        calls.append((name, arguments))
        return {"result": []} if name == "mail.get_messages" else MAIL

    client = workflow_client()
    monkeypatch.setattr(client._avalon.http, "request_mcp_json", fake_call_tool)

    assert asyncio.run(client.get_mail_messages("INBOX")) == []
    assert asyncio.run(client.get_mail("message-1")) == MAIL
    assert asyncio.run(client.set_mail_categories("message-1", ["Project"])) is None

    assert calls == [
        ("mail.get_messages", {"category": "INBOX", "since": None, "before": None}),
        ("mail.get_mail", {"message_id": "message-1", "as_text": True}),
        (
            "mail.set_categories",
            {
                "message_id": "message-1",
                "categories": ["Project"],
                "archive": False,
                "mark_unread": None,
            },
        ),
    ]


def test_mcp_serializes_mail_message_datetime_arguments_as_json() -> None:
    since = datetime(2026, 10, 1, 12, 30, tzinfo=timezone.utc)
    request = mcp_types.CallToolRequest(
        params=mcp_types.CallToolRequestParams(
            name="mail.get_messages",
            arguments={"category": "INBOX", "since": since, "before": None},
        )
    )

    assert request.model_dump(
        by_alias=True,
        mode="json",
        exclude_unset=True,
    ) == {
        "params": {
            "name": "mail.get_messages",
            "arguments": {
                "category": "INBOX",
                "since": "2026-10-01T12:30:00Z",
                "before": None,
            },
        }
    }


def test_audio_voice_and_typed_news_are_preserved(monkeypatch) -> None:
    from unittest.mock import AsyncMock
    from app.services.models import NewsContentResponse, NewsSearchResult

    client = workflow_client()
    call = AsyncMock(side_effect=[None, {"result": [{"title": "News", "url": "https://example.test", "teaser": "Text", "published_date": None, "score": 1}]}, {"result": [{"url": "https://example.test", "content": "Article"}]}])
    monkeypatch.setattr(client._avalon.http, "request_mcp_json", call)
    asyncio.run(client.create_audio("Hallo", Path("/tmp/test.mp3"), "luise"))
    news = asyncio.run(client.web_news_search("topic"))
    content = asyncio.run(client.web_news_get_content("https://example.test", "topic"))
    assert call.await_args_list[0].args == ("call_tool", "content.create-audio", {"content": "Hallo", "output_file": "/tmp/test.mp3", "voice": "luise"})
    assert isinstance(news[0], NewsSearchResult)
    assert isinstance(content[0], NewsContentResponse)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no"])
