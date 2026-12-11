"""Recall search indexes and turn matching."""

from datetime import datetime
from unittest.mock import MagicMock

import pytest
from sqlalchemy import text
from alembic import command
from alembic.config import Config

from avalon.backend import user_config as user_config_mod
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import migration_script_location, run_migrations


@pytest.fixture
def repository(tmp_path, monkeypatch):
    path = tmp_path / "recall.sqlite"
    run_migrations(path)
    monkeypatch.setattr(user_config_mod, "_user_config", MagicMock(chat=MagicMock(agent_key="default")))
    engine = create_database_engine(path)
    yield ChatRepository(create_session_factory(engine))
    engine.dispose()


def test_title_summary_index_tracks_changes(repository):
    chat = repository.create_chat("Altes Projekt")
    since = datetime(2000, 1, 1)
    with repository.session_factory() as session:
        session.execute(text("UPDATE chats SET summary='neue Hardware' WHERE id=:id"), {"id": chat.id})
        session.commit()
    search = lambda query: repository.search_recall_chats(query, -1, chat.agent_id, since)
    assert [r["chat_id"] for r in search("Projekt Hardware")] == [chat.id]
    with repository.session_factory() as session:
        session.execute(text("UPDATE chats SET title='Anderes Thema', summary='' WHERE id=:id"), {"id": chat.id})
        session.commit()
    assert search("Projekt Hardware") == []
    repository.delete_chat(chat.id)
    with repository.session_factory() as session:
        assert session.execute(text("SELECT count(*) FROM recall_chat_search")).scalar_one() == 0


def test_turns_and_filters(repository):
    chat = repository.create_chat("Historie")
    current = repository.create_chat("Aktuell")
    user = repository.add_message(chat.id, "user", "Projekt Xaver")
    agent = repository.add_message(chat.id, "assistant", "Hardware Solar")
    alone = repository.add_message(chat.id, "assistant", "Projekt Solar")
    repository.add_message(chat.id, "user", "verwaist keyword")
    repository.add_message(current.id, "assistant", "Projekt Solar")
    since = datetime(2000, 1, 1)
    rows = repository.search_recall_messages("Projekt Solar", current.id, chat.agent_id, since)
    assert {(r["user_message_id"], r["agent_message_id"]) for r in rows} == {(user.id, agent.id), (None, alone.id)}
    assert repository.search_recall_messages("verwaist keyword", current.id, chat.agent_id, since) == []
    assert repository.search_recall_messages("Projekt Solar", current.id, -1, since) == []
    assert repository.search_recall_messages("Projekt Solar", current.id, chat.agent_id, datetime(2999, 1, 1)) == []
    assert repository.search_recall_chats("Historie", chat.id, chat.agent_id, since) == []
    assert repository.search_recall_chats("Historie", current.id, -1, since) == []
    assert repository.search_recall_chats("Historie", current.id, chat.agent_id, datetime(2999, 1, 1)) == []


def test_migration_indexes_existing_summaries(tmp_path):
    path = tmp_path / "old.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(config, "0024")
    engine = create_database_engine(path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO chats (id, title, summary, agent_id) VALUES (10, 'Projekt', 'Solar', (SELECT id FROM agents WHERE key='default'))"))
    engine.dispose()
    command.upgrade(config, "head")
    engine = create_database_engine(path)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT rowid FROM recall_chat_search WHERE recall_chat_search MATCH 'Projekt AND Solar'")).scalar_one() == 10
    engine.dispose()


@pytest.mark.asyncio
async def test_recall_service_combines_real_search_results(repository):
    from avalon.backend.services.recall_memory import RecallMemoryService
    from unittest.mock import AsyncMock, Mock

    historical = repository.create_chat("Projekt Solar")
    current = repository.create_chat("Aktuell")
    user = repository.add_message(historical.id, "user", "Projekt Xaver")
    agent = repository.add_message(historical.id, "assistant", "Solar ist installiert.")
    semantic = Mock(extract=AsyncMock(side_effect=lambda q: q), semantic=AsyncMock(return_value=[]))
    results = await RecallMemoryService(repository, semantic).search(
        "Projekt Solar", current.id, current.agent_id, datetime(2000, 1, 1),
    )
    assert len(results) == 1
    assert results[0]["session_id"] == historical.id
    assert [item["message_id"] for item in results[0]["hits"][0]["messages"]] == [user.id, agent.id]
    assert results[0]["hits"][0]["messages"][1]["content"] == "Solar ist installiert."


@pytest.mark.asyncio
async def test_recall_tool_loop_with_sqlite_history(repository):
    from types import SimpleNamespace
    from mcp.server import MCPServer
    from mcp.server.mcpserver.context import Context
    from avalon.backend.mcp.recall_memory import register_recall_memory_tool
    from avalon.backend.mcp.security import current_agent_id
    from avalon.backend.services.recall_memory import RecallMemoryService
    from avalon.backend.services.tool_runner import ToolRunner
    from unittest.mock import AsyncMock, Mock

    historical = repository.create_chat("Projekt Solar")
    repository.add_message(historical.id, "user", "Projekt Xaver")
    repository.add_message(historical.id, "assistant", "Solar ist installiert.")
    current = repository.create_chat("Aktuell")
    server = MCPServer("recall integration")
    semantic = Mock(extract=AsyncMock(side_effect=lambda q: q), semantic=AsyncMock(return_value=[]))
    register_recall_memory_tool(server, RecallMemoryService(repository, semantic), repository)
    context = Context(request_context=SimpleNamespace(meta={"avalon/execution_context": {"chat_id": current.id}}))

    class Client:
        async def list_tools(self):
            return [{"type": "function", "function": {"name": "recall_memory"}}]

        async def call_tool(self, name, arguments):
            return (await server.call_tool(name, arguments, context)).model_dump(mode="json", by_alias=True)

    class Runtime:
        def __init__(self):
            self.requests = []

        async def generate_tool_response_stream(self, messages, tools):
            self.requests.append(list(messages))
            if len(self.requests) == 1:
                yield {"tool_calls": [{"function": {"name": "recall_memory", "arguments": {"query": "Projekt Solar"}}}]}
            else:
                yield {"content": "Solar ist installiert."}

    runtime = Runtime()
    runner = ToolRunner(runtime, lambda agent_id, chat_id: Client(), repository)
    token = current_agent_id.set(current.agent_id)
    try:
        output = [chunk async for chunk in runner.stream_response(current.agent_id, [], "Recall", current.id)]
    finally:
        current_agent_id.reset(token)
    assert output == ["Solar ist installiert."]
    assert "Solar ist installiert." in runtime.requests[1][-1]["content"]
    assert "Projekt Xaver" in runtime.requests[1][-1]["content"]
    assert repository.get_messages(current.id) == []
