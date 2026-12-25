"""Tool-result context across chat turns and stored-result pagination."""

from xml.etree import ElementTree as ET
from dataclasses import replace
from types import SimpleNamespace

import pytest
from mcp import Client

from avalon.backend.mcp.server import AuthorizedMcpServer
import avalon.backend.mcp.server as mcp_server_module
from avalon.backend.mcp.security import current_agent_id
from avalon.backend.mcp.tool_results import register_tool_result_tools
from avalon.backend.mcp.web import register_web_tools
import avalon.backend.mcp.web as web_module
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.context_compression import (
    CompressedContext, _available_compression_chars, build_active_context,
)
from avalon.backend.services.chat import ChatService
from avalon.shared.service_models import AiWebContentResponse, WebContentResponse


@pytest.fixture
def repositories(tmp_path):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    try:
        yield ChatRepository(factory), ToolCallRepository(factory, tmp_path / "tool_calls")
    finally:
        engine.dispose()


def _xml(context):
    return ET.fromstring(context.split("\n", 1)[1])


def test_tavily_results_appear_in_chat_context(repositories):
    chats, tools = repositories
    chat = chats.create_chat_with_message("Test", "user", "First")
    search = tools.save_search("tavily.search", "search", "Search", {"query": "q"}, [
        {"title": "Title", "url": "https://example.test", "snippet": "Snippet"},
    ])
    extract = tools.save_fetch("tavily.extract", "extract", "https://example.test", "Extracted")
    for result in (search, extract):
        tools.associate(chat.id, result.id, "turn-1")
    messages = chats.get_llm_context_messages(chat.id)
    context = _xml(chats.get_tool_result_context(chat.id, messages))
    assert "Snippet" in context.findtext("tavily.search/result/data")
    assert context.findtext("tavily.extract/content") == "Extracted"


def test_tool_context_ages_by_user_turn_and_cache_hit_resets_age(repositories):
    chats, tools = repositories
    chat = chats.create_chat_with_message("Test", "user", "First")
    httpx = tools.save_fetch("web.httpx_fetch", "httpx", "https://example.test/a", "HTTPX full")
    ai_fetch = tools.save_fetch("tavily.extract", "ai-fetch", "https://example.test/b", "AI full")
    serp = tools.save_search("web.serp_search", "serp", "Search", {"keywords": "query"}, [
        {"title": "SERP title", "url": "https://example.test/a", "snippet": "SERP snippet"},
    ])
    ai_search = tools.save_search("tavily.search", "ai-search", "Search", {"query": "query"}, [
        {"title": "AI title", "url": "https://example.test/b", "snippet": "AI snippet", "score": 0.9},
    ])
    ai_hit = tools.search_hits(ai_search.id)[0]
    tools.save_summary_and_lead(httpx.id, "HTTPX summary", "HTTPX lead")
    tools.save_summary_and_lead(ai_fetch.id, "AI summary", "AI lead")
    tools.save_summary_and_lead(ai_hit.id, "Snippet summary", "Snippet lead")
    for result in (httpx, ai_fetch, serp, ai_search):
        tools.associate(chat.id, result.id, "turn-1")

    def context():
        messages = chats.get_llm_context_messages(chat.id)
        return _xml(chats.get_tool_result_context(chat.id, messages))

    first = context()
    assert first.findtext("httpx_fetch/content") == "HTTPX full"
    assert first.findtext("tavily.extract/content") == "AI full"
    assert "SERP snippet" in first.findtext("serp_search/result/data")
    assert "AI snippet" in first.findtext("tavily.search/result/data")

    chats.add_message(chat.id, "assistant", "First reply")
    chats.add_message(chat.id, "user", "Second")
    second = context()
    assert second.findtext("httpx_fetch/content") == "HTTPX full"
    assert "SERP snippet" in second.findtext("serp_search/result/data")
    assert second.findtext("tavily.search/result/lead") == "Snippet lead"
    assert second.find("tavily.search/result/data") is None

    chats.add_message(chat.id, "assistant", "Second reply")
    chats.add_message(chat.id, "user", "Third")
    assert context().findtext("tavily.extract/content") == "AI full"
    chats.add_message(chat.id, "assistant", "Third reply")
    chats.add_message(chat.id, "user", "Fourth")
    fourth = context()
    assert fourth.findtext("httpx_fetch/lead") == "HTTPX lead"
    assert fourth.findtext("tavily.extract/lead") == "AI lead"
    assert fourth.findtext("serp_search/query") == "query"
    assert fourth.find("serp_search/result/data") is None
    assert fourth.findtext("serp_search/result/id") == tools.search_hits(serp.id)[0].ext_id

    tools.associate(chat.id, httpx.id, "turn-4")
    refreshed = context()
    assert len(refreshed.findall("httpx_fetch")) == 1
    assert refreshed.findtext("httpx_fetch/content") == "HTTPX full"


def test_tool_context_is_kept_with_compressed_history_and_counts_toward_budget(repositories):
    chats, tools = repositories
    chat = chats.create_chat_with_message("Test", "user", "First")
    result = tools.save_fetch("web.httpx_fetch", "key", "https://example.test", "Document")
    tools.save_summary_and_lead(result.id, "Summary", "Lead")
    tools.associate(chat.id, result.id, "turn-1")
    chats.add_message(chat.id, "assistant", "Reply")
    chats.add_message(chat.id, "user", "Next")
    messages = chats.get_llm_context_messages(chat.id)
    tool_context = chats.get_tool_result_context(chat.id, messages)
    context = build_active_context(messages, CompressedContext(("Older conversation",), ()), 2, None,
                                   tool_context=tool_context)
    assert any(item["role"] == "tool" and "Document" in item["content"] for item in context)
    assert _available_compression_chars([], None, 4096, tool_context) < _available_compression_chars([], None, 4096)


@pytest.mark.asyncio
async def test_deleting_a_turn_removes_its_context_associations_not_stored_content(repositories):
    chats, tools = repositories
    chat = chats.create_chat_with_message("Test", "user", "First")
    chats.add_message(chat.id, "assistant", "Reply")
    second = chats.add_message(chat.id, "user", "Second")
    result = tools.save_fetch("web.httpx_fetch", "key", "https://example.test", "Document")
    tools.associate(chat.id, result.id, "second-turn")
    assert "Document" in chats.get_tool_result_context(chat.id, chats.get_llm_context_messages(chat.id))

    await ChatService(object(), chats).delete_messages_from(chat.id, second.id)

    assert chats.get_tool_result_context(chat.id, chats.get_llm_context_messages(chat.id)) == ""
    assert tools.fetch_markdown(tools.get_by_external_id(result.ext_id)) == "Document"


def test_chat_turn_includes_persisted_tool_context_without_duplicate_technical_results(repositories):
    chats, tools = repositories
    chat = chats.create_chat_with_message("Test", "user", "First", agent_id=1)
    result = tools.save_fetch("web.httpx_fetch", "key", "https://example.test", "Document")
    tools.associate(chat.id, result.id, "first-turn")
    chats.add_technical_message(
        chat.id, type="tool_result", tool="web.serp_search", display=False,
        context=True, messages="DUPLICATE_SEARCH_PAYLOAD",
    )
    chats.add_message(chat.id, "assistant", "Reply")
    agent = SimpleNamespace(key="default", persona="Persona", instructions="Instructions")
    turn = ChatService(object(), chats, agents=(agent,)).start_turn(chat.id, "Next")
    assert any(item["role"] == "tool" and "Document" in item["content"] for item in turn.messages)
    assert all("DUPLICATE_SEARCH_PAYLOAD" not in item["content"] for item in turn.messages)


@pytest.mark.asyncio
async def test_mcp_pagination_returns_contiguous_original_text(repositories):
    _, repository = repositories
    text = "First sentence. Second sentence! Third sentence? End"
    result = repository.save_fetch("web.httpx_fetch", "key", "https://example.test", text)
    server = AuthorizedMcpServer("test")
    register_tool_result_tools(server, repository)
    async with Client(server, mode="legacy") as client:
        offset = 0
        pages = []
        while True:
            response = await client.call_tool("fetch_tool_call_result", {
                "id": result.ext_id, "offset_characters": offset, "max_characters": 18,
            })
            assert not response.is_error
            page = response.structured_content
            assert page["offset_characters"] == offset
            assert page["returned_characters"] == len(page["content"])
            assert page["total_length"] == len(text)
            pages.append(page["content"])
            offset = page["next_offset"]
            if not page["has_more"]:
                break
        assert "".join(pages) == text
        assert offset == len(text)
        invalid = await client.call_tool("fetch_tool_call_result", {"id": result.ext_id, "max_characters": 0})
        assert invalid.is_error
        invalid_offset = await client.call_tool("fetch_tool_call_result", {"id": result.ext_id, "offset_characters": -1})
        assert invalid_offset.is_error

        boundary = repository.save_fetch(
            "web.httpx_fetch", "boundary", "https://example.test/other", "1234567890123456.XYZ",
        )
        response = await client.call_tool("fetch_tool_call_result", {"id": boundary.ext_id, "max_characters": 18})
        assert response.structured_content["content"] == "1234567890123456."
        assert response.structured_content["next_offset"] == 17
        assert response.structured_content["has_more"] is True


def test_result_fetch_uses_existing_web_search_permission():
    class Permissions:
        def get_permission_catalog_id(self, context, key):
            assert (context, key) == ("web", "search")
            return 7

    assert AuthorizedMcpServer._resolve_permission("fetch_tool_call_result", Permissions()) == ("web", "search", 7)


@pytest.mark.asyncio
async def test_result_fetch_goes_through_web_permission_guard(repositories, monkeypatch):
    _, repository = repositories
    result = repository.save_fetch("web.httpx_fetch", "key", "https://example.test", "Document")
    calls = []

    class Engine:
        def dispose(self):
            pass

    class Permissions:
        def __init__(self, _):
            pass

        def get_permission_catalog_id(self, context, key):
            return 7 if (context, key) == ("web", "search") else None

        def get_permission_set_catalog_ids(self, agent_id):
            return {7}

    class Guard:
        def __init__(self, *_):
            pass

        async def execute(self, agent_id, context, key, items, capability, source, **kwargs):
            calls.append((agent_id, context, key, items))
            return await capability(items)

    monkeypatch.setattr(mcp_server_module, "create_database_engine", Engine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", Permissions)
    monkeypatch.setattr(mcp_server_module, "PermissionGuard", Guard)
    server = AuthorizedMcpServer("test")
    register_tool_result_tools(server, repository)
    token = current_agent_id.set(5)
    try:
        async with Client(server, mode="legacy") as client:
            response = await client.call_tool("fetch_tool_call_result", {"id": result.ext_id})
            assert response.structured_content["content"] == "Document"
    finally:
        current_agent_id.reset(token)
    assert calls == [(5, "web", "search", [{"capability": "fetch_tool_call_result", "arguments": {"id": result.ext_id}}])]


@pytest.mark.asyncio
async def test_fetch_tools_bound_each_result_with_shared_backwalk(repositories, monkeypatch):
    _, repository = repositories
    monkeypatch.setattr(web_module, "settings", replace(web_module.settings, tool_result_max_chars=10))
    text = "12345678.0abcdef"

    class Content:
        async def get_full_content(self, url):
            return WebContentResponse(url=url, content=text, truncated=False), text, "txt"

    class Tavily:
        def tavily_extract(self, urls, query):
            return [AiWebContentResponse(url=url, content=text) for url in urls]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), Content(), tavily_web_service=Tavily(), tool_results=repository)
    async with Client(server, mode="legacy") as client:
        httpx = await client.call_tool("web.httpx_fetch", {"url": "https://example.test/a"})
        ai = await client.call_tool("tavily.extract", {"urls": ["https://example.test/b", "https://example.test/c"], "query": "q"})
        assert httpx.structured_content["content"] == "12345678."
        assert httpx.structured_content["truncated"] is True
        assert [item["content"] for item in ai.structured_content["result"]] == ["12345678.", "12345678."]
        assert all(item["truncated"] for item in ai.structured_content["result"])
        assert repository.fetch_markdown(repository.get_by_external_id(httpx.structured_content["id"])) == text
