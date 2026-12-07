"""Technical message migration and persistence contracts."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory, database_url
from avalon.backend.persistence.migrations import migration_script_location
from avalon.backend.persistence.models import Agent
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository


@pytest.mark.parametrize("with_progress", [False, True])
def test_migrates_existing_progress_and_workflow(tmp_path, with_progress):
    path = tmp_path / "db.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", database_url(path))
    command.upgrade(config, "0015")
    engine = create_database_engine(path)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO chats (id, agent_id, title, next_message_seq) VALUES (1, 1, 'Chat', 3)"))
        if with_progress:
            conn.execute(text("INSERT INTO messages (id, chat_id, kind, seq, invocation_id) VALUES (7, 1, 'progress', 2, 'abc')"))
            conn.execute(text("INSERT INTO progress_messages (message_id, messages, updated_at) VALUES (7, '[\"step\"]', '2020-01-01 12:00:00')"))
            conn.execute(text("INSERT INTO workflow_executions (id, progress_message_id, workflow_key, state) VALUES (9, 7, 'test', 'running')"))
    engine.dispose()
    command.upgrade(config, "head")
    engine = create_database_engine(path)
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT m.id, m.chat_id, m.seq, m.invocation_id, t.type, t.tool, t.display, t.context, t.messages, t.updated_at FROM messages m JOIN technical_messages t ON t.message_id = m.id")).all()
        if with_progress:
            assert tuple(rows[0]) == (7, 1, 2, 'abc', 'progress', None, 1, 0, '["step"]', '2020-01-01 12:00:00')
            assert conn.execute(text("SELECT progress_message_id FROM workflow_executions WHERE id = 9")).scalar_one() == 7
            assert conn.execute(text("PRAGMA foreign_key_check")).all() == []
        else:
            assert rows == []
    engine.dispose()


def test_technical_messages_roundtrip_in_shared_sequence(tmp_path):
    path = tmp_path / "db.sqlite"
    from avalon.backend.persistence.migrations import run_migrations
    run_migrations(path)
    engine = create_database_engine(path)
    repo = ChatRepository(create_session_factory(engine))
    chat = repo.create_chat("Chat")
    repo.add_message(chat.id, "user", "Question")
    progress = repo.add_technical_message(chat.id, type="progress", tool=None, display=True, context=False, messages='["step"]')
    result = repo.add_technical_message(chat.id, type="tool_result", tool="web.search", display=False, context=True, messages='["https://example.org"]')
    independent = repo.add_technical_message(chat.id, type="tool_result", tool="web.search", display=True, context=True, messages='[]')
    other = repo.create_chat("Other")
    assert repo.get_messages(other.id) == []
    loaded = repo.get_messages(chat.id)
    assert [m.seq for m in loaded] == [1, 2, 3, 4]
    assert (loaded[1].id, loaded[1].type, loaded[1].tool, loaded[1].display, loaded[1].context, loaded[1].messages) == (progress.id, "progress", None, True, False, '["step"]')
    assert (loaded[2].id, loaded[2].type, loaded[2].tool, loaded[2].display, loaded[2].context, loaded[2].messages) == (result.id, "tool_result", "web.search", False, True, '["https://example.org"]')
    assert (loaded[3].id, loaded[3].display, loaded[3].context) == (independent.id, True, True)
    engine.dispose()


def test_task_sources_are_persisted_for_chat_messages(tmp_path):
    path = tmp_path / "db.sqlite"
    from avalon.backend.persistence.migrations import run_migrations
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.add(Agent(key="agent", name="Agent"))
    task = ScheduledTaskRepository(factory).create_task(
        name="Daily report", task_type="prompt", agent_id=1, prompt="Report",
        schedule_type="daily", schedule_time="09:00",
    )
    repo = ChatRepository(factory)
    chat = repo.create_chat("Chat")

    message = repo.add_message(
        chat.id, "assistant", "Task result", source_task_id=task.id,
        source_task_name="Daily report",
    )
    progress = repo.add_technical_message(
        chat.id, type="progress", tool=None, display=True, context=False,
        messages='["step"]', source_task_id=task.id, source_task_name="Daily report",
    )

    assert (message.source_task_id, message.source_task_name) == (task.id, "Daily report")
    assert (progress.source_task_id, progress.source_task_name) == (task.id, "Daily report")
    engine.dispose()
