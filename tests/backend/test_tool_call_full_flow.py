"""Exercise the complete tool-result path with real storage and MCP dispatch."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp import Client

import avalon.backend.mcp.server as mcp_server_module
from avalon.backend.mcp.security import current_invocation_id
from avalon.backend.mcp.server import AuthorizedMcpServer
from avalon.backend.mcp.tool_results import register_tool_result_tools
from avalon.backend.mcp.web import register_web_tools
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.chat import ChatService
from avalon.backend.services.inference_queue import InferenceQueue, current_inference_turn
from avalon.backend.services.tool_runner import ToolRunner
from avalon.backend.services.tool_summary import ToolSummaryService
from avalon.shared.service_models import AiWebSearchResult, WebContentResponse


@pytest.mark.asyncio
async def test_fetch_summary_context_cache_and_paginated_retrieval(tmp_path: Path, monkeypatch):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chats = ChatRepository(factory)
    tools = ToolCallRepository(factory, tmp_path / "tool_calls")
    content = "First sentence. " + "detail " * 1800 + "Last detail."
    events = []

    class Content:
        async def get_full_content(self, url):
            events.append("fetch")
            return WebContentResponse(url=url, content=content, truncated=False), "<html>original</html>", "html"

    class Runtime:
        def __init__(self):
            self.turn_calls = 0
            self.tool_output = None
            self.summary_modes = []

        async def generate_tool_response_stream(self, messages, definitions, *, think_mode=None):
            self.turn_calls += 1
            if self.turn_calls == 1:
                yield {"tool_calls": [{"function": {"name": "web.httpx_fetch", "arguments": {"url": "https://example.test/article"}}}]}
            else:
                self.tool_output = json.loads(messages[-1]["content"])["structured_content"]
                yield {"content": "Completed answer"}

        async def generate_text_messages(self, messages, *, think_mode=None, output_json_schema=None):
            events.append("summary")
            self.summary_modes.append(think_mode)
            return '["Key fact from source"]'

    class Compression:
        async def compress_if_needed(self, chat_id):
            events.append("compression")
            associations = tools.chat_results(chat_id)
            assert Path(associations[0][1].lead_file).is_file()

    runtime = Runtime()
    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), Content(), tool_results=tools, tool_summary=ToolSummaryService(tools))
    register_tool_result_tools(server, tools)
    queue = InferenceQueue()
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)
    inference_turn, owner = await queue.acquire()
    inference_turn.runtime = runtime
    inference_turn.think_mode = True
    token = current_inference_turn.set(inference_turn)
    invocation_token = current_invocation_id.set(inference_turn.invocation_id)
    ToolRunner._tool_definition_cache.clear()
    try:
        async with Client(server, mode="legacy") as client:
            class Bridge:
                def __init__(self, agent_id, chat_id):
                    self.chat_id = chat_id

                async def list_tools(self):
                    return [{"type": "function", "function": {"name": tool.name, "description": tool.description or "", "parameters": tool.input_schema}} for tool in (await client.list_tools()).tools]

                async def call_tool(self, name, arguments):
                    result = await client.call_tool(name, arguments, meta={"avalon/execution_context": {
                        "chat_id": self.chat_id, "invocation_id": inference_turn.invocation_id,
                    }})
                    return result.model_dump(mode="json", exclude_none=True)

            agent = SimpleNamespace(key="default", persona="Persona", instructions="Instructions")
            runner = ToolRunner(runtime, Bridge, chats)
            service = ChatService(runtime, chats, tool_runner=runner, compression_service=Compression(), agents=(agent,))
            turn = service.start_turn(None, "Read the article", agent_key="default", think_mode=True)
            assert "".join([part async for part in service.stream_response(turn)]) == "Completed answer"
            assert events == ["fetch"]
            assert runtime.tool_output["truncated"] is True
            assert len(runtime.tool_output["content"]) <= 10000
            result_id = runtime.tool_output["id"]
            assert tools.get_by_external_id(result_id).summary_file is None

            await service.finalize_turn(turn)
            await inference_turn.finish()
            assert events[0] == "fetch" and events[-1] == "compression"
            assert events[1:-1] and all(event == "summary" for event in events[1:-1])
            assert all(mode is True for mode in runtime.summary_modes)
            stored = tools.get_by_external_id(result_id)
            lead = Path(stored.lead_file).read_text()
            assert "Key fact from source" in lead
            assert tools.fetch_markdown(stored) == content

            for number in (2, 3, 4):
                next_turn = service.start_turn(turn.chat_id, f"Question {number}")
                joined = "\n".join(item["content"] for item in next_turn.messages)
                if number <= 3:
                    assert "First sentence." in joined
                    assert "Last detail." not in joined
                else:
                    assert lead in joined
                    assert "First sentence." not in joined
                chats.add_message(turn.chat_id, "assistant", "Reply")

            cached = await client.call_tool("web.httpx_fetch", {"url": "https://example.test/article"}, meta={
                "avalon/execution_context": {"chat_id": turn.chat_id, "invocation_id": inference_turn.invocation_id},
            })
            assert cached.structured_content["id"] == result_id
            assert events.count("fetch") == 1
            assert not inference_turn.deferred

            offset = 0
            pages = []
            while True:
                page = (await client.call_tool("fetch_tool_call_result", {
                    "id": result_id, "offset_characters": offset, "max_characters": 1000,
                })).structured_content
                pages.append(page["content"])
                offset = page["next_offset"]
                if not page["has_more"]:
                    break
            assert "".join(pages) == content
    finally:
        ToolRunner._tool_definition_cache.clear()
        current_invocation_id.reset(invocation_token)
        current_inference_turn.reset(token)
        queue.release(inference_turn, owner)
        engine.dispose()


@pytest.mark.asyncio
async def test_ai_search_summarizes_each_snippet_and_uses_leads_in_next_turn(tmp_path: Path, monkeypatch):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chats = ChatRepository(factory)
    tools = ToolCallRepository(factory, tmp_path / "tool_calls")
    chat = chats.create_chat_with_message("Test", "user", "Search", agent_id=1)

    class Runtime:
        async def generate_text_messages(self, messages, *, think_mode=None, output_json_schema=None):
            text = messages[-1]["content"]
            return json.dumps(["lead one" if "first snippet" in text else "lead two"])

    class Tavily:
        def tavily_search(self, query, topic, time_range, max_results, country, include_domains, exclude_domains):
            return [
                AiWebSearchResult(title="First", url="https://example.test/1", snippet="first snippet", published_date=None, score=1),
                AiWebSearchResult(title="Second", url="https://example.test/2", snippet="second snippet", published_date=None, score=1),
            ]

    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), object(), tavily_web_service=Tavily(),
                       tool_results=tools, tool_summary=ToolSummaryService(tools))
    queue = InferenceQueue()
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)
    turn, owner = await queue.acquire()
    turn.runtime = Runtime()
    token = current_inference_turn.set(turn)
    invocation_token = current_invocation_id.set(turn.invocation_id)
    try:
        async with Client(server, mode="legacy") as client:
            response = await client.call_tool("tavily.search", {"query": "test"}, meta={
                "avalon/execution_context": {"chat_id": chat.id, "invocation_id": turn.invocation_id},
            })
            assert not response.is_error
            hit_ids = response.structured_content["result_ids"]
            assert len(hit_ids) == 2
            assert all(tools.get_by_external_id(hit_id).lead_file is None for hit_id in hit_ids)
            await turn.finish()
            assert "lead one" in Path(tools.get_by_external_id(hit_ids[0]).lead_file).read_text()
            assert "lead two" in Path(tools.get_by_external_id(hit_ids[1]).lead_file).read_text()
            chats.add_message(chat.id, "assistant", "Found")
            chats.add_message(chat.id, "user", "Next")
            context = chats.get_tool_result_context(chat.id, chats.get_llm_context_messages(chat.id))
            assert "lead one" in context and "lead two" in context
            assert "first snippet" not in context and "second snippet" not in context
    finally:
        current_invocation_id.reset(invocation_token)
        current_inference_turn.reset(token)
        queue.release(turn, owner)
        engine.dispose()


@pytest.mark.asyncio
async def test_cached_fetch_in_new_invocation_refreshes_the_thread_context(tmp_path: Path, monkeypatch):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chats = ChatRepository(factory)
    tools = ToolCallRepository(factory, tmp_path / "tool_calls")
    chat = chats.create_chat_with_message("Test", "user", "First", agent_id=1)
    calls = []

    class Content:
        async def get_full_content(self, url):
            calls.append(url)
            return WebContentResponse(url=url, content="Stored detail", truncated=False), "<p>Stored detail</p>", "html"

    server = AuthorizedMcpServer("test")
    register_web_tools(server, object(), Content(), tool_results=tools)
    queue = InferenceQueue()
    monkeypatch.setattr(mcp_server_module, "inference_queue", queue)

    async def fetch_in_new_turn():
        turn, owner = await queue.acquire()
        token = current_inference_turn.set(turn)
        invocation_token = current_invocation_id.set(turn.invocation_id)
        try:
            async with Client(server, mode="legacy") as client:
                response = await client.call_tool("web.httpx_fetch", {"url": "https://example.test/article"}, meta={
                    "avalon/execution_context": {"chat_id": chat.id, "invocation_id": turn.invocation_id},
                })
                assert not response.is_error
                return response.structured_content["id"]
        finally:
            current_invocation_id.reset(invocation_token)
            current_inference_turn.reset(token)
            queue.release(turn, owner)

    try:
        result_id = await fetch_in_new_turn()
        result = tools.get_by_external_id(result_id)
        tools.save_summary_and_lead(result.id, "Summary", "Old lead")
        for number in (2, 3, 4):
            chats.add_message(chat.id, "assistant", "Reply")
            chats.add_message(chat.id, "user", f"Question {number}")
        messages = chats.get_llm_context_messages(chat.id)
        assert "Old lead" in chats.get_tool_result_context(chat.id, messages)
        assert await fetch_in_new_turn() == result_id
        context = chats.get_tool_result_context(chat.id, messages)
        assert "Stored detail" in context
        assert "Old lead" not in context
        assert calls == ["https://example.test/article"]
    finally:
        engine.dispose()
