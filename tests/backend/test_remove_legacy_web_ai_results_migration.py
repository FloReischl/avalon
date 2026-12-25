import importlib

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text


def test_removes_only_legacy_results_and_their_associations():
    engine = create_engine("sqlite://")
    migration = importlib.import_module("avalon.alembic.versions.0030_remove_legacy_web_ai_results")
    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=ON"))
        for statement in (
            "CREATE TABLE tool_call_results (id INTEGER PRIMARY KEY, tool TEXT NOT NULL)",
            "CREATE TABLE tool_search_hits (search_id INTEGER REFERENCES tool_call_results(id), result_id INTEGER REFERENCES tool_call_results(id))",
            "CREATE TABLE chat_tool_call_results (result_id INTEGER REFERENCES tool_call_results(id))",
            "CREATE TABLE messages (id INTEGER PRIMARY KEY)",
            "CREATE TABLE technical_messages (message_id INTEGER REFERENCES messages(id) ON DELETE CASCADE, tool TEXT)",
            "INSERT INTO tool_call_results VALUES (1, 'web.ai_search'), (2, 'web.ai_search'), (3, 'web.ai_fetch'), (4, 'tavily.search')",
            "INSERT INTO tool_search_hits VALUES (1, 2)",
            "INSERT INTO chat_tool_call_results VALUES (1), (3), (4)",
            "INSERT INTO messages VALUES (1), (2)",
            "INSERT INTO technical_messages VALUES (1, 'web.ai_search'), (2, 'tavily.search')",
        ):
            connection.execute(text(statement))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        assert connection.execute(text("SELECT * FROM tool_call_results")).all() == [(4, 'tavily.search')]
        assert connection.execute(text("SELECT * FROM tool_search_hits")).all() == []
        assert connection.execute(text("SELECT * FROM chat_tool_call_results")).all() == [(4,)]
        assert connection.execute(text("SELECT * FROM messages")).all() == [(2,)]
        assert connection.execute(text("SELECT * FROM technical_messages")).all() == [(2, 'tavily.search')]
