import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from avalon.client.avalon_mcp import AvalonMcpClient
from avalon.client.avalon_mcp.models import (
    BatchCategoryItem,
    Mail,
    MailAttachmentResponse,
    MailMessage,
    MailSender,
)


def run(coroutine):
    return asyncio.run(coroutine)


class FakeTransport:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def request_mcp_json(self, operation, tool, arguments, *, timeout=None):
        self.calls.append((operation, tool, arguments, timeout))
        response = self.responses.get(tool)
        if isinstance(response, Exception):
            raise response
        return response


def test_tavily_client_forwards_arguments_and_deserializes_results():
    async def exercise():
        transport = FakeTransport({
            "tavily.search": {"result": [{"title": "A", "url": "https://example.test", "snippet": "S", "published_date": None, "score": 1}]},
            "tavily.extract": {"result": [{"url": "https://example.test", "content": "Text"}]},
        })
        client = AvalonMcpClient(transport)
        assert (await client.tavily.search("q", topic="news", time_range="day", country="germany", include_domains=["example.com"], exclude_domains=["blocked.example"]))[0].title == "A"
        assert (await client.tavily.extract(["https://example.test"]))[0].content == "Text"
        return transport.calls

    assert run(exercise()) == [
        ("call_tool", "tavily.search", {"query": "q", "topic": "news", "time_range": "day", "max_results": 10, "country": "germany", "include_domains": ["example.com"], "exclude_domains": ["blocked.example"]}, None),
        ("call_tool", "tavily.extract", {"urls": ["https://example.test"], "query": None}, None),
    ]


@pytest.mark.parametrize("domains", [None, []])
def test_search_clients_omit_empty_domain_filters(domains):
    async def exercise():
        transport = FakeTransport({"web.ai_search": {"result": []}, "news.ai_search": {"result": []}})
        client = AvalonMcpClient(transport)
        await client.web.ai_search("topic", include_domains=domains, exclude_domains=domains)
        await client.news.ai_search("topic", include_domains=domains, exclude_domains=domains)
        return transport.calls

    assert run(exercise()) == [
        ("call_tool", "web.ai_search", {"query": "topic", "max_results": 10}, None),
        ("call_tool", "news.ai_search", {"query": "topic", "days": 1, "max_results": 10}, None),
    ]


def test_mcp_namespaces_use_shared_transport_and_serialize_models():
    async def exercise():
        transport = FakeTransport({
            "content.create-audio": {"result": None}, "file.copy": {"result": None},
            "mail.create_categories": {"result": None}, "mail.set_categories": {"result": None},
            "mail.set_categories_batch": {"result": None}, "mail.set_provider": {"result": None},
            "mail.unset_categories": {"result": None}, "music.play_tracks": {"result": None},
            "workflow.execute": {"workflow_execution_id": 3},
        })
        client = AvalonMcpClient(transport)
        await client.content.create_audio("hello", "/tmp/a.mp3", timeout=3)
        await client.file.copy("a", "b")
        await client.mail.create_categories(["inbox"])
        await client.mail.set_categories("m", ["inbox"], archive=True, mark_unread=False)
        await client.mail.set_categories_batch([BatchCategoryItem(message_id="m", categories=["inbox"])])
        await client.mail.set_provider("gmail")
        await client.mail.unset_categories("m", ["inbox"])
        await client.music.play_tracks([1, 2])
        assert (await client.workflow.execute("sync", {"value": True})).workflow_execution_id == 3
        return transport.calls

    calls = run(exercise())
    assert calls[0] == ("call_tool", "content.create-audio", {"content": "hello", "output_file": "/tmp/a.mp3", "voice": "default"}, 3)
    assert calls[4][2] == {"items": [{"message_id": "m", "categories": ["inbox"], "archive": False, "mark_unread": None}]}
    assert {call[1] for call in calls} == {"content.create-audio", "file.copy", "mail.create_categories", "mail.set_categories", "mail.set_categories_batch", "mail.set_provider", "mail.unset_categories", "music.play_tracks", "workflow.execute"}


def test_mcp_responses_are_deserialized_and_dates_serialized():
    async def exercise():
        transport = FakeTransport({
            "mail.get_attachment": {"file_name": "a.txt", "mime_type": "text/plain", "content_base64": "YQ=="},
            "mail.get_categories": {"result": ["inbox"]},
            "mail.get_mail": {"message_id": "m", "is_read": True, "internal_date": "2026-01-02T03:04:05Z", "subject": "Hi", "sender": {"name": "Flo", "email_address": "flo@example.test"}, "thread_id": None, "body_mime_type": "text/plain", "body_content": "body", "attachments": []},
            "mail.get_messages": {"result": [{"message_id": "m", "thread_id": None, "internal_date": "2026-01-02T03:04:05Z", "subject": "Hi", "sender": "Flo", "is_read": True}]},
            "mail.get_messages_by_thread": {"result": [{"message_id": "thread-message", "thread_id": "thread", "internal_date": "2026-01-02T03:04:05Z", "subject": "Thread", "sender": "Ingrid", "is_read": False}]},
            "mail.get_provider_stats": {"all_messages_count": 1, "inbox_messages_count": 1, "inbox_unread_count": 0, "oldest_message_date": None, "newest_message_date": None, "oldest_inbox_message_date": None},
            "memories.forget_memory": {"id": 1, "deleted": True},
            "memories.save_memory": {"id": 1, "content": "memory", "category": None, "tags": [], "created_at": "2026-01-02T03:04:05Z", "updated_at": "2026-01-02T03:04:05Z"},
            "memories.search_memories": {"memories": []},
            "memories.update_memory": {"id": 1, "content": "memory", "category": None, "tags": [], "created_at": "2026-01-02T03:04:05Z", "updated_at": "2026-01-02T03:04:05Z"},
            "web.ai_search": {"result": [{"title": "ai", "url": "https://example.test", "snippet": "text", "published_date": None, "score": 0.9}]},
            "web.ai_fetch": {"result": [{"url": "https://example.test", "content": "# Text"}]},
            "web.httpx_fetch": {"url": "https://example.test", "content": "text", "truncated": False}, "news.ai_fetch": {"result": [{"url": "https://example.test", "content": "text"}]},
            "news.ai_search": {"result": [{"title": "news", "url": "https://example.test", "snippet": "text", "published_date": None, "score": 0.5}]}, "web.serp_search": {"result": [{"title": "web", "url": "https://example.test", "snippet": "text"}]},
        })
        client = AvalonMcpClient(transport)
        attachment = await client.mail.get_attachment("m", "a")
        assert isinstance(attachment, MailAttachmentResponse)
        assert attachment.file_name == "a.txt"
        assert await client.mail.get_categories() == ["inbox"]
        mail = await client.mail.get_mail("m")
        assert isinstance(mail, Mail)
        assert isinstance(mail.sender, MailSender)
        assert mail.sender.name == "Flo"
        messages = await client.mail.get_messages("inbox", since=datetime(2026, 1, 1, tzinfo=timezone.utc))
        assert isinstance(messages[0], MailMessage)
        assert messages[0].message_id == "m"
        thread_messages = await client.mail.get_messages_by_thread("thread")
        assert isinstance(thread_messages[0], MailMessage)
        assert thread_messages[0].message_id == "thread-message"
        assert (await client.mail.get_provider_stats()).all_messages_count == 1
        assert (await client.memories.forget_memory(1)).deleted is True
        assert (await client.memories.save_memory("memory")).id == 1
        assert (await client.memories.search_memories("memory")).memories == []
        assert (await client.memories.update_memory(1, "memory")).tags == []
        assert (await client.web.httpx_fetch("https://example.test")).truncated is False
        assert (await client.news.ai_fetch(["https://example.test"], "topic"))[0].content == "text"
        assert (await client.news.ai_search("topic", include_domains=["news.example"], exclude_domains=["blocked.example"]))[0].snippet == "text"
        assert (await client.web.serp_search("topic"))[0].title == "web"
        assert (await client.web.ai_search("topic", 3, include_domains=["web.example"], exclude_domains=["blocked.example"], timeout=7))[0].published_date is None
        assert (await client.web.ai_fetch(["https://example.test"], "topic", timeout=8))[0].content == "# Text"
        return transport.calls

    calls = run(exercise())
    assert calls[3][2]["since"] == "2026-01-01T00:00:00Z"
    assert calls[-6:] == [
        ("call_tool", "web.httpx_fetch", {"url": "https://example.test"}, None),
        ("call_tool", "news.ai_fetch", {"urls": ["https://example.test"], "query": "topic"}, None),
        ("call_tool", "news.ai_search", {"query": "topic", "days": 1, "max_results": 10, "include_domains": ["news.example"], "exclude_domains": ["blocked.example"]}, None),
        ("call_tool", "web.serp_search", {"keywords": "topic", "mode": "text", "timelimit": None, "unseen": False, "max_results": 5, "region": "us-en"}, None),
        ("call_tool", "web.ai_search", {"query": "topic", "max_results": 3, "include_domains": ["web.example"], "exclude_domains": ["blocked.example"]}, 7),
        ("call_tool", "web.ai_fetch", {"urls": ["https://example.test"], "query": "topic"}, 8),
    ]


@pytest.mark.parametrize(
    ("category", "is_omitted", "expected_arguments"),
    [
        (None, True, {"id": 1, "content": "memory", "tags": None}),
        (None, False, {"id": 1, "content": "memory", "category": None, "tags": None}),
        ("general", False, {"id": 1, "content": "memory", "category": "general", "tags": None}),
    ],
)
def test_update_memory_distinguishes_omitted_and_null_category(category, is_omitted, expected_arguments):
    async def exercise():
        transport = FakeTransport({
            "memories.update_memory": {
                "id": 1,
                "content": "memory",
                "category": None,
                    "tags": [],
                "created_at": "2026-01-02T03:04:05Z",
                "updated_at": "2026-01-02T03:04:05Z",
            },
        })
        client = AvalonMcpClient(transport)
        if is_omitted:
            await client.memories.update_memory(1, "memory")
        else:
            await client.memories.update_memory(1, "memory", category=category)
        return transport.calls[0]

    assert run(exercise()) == ("call_tool", "memories.update_memory", expected_arguments, None)


def test_mcp_errors_and_validation_errors_propagate():
    async def exercise():
        transport = FakeTransport({"mail.get_categories": RuntimeError("tool failure"), "mail.get_attachment": {}})
        client = AvalonMcpClient(transport)
        with pytest.raises(RuntimeError, match="tool failure"):
            await client.mail.get_categories()
        with pytest.raises(ValidationError):
            await client.mail.get_attachment("m", "a")

    run(exercise())
