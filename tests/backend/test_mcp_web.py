import asyncio
import json
import logging

import pytest
from mcp.server import MCPServer

from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.mcp.server import create_mcp_server
from avalon.backend.mcp.web import register_web_tools
from avalon.backend.mcp.security import current_agent_id
from avalon.backend.services.tavily_news import TavilyNewsService
import avalon.backend.mcp.server as mcp_server_module


class FakeMusicService:
    def play_tracks(self, track_ids: list[int]) -> None:
        pass


class FakeWebSearchService:
    def __init__(self, error: Exception | None = None) -> None:
        self.queries: list[str] = []
        self.requests: list[tuple[str, str, str | None, bool]] = []
        self.error = error

    async def search(self, query: str, mode="text", timelimit=None, unseen=False) -> list[dict[str, str]]:
        self.queries.append(query)
        self.requests.append((query, mode, timelimit, unseen))
        if self.error:
            raise self.error
        return [{"title": "Avalon", "url": "https://example.test", "snippet": "Local AI"}]


class FakeWebContentService:
    def __init__(self, error: Exception | None = None) -> None:
        self.urls: list[str] = []
        self.error = error

    async def get_content(self, url: str) -> dict[str, str | bool]:
        self.urls.append(url)
        if self.error:
            raise self.error
        return {"url": url, "content": "# Avalon", "truncated": False}


def test_mcp_server_requires_content_service_and_creates_no_database(monkeypatch):
    def unexpected_database():
        raise AssertionError("server construction must not create a database engine")

    monkeypatch.setattr(mcp_server_module, "create_database_engine", unexpected_database)
    with pytest.raises(TypeError, match="web_content_service"):
        create_mcp_server()  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="web_search_service"):
        create_mcp_server(web_content_service=FakeWebContentService())  # type: ignore[call-arg]
    create_mcp_server(web_search_service=FakeWebSearchService(), web_content_service=FakeWebContentService())  # type: ignore[arg-type]


def test_mcp_server_exposes_music_and_web_tools():
    mcp = create_mcp_server(  # type: ignore[arg-type]
        FakeMusicService(), web_search_service=FakeWebSearchService(), web_content_service=FakeWebContentService()
    )

    assert [tool.name for tool in asyncio.run(mcp.list_tools())] == [
        "music.play_tracks",
        "web.search",
        "web.get_content",
        "web.news_search",
        "web.news_get_content",
        "workflow.execute",
        "content.create-audio",
        "file.copy",
        "mail.set_provider",
        "mail.get_provider_stats",
        "mail.get_messages",
        "mail.get_messages_by_thread",
        "mail.get_mail",
        "mail.get_attachment",
        "mail.get_categories",
        "mail.create_categories",
        "mail.set_categories",
        "mail.set_categories_batch",
        "mail.unset_categories",
    ]


def test_web_tool_output_schemas_describe_response_fields() -> None:
    server = MCPServer("test")
    register_web_tools(server, FakeWebSearchService(), FakeWebContentService())  # type: ignore[arg-type]
    schemas = {tool.name: tool.output_schema for tool in asyncio.run(server.list_tools())}

    assert set(schemas["web.search"]["$defs"]["WebSearchResult"]["properties"]) == {"title", "url", "snippet"}
    assert set(schemas["web.get_content"]["properties"]) == {"url", "content", "truncated"}
    assert set(schemas["web.news_search"]["$defs"]["NewsSearchResult"]["properties"]) == {
        "title", "url", "teaser", "published_date", "score"
    }
    assert set(schemas["web.news_get_content"]["$defs"]["NewsContentResponse"]["properties"]) == {"url", "content"}


def test_mcp_discovery_filters_only_permission_sets(monkeypatch):
    lookups = []

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_set_catalog_ids(self, agent_id):
            lookups.append(agent_id)
            assert agent_id == 7
            return {11}

        def get_permission_catalog_id(self, context, key):
            return 11 if (context, key) == ("web", "search") else None

    class FakeEngine:
        def dispose(self):
            pass

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        mcp = create_mcp_server(
            FakeMusicService(), web_search_service=FakeWebSearchService(), web_content_service=FakeWebContentService()
        )
        tools = asyncio.run(mcp.list_tools())
        assert [tool.name for tool in asyncio.run(mcp.list_tools())] == ["web.search"]
    finally:
        current_agent_id.reset(token)

    assert [tool.name for tool in tools] == ["web.search"]
    assert lookups == [7]


def test_mcp_discovery_exposes_web_content_with_matching_permission(monkeypatch):
    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_set_catalog_ids(self, agent_id):
            assert agent_id == 7
            return {12}

        def get_permission_catalog_id(self, context, key):
            return 12 if (context, key) == ("web", "get_content") else None

    class FakeEngine:
        def dispose(self):
            pass

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        tools = asyncio.run(
            create_mcp_server(
                FakeMusicService(), web_search_service=FakeWebSearchService(), web_content_service=FakeWebContentService()
            ).list_tools()
        )
    finally:
        current_agent_id.reset(token)

    assert [tool.name for tool in tools] == ["web.get_content"]


@pytest.mark.parametrize(
    ("permission_catalog_ids", "expected_tools", "news_allowed"),
    [
        ({13}, ["web.news_search", "web.news_get_content"], True),
        (set(), [], False),
        ({11}, ["web.search"], False),
    ],
)
def test_mcp_news_tools_require_the_news_permission(
    monkeypatch, permission_catalog_ids, expected_tools, news_allowed
):
    calls = []

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_set_catalog_ids(self, agent_id):
            assert agent_id == 7
            return permission_catalog_ids

        def get_permission_catalog_id(self, context, key):
            return {("web", "search"): 11, ("web", "news"): 13}.get((context, key))

    class FakeEngine:
        def dispose(self):
            pass

    class FakeGuard:
        def __init__(self, *_):
            pass

        async def execute(self, _agent_id, context, key, items, capability, _source_label, **kwargs):
            calls.append((context, key, kwargs["permission_catalog_id"]))
            if kwargs["permission_catalog_id"] not in permission_catalog_ids:
                raise PermissionDenied("web.news is not allowed by agent.")
            return await capability(items)

    class FakeTavilyClient:
        def search(self, **_kwargs):
            return {"results": []}

        def extract(self, **_kwargs):
            return {
                "results": [{"url": "https://example.test", "content": "Article"}],
                "failed_results": [],
            }

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "PermissionGuard", FakeGuard)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        mcp = create_mcp_server(
            FakeMusicService(),
            web_search_service=FakeWebSearchService(),
            web_content_service=FakeWebContentService(),
            tavily_news_service=TavilyNewsService(FakeTavilyClient()),
        )
        assert [tool.name for tool in asyncio.run(mcp.list_tools())] == expected_tools
        for name, arguments in (
            ("web.news_search", {"topic": "Avalon"}),
            ("web.news_get_content", {"urls": ["https://example.test"], "topic": "Avalon"}),
        ):
            if news_allowed:
                asyncio.run(mcp.call_tool(name, arguments))
            else:
                with pytest.raises(PermissionDenied, match="web.news"):
                    asyncio.run(mcp.call_tool(name, arguments))
    finally:
        current_agent_id.reset(token)

    assert calls == [("web", "news", 13), ("web", "news", 13)]


def test_mcp_call_uses_central_permission_guard(monkeypatch):
    calls = []

    class FakeEngine:
        def dispose(self):
            pass

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_catalog_id(self, context, key):
            return 11 if (context, key) == ("web", "search") else None

    class FakeGuard:
        def __init__(self, *_):
            pass

        async def execute(
            self, agent_id, context, key, items, capability, source_label, **kwargs
        ):
            calls.append((agent_id, context, key, items, source_label, kwargs))
            return await capability(items)

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "PermissionGuard", FakeGuard)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    service = FakeWebSearchService()
    token = current_agent_id.set(7)
    try:
        asyncio.run(
            create_mcp_server(FakeMusicService(), web_search_service=service, web_content_service=FakeWebContentService()).call_tool(
                "web.search", {"query": "Avalon"}
            )
        )
    finally:
        current_agent_id.reset(token)

    assert calls == [
        (
            7,
            "web",
            "search",
            [{"query": "Avalon"}],
            "MCP",
            {"permission_catalog_id": 11, "interactive": True},
        )
    ]
    assert service.queries == ["Avalon"]


def test_mcp_call_preserves_web_search_options_after_authorization(monkeypatch):
    class FakeEngine:
        def dispose(self):
            pass

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_catalog_id(self, context, key):
            return 11 if (context, key) == ("web", "search") else None

    class FakeGuard:
        def __init__(self, *_):
            pass

        async def execute(self, _agent_id, _context, _key, items, capability, _source_label, **_kwargs):
            return await capability(items)

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "PermissionGuard", FakeGuard)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    service = FakeWebSearchService()
    token = current_agent_id.set(7)
    try:
        asyncio.run(
            create_mcp_server(FakeMusicService(), web_search_service=service, web_content_service=FakeWebContentService()).call_tool(
                "web.search", {"query": "Avalon", "mode": "news", "timelimit": "w", "unseen": True}
            )
        )
    finally:
        current_agent_id.reset(token)

    assert service.requests == [("Avalon", "news", "w", True)]


def test_mcp_call_denies_a_tool_without_catalog_entry(monkeypatch):
    class FakeEngine:
        def dispose(self):
            pass

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_catalog_id(self, context, key):
            assert (context, key) == ("music", "play_tracks")
            return None

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        with pytest.raises(PermissionDenied, match="music.play_tracks"):
            asyncio.run(
                create_mcp_server(
                    FakeMusicService(), web_search_service=FakeWebSearchService(), web_content_service=FakeWebContentService()
                ).call_tool(
                    "music.play_tracks", {"track_ids": [1]}
                )
            )
    finally:
        current_agent_id.reset(token)


def test_web_tool_logs_full_query_and_delegates(caplog):
    mcp = MCPServer("Test")
    service = FakeWebSearchService()
    register_web_tools(mcp, service, FakeWebContentService())  # type: ignore[arg-type]

    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.web"):
        asyncio.run(mcp.call_tool("web.search", {"query": "Avalon local AI"}))

    assert service.queries == ["Avalon local AI"]
    record = next(record for record in caplog.records if "tool=web.search" in record.message)
    assert json.loads(record.message.split("request=", 1)[1]) == {
        "mode": "text",
        "timelimit": None,
        "query": "Avalon local AI",
    }


def test_web_tool_logs_query_before_provider_error(caplog):
    mcp = MCPServer("Test")
    service = FakeWebSearchService(ConnectionError("provider unavailable"))
    register_web_tools(mcp, service, FakeWebContentService())  # type: ignore[arg-type]

    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.web"):
        with pytest.raises(Exception, match="Error executing tool web.search"):
            asyncio.run(mcp.call_tool("web.search", {"query": "Avalon local AI"}))

    assert service.queries == ["Avalon local AI"]
    assert any("tool=web.search" in record.message for record in caplog.records)


def test_web_get_content_tool_logs_url_and_delegates(caplog):
    mcp = MCPServer("Test")
    service = FakeWebContentService()
    register_web_tools(mcp, FakeWebSearchService(), service)  # type: ignore[arg-type]

    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.web"):
        asyncio.run(mcp.call_tool("web.get_content", {"url": "https://example.test"}))

    assert service.urls == ["https://example.test"]
    record = next(
        record for record in caplog.records if "tool=web.get_content" in record.message
    )
    assert json.loads(record.message.split("request=", 1)[1]) == {
        "url": "https://example.test"
    }


@pytest.mark.parametrize("arguments", [{"mode": "invalid"}, {"timelimit": "y"}])
def test_search_rejects_invalid_mcp_parameters(arguments):
    mcp = MCPServer("Test")
    service = FakeWebSearchService()
    register_web_tools(mcp, service, FakeWebContentService())
    with pytest.raises(Exception):
        asyncio.run(mcp.call_tool("web.search", {"query": "q", **arguments}))
    assert service.queries == []


def test_search_mcp_result_and_parameters():
    from avalon.backend.services.web_search import WebSearchService

    calls = []
    def provider(query, mode, timelimit):
        calls.append((query, mode, timelimit))
        return [{"title": "News", "url": "https://example.test", "body": "Body", "source": "Source"}]

    class History:
        def is_read(self, url):
            return False

    mcp = MCPServer("Test")
    register_web_tools(mcp, WebSearchService(provider, history=History()), FakeWebContentService())
    result = asyncio.run(mcp.call_tool("web.search", {"query": "q", "mode": "news", "timelimit": "w", "unseen": True}))
    assert calls == [("q", "news", "w")]
    assert result.structured_content == {"result": [{"title": "News", "url": "https://example.test", "snippet": "Body", "source": "Source"}]}


def test_news_tools_log_parameters_and_delegate(caplog):
    class FakeTavilyClient:
        def search(self, **kwargs):
            assert kwargs == {"query": "Avalon", "topic": "news", "days": 2, "max_results": 3}
            return {"results": [{
                "title": "Avalon", "url": "https://example.test", "content": "Teaser",
                "published_date": None, "score": 0.9,
            }]}

        def extract(self, **kwargs):
            assert kwargs == {"urls": ["https://example.test"], "query": "Avalon", "chunks_per_source": 3}
            return {"results": [{"url": "https://example.test", "content": "Article"}], "failed_results": []}

    mcp = MCPServer("Test")
    register_web_tools(mcp, FakeWebSearchService(), FakeWebContentService(), TavilyNewsService(FakeTavilyClient()))
    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.web"):
        assert asyncio.run(mcp.call_tool("web.news_search", {"topic": "Avalon", "days": 2, "max_results": 3})).structured_content == {
            "result": [{
                "title": "Avalon", "url": "https://example.test", "teaser": "Teaser",
                "published_date": None, "score": 0.9,
            }]
        }
        result = asyncio.run(mcp.call_tool("web.news_get_content", {"urls": ["https://example.test"], "topic": "Avalon"}))

    assert result.structured_content == {"result": [{"url": "https://example.test", "content": "Article"}]}
    requests = {record.message.split(" request=", 1)[0]: json.loads(record.message.split("request=", 1)[1]) for record in caplog.records if "tool=web.news_" in record.message}
    assert requests == {
        "tool=web.news_search": {"topic": "Avalon", "days": 2, "max_results": 3},
        "tool=web.news_get_content": {"urls": ["https://example.test"], "topic": "Avalon"},
    }


def test_news_tool_propagates_tavily_errors_as_mcp_errors():
    class FailingTavilyClient:
        def search(self, **kwargs):
            raise ConnectionError("Tavily unavailable")

    mcp = MCPServer("Test")
    register_web_tools(
        mcp,
        FakeWebSearchService(),
        FakeWebContentService(),
        TavilyNewsService(FailingTavilyClient()),
    )

    with pytest.raises(Exception, match="Error executing tool web.news_search"):
        asyncio.run(mcp.call_tool("web.news_search", {"topic": "Avalon"}))
