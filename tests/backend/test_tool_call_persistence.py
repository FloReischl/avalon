"""Web tool persistence and cache behavior across MCP calls."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from mcp import Client
from sqlalchemy import select

from avalon.backend.mcp.server import AuthorizedMcpServer
from avalon.backend.mcp.web import register_web_tools
from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import ChatToolCallResult, ToolCallResult, ToolSearchHit
from avalon.backend.persistence.tool_call_repository import ToolCallRepository, cache_key, normalize_cache_url
from avalon.backend.persistence.web_read_history_repository import WebReadHistoryRepository
from avalon.backend.services.web_search import WebSearchService
from avalon.shared.service_models import AiWebContentResponse, AiWebSearchResult, WebContentResponse, WebSearchResult


@pytest.fixture
def storage(tmp_path):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    try:
        yield factory, ToolCallRepository(factory, tmp_path / "tool_calls")
    finally:
        engine.dispose()


def test_normalization_removes_only_agreed_tracking_parameters():
    assert normalize_cache_url("https://Example.test/A?id=1&utm_source=x&lang=de&gclid=y#part") == "https://Example.test/A?id=1&lang=de#part"
    assert normalize_cache_url("http://example.test/a?utm_custom=x&fbclid=y&id=2#part") == "http://example.test/a?utm_custom=x&fbclid=y&id=2#part"
    assert normalize_cache_url("https://example.test/?utm_campaign=x") == "https://example.test/"


def test_search_cache_expires_after_twelve_hours_and_preserves_history(storage):
    factory, repository = storage
    key = cache_key("web.serp_search", {"keywords": "Avalon", "mode": "news"})
    saved = repository.save_search("web.serp_search", key, "Search results for Avalon", {"keywords": "Avalon"}, [
        {"title": "First", "url": "https://example.test/", "snippet": "Example"},
    ])
    assert repository.find_cached("web.serp_search", key, now=saved.created_at + timedelta(hours=11)).ext_id == saved.ext_id
    assert repository.find_cached("web.serp_search", key, now=saved.created_at + timedelta(hours=12)) is None
    assert Path(saved.content_file).is_file()
    assert "https://example.test/" in Path(saved.markdown_file).read_text()
    with factory() as session:
        assert session.get(ToolCallResult, saved.id) is not None
        assert session.scalar(select(ToolSearchHit)).snippet == "Example"


def test_tavily_search_cache_expires_after_twelve_hours(storage):
    _, repository = storage
    result = repository.save_search("tavily.search", "key", "Search", {"query": "q"}, [])
    assert repository.find_cached("tavily.search", "key", now=result.created_at + timedelta(hours=11)) is not None
    assert repository.find_cached("tavily.search", "key", now=result.created_at + timedelta(hours=12)) is None


def test_failed_fetch_storage_cleans_up_files(storage, monkeypatch, tmp_path):
    _, repository = storage
    original_write = Path.write_text

    def fail_markdown(path, data, *args, **kwargs):
        if path.suffix == ".md":
            raise OSError("disk full")
        return original_write(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_markdown)
    with pytest.raises(OSError, match="disk full"):
        repository.save_fetch("web.httpx_fetch", "key", "https://example.test", "markdown", "<p>original</p>", "html")
    assert list((tmp_path / "tool_calls").iterdir()) == []


def test_chat_association_preserves_turn_anchor_and_checks_agent(storage):
    factory, repository = storage
    chats = ChatRepository(factory)
    chat = chats.create_chat("Test")
    first = repository.save_fetch("tavily.extract", "one", "https://example.test/1", "one")
    second = repository.save_fetch("tavily.extract", "two", "https://example.test/2", "two")
    chats.add_message(chat.id, "user", "First turn")
    repository.associate(chat.id, first.id, "turn-1")
    chats.add_technical_message(chat.id, type="tool_result", tool="tavily.extract", display=False, context=True, messages="{}")
    repository.associate(chat.id, second.id, "turn-1")
    chats.add_message(chat.id, "user", "Second turn")
    repository.associate(chat.id, first.id, "turn-2")
    with factory() as session:
        rows = list(session.scalars(select(ChatToolCallResult).order_by(ChatToolCallResult.id)))
        assert [row.turn_seq for row in rows] == [1, 1, 3]
    with pytest.raises(PermissionDenied):
        repository.associate(chat.id, first.id, "turn-3", agent_id=999999)


@pytest.mark.asyncio
async def test_four_tools_cache_independently_and_associate_chat(storage):
    factory, repository = storage
    chat = ChatRepository(factory).create_chat("Test")
    calls = []

    class Search:
        async def search(self, keywords, mode, timelimit, unseen, max_results, region):
            calls.append(("serp", keywords))
            return [WebSearchResult(title="A", url="https://example.test/a", snippet="S")]

    class Content:
        _MAX_CONTENT_CHARS = 10000

        async def get_full_content(self, url):
            calls.append(("httpx", url))
            return WebContentResponse(url=url, content="x" * 12000, truncated=False), "<html>original</html>", "html"

    class Tavily:
        def tavily_search(self, query, topic, time_range, max_results, country, include_domains, exclude_domains):
            calls.append(("ai_search", query, max_results))
            return [AiWebSearchResult(title="A", url="https://example.test/a", snippet="AI snippet", published_date=None, score=1)]

        def tavily_extract(self, urls, query):
            calls.append(("ai_fetch", tuple(urls), query))
            return [AiWebContentResponse(url=url, content=f"Result for {query}") for url in urls]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, Search(), Content(), tavily_web_service=Tavily(), tool_results=repository)
    meta = {"avalon/execution_context": {"chat_id": chat.id, "invocation_id": "turn-1"}}
    second_chat = ChatRepository(factory).create_chat("Second")
    second_meta = {"avalon/execution_context": {"chat_id": second_chat.id, "invocation_id": "turn-2"}}
    returned_ids = []
    async with Client(server, mode="legacy") as client:
        for _ in range(2):
            serp = await client.call_tool("web.serp_search", {"keywords": "Avalon"}, meta=meta)
            httpx = await client.call_tool("web.httpx_fetch", {"url": "https://example.test/a?utm_source=x"}, meta=meta)
            ai_search = await client.call_tool("tavily.search", {"query": "Avalon"}, meta=meta)
            ai_fetch = await client.call_tool("tavily.extract", {"urls": ["https://example.test/a"], "query": "one"}, meta=meta)
            assert not any(result.is_error for result in (serp, httpx, ai_search, ai_fetch))
            assert len(httpx.structured_content["content"]) == 10000
            returned_ids.append((
                serp.structured_content["id"], serp.structured_content["result_ids"],
                httpx.structured_content["id"], ai_search.structured_content["id"],
                ai_search.structured_content["result_ids"], ai_fetch.structured_content["result"][0]["id"],
            ))
        await client.call_tool("tavily.search", {"query": "Avalon", "max_results": 2}, meta=meta)
        await client.call_tool("tavily.extract", {"urls": ["https://example.test/a"], "query": "two"}, meta=meta)
        repeated = await client.call_tool("tavily.extract", {
            "urls": ["https://example.test/a?utm_source=x", "https://example.test/a"], "query": "two",
        }, meta=meta)
        assert repeated.structured_content["result"][0]["id"] == repeated.structured_content["result"][1]["id"]
        await client.call_tool("web.httpx_fetch", {"url": "https://example.test/a"}, meta=second_meta)

    assert [call[0] for call in calls] == ["serp", "httpx", "ai_search", "ai_fetch", "ai_search", "ai_fetch"]
    assert returned_ids[0] == returned_ids[1]
    with factory() as session:
        records = list(session.scalars(select(ToolCallResult)))
        fetch = next(item for item in records if item.tool == "web.httpx_fetch")
        assert len(Path(fetch.markdown_file).read_text()) == 12000
        assert Path(fetch.content_file).read_text() == "<html>original</html>"
        assert fetch.payload["requested_url"] == "https://example.test/a?utm_source=x"
        associations = list(session.scalars(select(ChatToolCallResult)))
        assert len(associations) == 13
        assert next(item for item in associations if item.chat_id == second_chat.id).result_id == fetch.id
        snippet = next(item for item in records if item.tool == "tavily.search" and item.kind == "search_hit")
        assert Path(snippet.markdown_file).read_text() == "AI snippet"


@pytest.mark.asyncio
async def test_tavily_capabilities_cache_by_all_arguments(storage):
    _, repository = storage
    calls = []

    class Tavily:
        def tavily_search(self, query, topic, time_range, max_results, country, include_domains, exclude_domains):
            calls.append((query, topic, time_range, max_results, country, include_domains, exclude_domains))
            return [AiWebSearchResult(title="A", url="https://example.test/a", snippet="S", published_date=None, score=1)]

        def tavily_extract(self, urls, query):
            calls.append((tuple(urls), query))
            return [AiWebContentResponse(url=url, content="x" * 12000) for url in urls]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), object(), tavily_web_service=Tavily(), tool_results=repository)
    async with Client(server, mode="legacy") as client:
        first = await client.call_tool("tavily.search", {"query": "Avalon"})
        repeated = await client.call_tool("tavily.search", {"query": "Avalon"})
        assert first.structured_content["id"] == repeated.structured_content["id"]
        assert first.structured_content["tool"] == "tavily.search"
        for changed in ({"topic": "news"}, {"time_range": "week"}, {"max_results": 2}, {"country": "germany"}, {"include_domains": ["example.com"]}, {"exclude_domains": ["blocked.example"]}):
            other = await client.call_tool("tavily.search", {"query": "Avalon", **changed})
            assert other.structured_content["id"] != first.structured_content["id"]
        first_extract = await client.call_tool("tavily.extract", {"urls": ["https://example.test/a"]})
        repeated_extract = await client.call_tool("tavily.extract", {"urls": ["https://example.test/a?utm_source=x"]})
        queried = await client.call_tool("tavily.extract", {"urls": ["https://example.test/a"], "query": "q"})
        first_item = first_extract.structured_content["result"][0]
        assert first_item["id"] == repeated_extract.structured_content["result"][0]["id"]
        assert first_item["id"] != queried.structured_content["result"][0]["id"]
        assert first_item["truncated"] and len(first_item["content"]) == 10000
        assert repository.get_by_external_id(first_item["id"]).tool == "tavily.extract"
    assert len(calls) == 9


@pytest.mark.asyncio
async def test_unseen_search_is_refreshed_when_read_history_changes(storage):
    factory, repository = storage
    history = WebReadHistoryRepository(factory)
    calls = []

    def provider(query, mode, timelimit, max_results, region):
        calls.append(query)
        return [{"title": "A", "href": "https://example.test/a", "body": "Snippet"}]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, WebSearchService(provider, history=history), object(), tool_results=repository)
    async with Client(server, mode="legacy") as client:
        first = await client.call_tool("web.serp_search", {"keywords": "test", "unseen": True})
        assert len(first.structured_content["result"]) == 1
        history.mark_read("https://example.test/a")
        second = await client.call_tool("web.serp_search", {"keywords": "test", "unseen": True})
        assert second.structured_content["result"] == []
    assert calls == ["test", "test"]


@pytest.mark.asyncio
async def test_expired_search_gets_new_id_and_retains_previous_result(storage):
    factory, repository = storage
    calls = []

    class Search:
        async def search(self, keywords, mode, timelimit, unseen, max_results, region):
            calls.append(keywords)
            return [WebSearchResult(title="A", url="https://example.test/a", snippet="S")]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, Search(), object(), tool_results=repository)
    async with Client(server, mode="legacy") as client:
        first = await client.call_tool("web.serp_search", {"keywords": "test"})
        first_id = first.structured_content["id"]
        with factory.begin() as session:
            entry = session.scalar(select(ToolCallResult).where(ToolCallResult.ext_id == first_id))
            entry.created_at -= timedelta(hours=13)
        second = await client.call_tool("web.serp_search", {"keywords": "test"})
        assert second.structured_content["id"] != first_id
        assert second.structured_content["result_ids"] != first.structured_content["result_ids"]
    assert calls == ["test", "test"]
    with factory() as session:
        assert session.scalar(select(ToolCallResult).where(ToolCallResult.ext_id == first_id)) is not None


@pytest.mark.asyncio
async def test_new_results_schedule_summary_once_but_cache_hits_do_not(storage):
    _, repository = storage
    scheduled = []
    completed = []

    class Summary:
        def defer(self, result, turn):
            scheduled.append(result.ext_id)

            async def process():
                completed.append(result.ext_id)

            turn.defer(process)

    class Content:
        _MAX_CONTENT_CHARS = 10000

        async def get_full_content(self, url):
            return WebContentResponse(url=url, content="page", truncated=False), "<p>page</p>", "html"

    class Tavily:
        def tavily_search(self, query, topic, time_range, max_results, country, include_domains, exclude_domains):
            return [
                AiWebSearchResult(title=title, url=f"https://example.test/{title}", snippet=title, published_date=None, score=1)
                for title in ("one", "two")
            ]

        def tavily_extract(self, urls, query):
            return [AiWebContentResponse(url=url, content="page") for url in urls]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), Content(), tavily_web_service=Tavily(),
                       tool_results=repository, tool_summary=Summary())
    async with Client(server, mode="legacy") as client:
        for _ in range(2):
            assert not (await client.call_tool("web.httpx_fetch", {"url": "https://example.test/page"})).is_error
            assert not (await client.call_tool("tavily.search", {"query": "Avalon"})).is_error
            assert not (await client.call_tool("tavily.extract", {
                "urls": ["https://example.test/page", "https://example.test/page?utm_source=x"], "query": "q",
            })).is_error
    assert len(scheduled) == 4
    assert len(set(scheduled)) == 4
    assert completed == scheduled


@pytest.mark.asyncio
async def test_search_cache_distinguishes_region_and_max_results(storage):
    _, repository = storage
    calls = []

    class Search:
        async def search(self, keywords, mode, timelimit, unseen, max_results, region):
            calls.append((max_results, region))
            return [WebSearchResult(title="A", url="https://example.test/a", snippet="S")]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, Search(), object(), tool_results=repository)
    async with Client(server, mode="legacy") as client:
        for options in ({}, {}, {"max_results": 3}, {"region": "de-de"}):
            await client.call_tool("web.serp_search", {"keywords": "test", **options})
    assert calls == [(5, "us-en"), (3, "us-en"), (5, "de-de")]


def test_web_storage_logs_created_paths_without_content(storage, caplog):
    import logging

    _, repository = storage
    caplog.set_level(logging.INFO)
    search = repository.save_search("web.serp_search", "search", "title", {}, [
        {"title": "title", "url": "https://example.test", "snippet": "secret-search-content"},
    ])
    fetch = repository.save_fetch("web.httpx_fetch", "fetch", "https://example.test", "secret-article-content", "original", "html")
    repository.save_summary_and_lead(fetch.id, "secret-summary", "secret-lead")
    paths = [search.content_file, search.markdown_file, fetch.content_file, fetch.markdown_file]
    paths += [hit.markdown_file for hit in repository.search_hits(search.id)]
    paths += [str(Path(fetch.markdown_file).with_name(f"{Path(fetch.markdown_file).stem} - {suffix}.md")) for suffix in ("summary", "lead")]
    for path in paths:
        assert path in caplog.text
    assert "secret-search-content" not in caplog.text
    assert "secret-article-content" not in caplog.text
    assert "secret-summary" not in caplog.text
    assert "secret-lead" not in caplog.text
