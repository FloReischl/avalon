"""Web history behavior through MCP discovery and tool calls."""

import asyncio

from mcp import Client
from sqlalchemy import select, text

from avalon.backend.mcp.server import create_mcp_server
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import WebReadHistory
from avalon.backend.persistence.web_read_history_repository import WebReadHistoryRepository
from avalon.backend.services.web_content import WebContentService
from avalon.backend.services.web_search import WebSearchService


def test_web_history_round_trip_over_mcp(tmp_path, httpx_mock):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    history = WebReadHistoryRepository(factory)
    tracked = "https://example.org/article?utm_source=newsletter&id=42"
    urls = ["https://example.org/article?id=42", "https://example.org/article?id=43"]
    calls = []

    def provider(query, mode, timelimit, max_results, region):
        calls.append((query, mode, timelimit))
        return [{"title": url, "url": url, "body": "News"} for url in urls]

    server = create_mcp_server(web_search_service=WebSearchService(provider, history=history),
                               web_content_service=WebContentService(history))
    for _ in range(2):
        httpx_mock.add_response(url=tracked, headers={"content-type": "text/plain"}, text="Article")

    async def exercise():
        async with Client(server, mode="legacy") as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            schema = tools["web.serp_search"].input_schema
            assert schema["required"] == ["keywords"]
            props = schema["properties"]
            assert props["keywords"]["type"] == "string"
            assert props["mode"]["enum"] == ["text", "news"] and props["mode"]["default"] == "text"
            assert props["timelimit"]["default"] is None
            assert {tuple(option.get("enum", [])) for option in props["timelimit"]["anyOf"]} == {("d", "w", "m"), ()}
            assert props["unseen"]["type"] == "boolean" and props["unseen"]["default"] is False
            content_schema = tools["web.httpx_fetch"].input_schema
            assert content_schema["required"] == ["url"] and content_schema["properties"]["url"]["type"] == "string"

            async def search(unseen):
                result = await client.call_tool("web.serp_search", {"keywords": "q", "mode": "news", "timelimit": "w", "unseen": unseen})
                assert not result.is_error
                return [item["url"] for item in result.structured_content["result"]]

            assert await search(True) == urls
            with factory() as session:
                assert session.scalars(select(WebReadHistory)).all() == []
            result = await client.call_tool("web.httpx_fetch", {"url": tracked})
            assert not result.is_error
            assert result.structured_content == {"url": tracked, "content": "Article", "truncated": False}
            with factory() as session:
                row = session.scalar(select(WebReadHistory))
                assert row.url == urls[0]
                read_at = row.read_at
            assert await search(True) == urls[1:]
            assert await search(False) == urls
            assert not (await client.call_tool("web.httpx_fetch", {"url": tracked})).is_error
            with factory() as session:
                rows = session.scalars(select(WebReadHistory)).all()
                assert len(rows) == 1 and rows[0].read_at == read_at

    try:
        asyncio.run(exercise())
        assert calls == [("q", "news", "w")] * 3
    finally:
        engine.dispose()
    reopened = create_database_engine(path)
    try:
        assert WebReadHistoryRepository(create_session_factory(reopened)).is_read(urls[0])
    finally:
        reopened.dispose()


def test_web_history_and_provider_errors_cross_mcp_boundary(tmp_path, httpx_mock):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    history = WebReadHistoryRepository(create_session_factory(engine))
    url = "https://example.org/article"
    httpx_mock.add_response(url=url, headers={"content-type": "text/plain"}, text="Article")

    def failed_provider(*args):
        raise RuntimeError("DDGS failed")

    def provider(*args):
        return [{"title": "Article", "href": url, "body": "Body"}]

    server = create_mcp_server(web_search_service=WebSearchService(failed_provider, history=history),
                               web_content_service=WebContentService(history))
    read_server = create_mcp_server(web_search_service=WebSearchService(provider, history=history),
                                    web_content_service=WebContentService(history))

    async def exercise():
        async with Client(server, mode="legacy") as client:
            result = await client.call_tool("web.serp_search", {"keywords": "q"})
            assert result.is_error and "Error executing tool web.serp_search" in result.content[0].text
            with engine.begin() as connection:
                connection.execute(text("DROP TABLE web_read_history"))
            result = await client.call_tool("web.httpx_fetch", {"url": url})
            assert result.is_error and "Error executing tool web.httpx_fetch" in result.content[0].text
        async with Client(read_server, mode="legacy") as client:
            result = await client.call_tool("web.serp_search", {"keywords": "q", "unseen": True})
            assert result.is_error and "Error executing tool web.serp_search" in result.content[0].text

    try:
        asyncio.run(exercise())
    finally:
        engine.dispose()
