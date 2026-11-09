import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from avalon_client.mcp import AvalonMcpClient
from avalon_client.mcp.models import BatchCategoryItem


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
        assert (await client.workflow.execute("sync", {"value": True})).root == {"workflow_execution_id": 3}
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
            "mail.get_messages_by_thread": {"result": []},
            "mail.get_provider_stats": {"all_messages_count": 1, "inbox_messages_count": 1, "inbox_unread_count": 0, "oldest_message_date": None, "newest_message_date": None, "oldest_inbox_message_date": None},
            "memories.forget_memory": {"id": 1, "deleted": True},
            "memories.save_memory": {"id": 1, "content": "memory", "category": None, "tags": None, "created_at": "2026-01-02T03:04:05Z", "updated_at": "2026-01-02T03:04:05Z"},
            "memories.search_memories": {"memories": []},
            "memories.update_memory": {"id": 1, "content": "memory", "category": None, "tags": [], "created_at": "2026-01-02T03:04:05Z", "updated_at": "2026-01-02T03:04:05Z"},
            "web.get_content": {"content": "text", "cached": False}, "web.news_get_content": {"result": [{"content": "text"}]},
            "web.news_search": {"result": [{"title": "news", "image": None}]}, "web.search": {"result": [{"title": "web"}]},
        })
        client = AvalonMcpClient(transport)
        assert (await client.mail.get_attachment("m", "a")).file_name == "a.txt"
        assert await client.mail.get_categories() == ["inbox"]
        assert (await client.mail.get_mail("m")).sender.name == "Flo"
        assert (await client.mail.get_messages("inbox", since=datetime(2026, 1, 1, tzinfo=timezone.utc)))[0].message_id == "m"
        assert await client.mail.get_messages_by_thread("thread") == []
        assert (await client.mail.get_provider_stats()).all_messages_count == 1
        assert await client.memories.forget_memory(1) == {"id": 1, "deleted": True}
        assert (await client.memories.save_memory("memory")).id == 1
        assert (await client.memories.search_memories("memory")).memories == []
        assert (await client.memories.update_memory(1, "memory")).tags == []
        assert (await client.web.get_content("https://example.test")).root["cached"] is False
        assert (await client.web.news_get_content(["https://example.test"], "topic"))[0].root == {"content": "text"}
        assert (await client.web.news_search("topic"))[0].root["image"] is None
        assert (await client.web.search("topic"))[0].root == {"title": "web"}
        return transport.calls

    calls = run(exercise())
    assert calls[3][2]["since"] == "2026-01-01T00:00:00Z"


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
                "tags": None,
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
