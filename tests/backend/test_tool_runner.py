from collections.abc import AsyncIterator
import json
from pathlib import Path

import pytest

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import TechnicalMessage
from avalon.backend.services.tool_runner import ToolRunner


TOOL_CALL = {
    "function": {
        "name": "web.serp_search",
        "arguments": {"keywords": "Avalon"},
    }
}


class FakeRuntime:
    def __init__(self, responses: list[list[dict[str, object]]]) -> None:
        self.responses = responses
        self.requests: list[list[dict[str, object]]] = []

    async def generate_tool_response_stream(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]],
    ) -> AsyncIterator[dict[str, object]]:
        del tools
        self.requests.append([dict(message) for message in messages])
        response = self.responses[len(self.requests) - 1]
        for chunk in response:
            yield chunk


class FakeMcpClient:
    def __init__(self, error: Exception | None = None, result: object = None) -> None:
        self.error = error
        self.result = {"result": "found"} if result is None else result
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def list_tools(self) -> list[dict[str, object]]:
        return [{"type": "function", "function": {"name": "web.serp_search"}}]

    async def call_tool(
        self, name: str, arguments: dict[str, object]
    ) -> object:
        self.calls.append((name, arguments))
        if self.error is not None:
            raise self.error
        return self.result


@pytest.fixture(autouse=True)
def clear_tool_definition_cache() -> None:
    ToolRunner._tool_definition_cache.clear()


@pytest.fixture
def repository(tmp_path: Path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    repository = ChatRepository(create_session_factory(engine))
    try:
        yield repository
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_stream_response_yields_text_chunks_immediately() -> None:
    runtime = FakeRuntime(
        [[{"content": "Hallo "}, {"content": "Flo"}]]
    )
    client = FakeMcpClient()
    runner = ToolRunner(runtime, lambda agent_id, chat_id: client)

    stream = runner.stream_response(
        1,
        [{"role": "user", "content": "Hallo"}],
        "Chat: Test", 1,
    )

    assert await anext(stream) == "Hallo "
    assert await anext(stream) == "Flo"

    with pytest.raises(StopAsyncIteration):
        await anext(stream)


@pytest.mark.asyncio
async def test_stream_response_continues_after_tool_call() -> None:
    runtime = FakeRuntime(
        [
            [
                {"content": "Ich schaue nach. "},
                {"content": "", "tool_calls": [TOOL_CALL]},
            ],
            [
                {"content": "Gefunden: "},
                {"content": "Avalon."},
            ],
        ]
    )
    client = FakeMcpClient()
    runner = ToolRunner(runtime, lambda agent_id, chat_id: client)

    chunks = [
        chunk
        async for chunk in runner.stream_response(
            1,
            [{"role": "user", "content": "Suche Avalon"}],
                "Chat: Test", 1,
        )
    ]

    assert chunks == [
        "Ich schaue nach. ",
        "Gefunden: ",
        "Avalon.",
    ]
    assert client.calls == [("web.serp_search", {"keywords": "Avalon"})]

    second_request = runtime.requests[1]
    assert second_request[-2] == {
        "role": "assistant",
        "content": "Ich schaue nach. ",
        "tool_calls": [TOOL_CALL],
    }
    assert second_request[-1] == {
        "role": "tool",
        "content": '{"result": "found"}',
    }


@pytest.mark.asyncio
async def test_stream_response_keeps_prior_text_visible_when_tool_fails() -> None:
    runtime = FakeRuntime(
        [
            [
                {"content": "Ich versuche es. "},
                {"content": "", "tool_calls": [TOOL_CALL]},
            ]
        ]
    )
    client = FakeMcpClient(RuntimeError("tool failed"))
    runner = ToolRunner(runtime, lambda agent_id, chat_id: client)

    stream = runner.stream_response(
        1,
        [{"role": "user", "content": "Suche Avalon"}],
        "Chat: Test", 1,
    )

    assert await anext(stream) == "Ich versuche es. "

    with pytest.raises(RuntimeError, match="MCP tools/call failed"):
        await anext(stream)


@pytest.mark.asyncio
async def test_persists_complete_successful_web_search_response(repository) -> None:
    chat = repository.create_chat("Search")
    result = {
        "structuredContent": {
            "result": [
                {
                    "title": "Avalon",
                    "snippet": "Local AI",
                    "url": "https://example.test/avalon",
                },
                {"title": "Docs", "url": "https://example.test/docs"},
            ]
        }
    }
    runtime = FakeRuntime([
        [{"tool_calls": [TOOL_CALL]}],
        [{"content": "Gefunden."}],
    ])
    runner = ToolRunner(
        runtime,
        lambda agent_id, chat_id: FakeMcpClient(result=result),
        repository,
    )

    assert [
        chunk async for chunk in runner.stream_response(
            1, [{"role": "user", "content": "Suche Avalon"}], "Chat: Search", chat.id
        )
    ] == ["Gefunden."]

    messages = repository.get_messages(chat.id)
    assert len(messages) == 1
    stored = messages[0]
    assert isinstance(stored, TechnicalMessage)
    assert (stored.type, stored.tool, stored.display, stored.context) == (
        "tool_result", "web.serp_search", False, True
    )
    assert json.loads(stored.messages) == result


@pytest.mark.asyncio
async def test_persists_each_distinct_web_search_in_order(repository) -> None:
    chat = repository.create_chat("Search")
    second_call = {"function": {"name": "web.serp_search", "arguments": {"keywords": "Docs"}}}

    class Client(FakeMcpClient):
        async def call_tool(self, name, arguments):
            self.calls.append((name, arguments))
            return {"query": arguments["keywords"], "url": f"https://example.test/{arguments['keywords']}"}

    runtime = FakeRuntime([
        [{"tool_calls": [TOOL_CALL]}],
        [{"tool_calls": [second_call]}],
        [{"content": "Fertig."}],
    ])
    runner = ToolRunner(runtime, lambda agent_id, chat_id: Client(), repository)

    assert [
        chunk async for chunk in runner.stream_response(1, [], "Chat: Search", chat.id)
    ] == ["Fertig."]

    stored = repository.get_messages(chat.id)
    assert [json.loads(message.messages)["query"] for message in stored] == ["Avalon", "Docs"]
    assert [message.seq for message in stored] == [1, 2]


@pytest.mark.asyncio
async def test_does_not_persist_other_tools_or_mcp_error_results(repository) -> None:
    chat = repository.create_chat("Search")
    other_call = {"function": {"name": "web.httpx_fetch", "arguments": {"url": "https://example.test"}}}
    runtime = FakeRuntime([
        [{"tool_calls": [other_call]}],
        [{"tool_calls": [TOOL_CALL]}],
        [{"content": "Fertig."}],
    ])

    class Client(FakeMcpClient):
        async def call_tool(self, name, arguments):
            self.calls.append((name, arguments))
            return {"isError": True, "content": [{"type": "text", "text": "failed"}]}

    runner = ToolRunner(runtime, lambda agent_id, chat_id: Client(), repository)
    assert [chunk async for chunk in runner.stream_response(1, [], "Chat: Search", chat.id)] == ["Fertig."]
    assert repository.get_messages(chat.id) == []


@pytest.mark.asyncio
async def test_persistence_failure_is_not_silently_ignored() -> None:
    class FailingRepository:
        def add_technical_message(self, *args, **kwargs):
            raise RuntimeError("database unavailable")

    runtime = FakeRuntime([[{"tool_calls": [TOOL_CALL]}]])
    runner = ToolRunner(runtime, lambda agent_id, chat_id: FakeMcpClient(), FailingRepository())

    with pytest.raises(RuntimeError, match="database unavailable"):
        _ = [chunk async for chunk in runner.stream_response(1, [], "Chat: Search", 1)]


@pytest.mark.asyncio
async def test_recall_result_is_available_to_model_but_not_persisted(repository) -> None:
    chat = repository.create_chat("Recall")
    call = {"function": {"name": "recall_memory", "arguments": {"query": "Projekt Solar"}}}
    runtime = FakeRuntime([[{"tool_calls": [call]}], [{"content": "Erledigt."}]])
    client = FakeMcpClient(result={"chats": [{"summary": "geheime historische Details"}]})
    runner = ToolRunner(runtime, lambda agent_id, chat_id: client, repository)
    assert [chunk async for chunk in runner.stream_response(chat.agent_id, [], "Recall", chat.id)] == ["Erledigt."]
    assert "geheime historische Details" in runtime.requests[1][-1]["content"]
    assert repository.get_messages(chat.id) == []


@pytest.mark.asyncio
@pytest.mark.parametrize("result, expected", [
    ({"result": [{"url": "https://example.test"}]}, True),
    ({"isError": True, "content": [{"type": "text", "text": "failed"}]}, False),
])
async def test_persists_only_successful_tavily_web_search(repository, result, expected):
    chat = repository.create_chat("Tavily search")
    call = {"function": {"name": "web.ai_search", "arguments": {"query": "Avalon"}}}
    runtime = FakeRuntime([[{"tool_calls": [call]}], [{"content": "Fertig."}]])
    runner = ToolRunner(runtime, lambda agent_id, chat_id: FakeMcpClient(result=result), repository)
    assert [chunk async for chunk in runner.stream_response(1, [], "Chat: Search", chat.id)] == ["Fertig."]
    messages = repository.get_messages(chat.id)
    assert len(messages) == int(expected)
    if expected:
        assert messages[0].tool == "web.ai_search"
        assert json.loads(messages[0].messages) == result
