"""Tests for persistent chat repository operations."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from avalon.backend.persistence.chat_repository import ChatRepository
from unittest.mock import MagicMock

from avalon.backend.persistence.database import (
    create_database_engine,
    create_session_factory,
)
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent, Chat, Message
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository
import avalon.backend.user_config as user_config_mod
import avalon.backend.persistence.chat_repository as chat_repository_mod


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide a repository backed by a migrated temporary database."""
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)

    mock_config = MagicMock()
    mock_config.chat.agent_key = "default"
    monkeypatch.setattr(user_config_mod, "_user_config", mock_config)

    engine = create_database_engine(path)
    session_factory = create_session_factory(engine)
    try:
        yield ChatRepository(session_factory), session_factory
    finally:
        engine.dispose()


def test_create_and_get_chat(repository) -> None:
    repo, _ = repository

    created = repo.create_chat("New 2026-09-07 12:00:00")
    loaded = repo.get_chat(created.id)

    assert loaded is not None
    assert loaded.id == created.id
    assert loaded.agent is not None
    assert loaded.agent.key == "default"
    assert loaded.title == "New 2026-09-07 12:00:00"
    assert loaded.pinned is False
    assert loaded.compressed_context == '{"summaries":[],"stars":[]}'
    assert loaded.compressed_through_seq == 0
    assert loaded.compression_version == 0
    assert loaded.compression_error_code is None
    assert loaded.next_message_seq == 1
    assert loaded.summary == ""
    assert loaded.is_summary_dirty is False


def test_summary_dirty_tracks_relevant_chat_changes(repository) -> None:
    repo, session_factory = repository
    chat = repo.create_chat("Chat")

    def clear_dirty() -> None:
        with session_factory.begin() as session:
            session.get(Chat, chat.id).is_summary_dirty = False

    message = repo.add_message(chat.id, "user", "Hallo")
    assert repo.get_chat(chat.id).is_summary_dirty is True
    clear_dirty()
    assert repo.update_message_content(message.id, "Neu")
    assert repo.get_chat(chat.id).is_summary_dirty is True
    clear_dirty()
    repo.rename_chat(chat.id, "Neuer Titel")
    assert repo.get_chat(chat.id).is_summary_dirty is True
    clear_dirty()
    repo.rename_chat(chat.id, "Neuer Titel")
    assert repo.get_chat(chat.id).is_summary_dirty is False
    assert repo.delete_messages_from(chat.id, message.id, 0, 2, '{"summaries":[],"stars":[]}', 0)
    assert repo.get_chat(chat.id).is_summary_dirty is True


def test_first_message_marks_chat_dirty(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat_with_message("Chat", "assistant", "Hallo")
    assert repo.get_chat(chat.id).is_summary_dirty is True


def test_technical_message_does_not_mark_chat_dirty(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")
    repo.add_technical_message(chat.id, type="tool", tool=None, display=False, context=False, messages="[]")
    assert repo.get_chat(chat.id).is_summary_dirty is False


def test_auto_title_change_marks_chat_dirty(repository) -> None:
    repo, _ = repository
    original = "New 2026-09-07 12:00:00"
    chat = repo.create_chat(original)
    assert repo.set_auto_title(chat.id, "Neuer Titel", original)
    assert repo.get_chat(chat.id).is_summary_dirty is True


@pytest.mark.asyncio
async def test_summary_saves_snapshot_and_keeps_changed_chat_dirty(repository):
    from avalon.backend.services.chat_summary import summarize_dirty_chats

    repo, _ = repository
    chat = repo.create_chat_with_message("Titel", "user", "Erste Nachricht")

    class Service:
        async def summarize(self, title, messages):
            assert [message.content for message in messages] == ["Erste Nachricht"]
            repo.add_message(chat.id, "assistant", "Während der Verarbeitung")
            return "Erste Summary"

    await summarize_dirty_chats(repo, Service())
    loaded = repo.get_chat(chat.id)
    assert loaded.summary == "Erste Summary"
    assert loaded.is_summary_dirty is True


def test_summary_revision_detects_title_changed_back(repository):
    repo, _ = repository
    chat = repo.create_chat_with_message("Titel", "user", "Hallo")
    _, revision, _ = repo.get_summary_snapshot(chat.id)
    repo.rename_chat(chat.id, "Anders")
    repo.rename_chat(chat.id, "Titel")
    repo.store_summary(chat.id, revision, "Summary")
    assert repo.get_chat(chat.id).is_summary_dirty is True


def test_summary_revision_increases_even_when_clock_is_behind(repository):
    repo, session_factory = repository
    chat = repo.create_chat("Titel")
    future = datetime(2100, 1, 1)
    with session_factory.begin() as session:
        session.get(Chat, chat.id).updated_at = future
    repo.add_message(chat.id, "user", "Erste")
    first = repo.get_chat(chat.id).updated_at
    repo.add_message(chat.id, "user", "Zweite")
    assert repo.get_chat(chat.id).updated_at > first > future


def test_summary_clears_dirty_when_snapshot_unchanged(repository):
    repo, _ = repository
    chat = repo.create_chat_with_message("Titel", "user", "Hallo")
    _, revision, _ = repo.get_summary_snapshot(chat.id)
    repo.store_summary(chat.id, revision, "Summary")
    loaded = repo.get_chat(chat.id)
    assert loaded.summary == "Summary"
    assert loaded.is_summary_dirty is False


@pytest.mark.asyncio
async def test_summary_task_records_failure_and_continues_with_empty_chat(repository):
    from avalon.backend.services.chat_summary import summarize_dirty_chats

    repo, session_factory = repository
    failed = repo.create_chat_with_message("Fehler", "user", "Nachricht")
    empty = repo.create_chat("Leer")
    with session_factory.begin() as session:
        session.get(Chat, empty.id).is_summary_dirty = True

    class Service:
        async def summarize(self, title, messages):
            if title == "Fehler":
                raise RuntimeError("Modellfehler")
            assert not messages
            return ""

    with pytest.raises(RuntimeError, match="1 chat"):
        await summarize_dirty_chats(repo, Service())
    assert repo.get_chat(failed.id).is_summary_dirty is True
    assert repo.get_chat(empty.id).is_summary_dirty is False
    assert repo.get_chat(empty.id).summary == ""



def test_create_chat_normalizes_title(repository) -> None:
    repo, _ = repository

    chat = repo.create_chat("  New Chat  ")

    assert chat.title == "New Chat"


def test_chat_changes_publish_only_after_successful_persistence(
    repository, monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ = repository
    events = MagicMock()
    monkeypatch.setattr(chat_repository_mod, "get_chat_event_manager", lambda: events)

    repo.create_chat("New Chat")

    assert events.publish.call_count == 1

    with pytest.raises(ValueError):
        repo.create_chat(" ")

    assert events.publish.call_count == 1


@pytest.mark.parametrize("title", ["", " ", "\n\t"])
def test_create_chat_rejects_empty_title(repository, title: str) -> None:
    repo, _ = repository

    with pytest.raises(ValueError):
        repo.create_chat(title)


def test_create_chat_rejects_title_over_200_characters(repository) -> None:
    repo, _ = repository

    with pytest.raises(ValueError):
        repo.create_chat("x" * 201)


def test_create_chat_with_message_is_atomic(repository) -> None:
    repo, _ = repository

    chat = repo.create_chat_with_message(
        "New 2026-09-07 12:00:00",
        "user",
        "Hallo",
    )

    messages = repo.get_messages(chat.id)

    assert len(messages) == 1
    assert messages[0].role == "user"
    assert messages[0].content == "Hallo"


def test_create_chat_with_message_rejects_invalid_message(repository) -> None:
    repo, session_factory = repository

    with pytest.raises(ValueError):
        repo.create_chat_with_message("New Chat", "system", "Hallo")

    with session_factory() as session:
        chat_count = session.scalar(
            select(func.count()).select_from(Chat)
        )

    assert chat_count == 0


def test_add_and_get_messages_in_chronological_order(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    first = repo.add_message(chat.id, "user", "Hallo")
    second = repo.add_message(chat.id, "assistant", "Hallo Flo")

    messages = repo.get_messages(chat.id)

    assert [message.id for message in messages] == [first.id, second.id]
    assert [message.role for message in messages] == ["user", "assistant"]
    assert [message.content for message in messages] == ["Hallo", "Hallo Flo"]
    assert [message.seq for message in messages] == [1, 2]


def test_first_message_uses_sequence_one(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat_with_message("Chat", "user", "Hallo")

    message = repo.get_messages(chat.id)[0]
    loaded = repo.get_chat(chat.id)

    assert message.seq == 1
    assert loaded is not None
    assert loaded.next_message_seq == 2


def test_compression_state_uses_optimistic_locking(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    assert repo.compare_and_set_compression_state(
        chat.id,
        expected_version=0,
        compressed_context='{"summaries":["A"],"stars":[]}',
        compressed_through_seq=8,
    )
    assert not repo.compare_and_set_compression_state(
        chat.id,
        expected_version=0,
        compressed_context='{"summaries":["veraltet"],"stars":[]}',
        compressed_through_seq=9,
    )

    loaded = repo.get_chat(chat.id)
    assert loaded is not None
    assert loaded.compression_version == 1
    assert loaded.compressed_through_seq == 8
    assert loaded.compressed_context == '{"summaries":["A"],"stars":[]}'


def test_terminal_compression_error_is_guarded_by_version(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    assert repo.set_compression_error_if_version(
        chat.id,
        expected_version=0,
        error_code="chat_context_compression_failed",
    )
    assert not repo.compare_and_set_compression_state(
        chat.id,
        expected_version=0,
        compressed_context='{"summaries":[],"stars":[]}',
        compressed_through_seq=0,
    )


@pytest.mark.parametrize("role", ["system", "tool", "", "USER"])
def test_add_message_rejects_invalid_role(repository, role: str) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    with pytest.raises(ValueError):
        repo.add_message(chat.id, role, "Hallo")


def test_add_message_rejects_empty_content(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    with pytest.raises(ValueError):
        repo.add_message(chat.id, "user", "")


def test_context_returns_only_latest_messages_in_chronological_order(
    repository,
) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    for index in range(105):
        repo.add_message(chat.id, "user", f"Message {index}")

    messages = repo.get_context_messages(chat.id)

    assert len(messages) == 100
    assert messages[0].content == "Message 5"
    assert messages[-1].content == "Message 104"


def test_context_supports_explicit_limit(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    for index in range(5):
        repo.add_message(chat.id, "user", f"Message {index}")

    messages = repo.get_context_messages(chat.id, limit=2)

    assert [message.content for message in messages] == [
        "Message 3",
        "Message 4",
    ]


def test_context_rejects_non_positive_limit(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    with pytest.raises(ValueError):
        repo.get_context_messages(chat.id, limit=0)


def test_list_chats_orders_by_latest_message_activity(repository) -> None:
    repo, session_factory = repository
    older_chat = repo.create_chat("Older")
    newer_chat = repo.create_chat("Newer")

    older_message = repo.add_message(older_chat.id, "user", "Older message")
    newer_message = repo.add_message(newer_chat.id, "user", "Newer message")

    base_time = datetime(2026, 9, 7, 10, 0, 0)
    with session_factory() as session:
        session.get(Message, older_message.id).created_at = base_time
        session.get(Message, newer_message.id).created_at = (
            base_time + timedelta(minutes=1)
        )
        session.commit()

    chats = repo.list_chats()

    assert [chat.id for chat in chats] == [newer_chat.id, older_chat.id]


def test_rename_chat_normalizes_title(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Original")

    renamed = repo.rename_chat(chat.id, "  Mein Chat  ")

    assert renamed is not None
    assert renamed.title == "Mein Chat"


@pytest.mark.parametrize("title", ["", " ", "\n\t"])
def test_rename_chat_rejects_empty_title(repository, title: str) -> None:
    repo, _ = repository
    chat = repo.create_chat("Original")

    with pytest.raises(ValueError):
        repo.rename_chat(chat.id, title)


def test_rename_chat_rejects_title_over_200_characters(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Original")

    with pytest.raises(ValueError):
        repo.rename_chat(chat.id, "x" * 201)


def test_rename_unknown_chat_returns_none(repository) -> None:
    repo, _ = repository

    assert repo.rename_chat(999, "Title") is None


def test_set_pinned_persists_state(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")

    pinned = repo.set_pinned(chat.id, True)

    assert pinned is not None
    assert pinned.pinned is True

    loaded = repo.get_chat(chat.id)
    assert loaded is not None
    assert loaded.pinned is True

    unpinned = repo.set_pinned(chat.id, False)

    assert unpinned is not None
    assert unpinned.pinned is False

    loaded = repo.get_chat(chat.id)
    assert loaded is not None
    assert loaded.pinned is False


def test_set_pinned_unknown_chat_returns_none(repository) -> None:
    repo, _ = repository

    assert repo.set_pinned(999, True) is None


def test_auto_title_does_not_override_changed_title(repository) -> None:
    repo, _ = repository
    original = "New 2026-09-07 12:00:00"
    chat = repo.create_chat(original)
    repo.rename_chat(chat.id, "Mein Titel")

    assert repo.set_auto_title(chat.id, "Automatischer Titel", original) is False
    assert repo.get_chat(chat.id).title == "Mein Titel"


def test_auto_title_is_stored(repository) -> None:
    repo, _ = repository
    original = "New 2026-09-07 12:00:00"
    chat = repo.create_chat(original)

    assert repo.set_auto_title(chat.id, "  Persistenz mit SQLite  ", original) is True
    assert repo.get_chat(chat.id).title == "Persistenz mit SQLite"


@pytest.mark.parametrize("title", [
    "New Chat", "New 2026-00-01 12:00:00", "New 2026-01-32 12:00:00",
    "New 2026-01-01 24:00:00", "New 2026-01-01 12:60:00",
    "New 2026-01-01 12:00:00 extra",
])
def test_auto_title_rejects_nonmatching_title(repository, title) -> None:
    repo, _ = repository
    chat = repo.create_chat(title)
    assert not repo.set_auto_title(chat.id, "Generiert", title)
    assert repo.get_chat(chat.id).title == title


def test_title_flag_migration_preserves_existing_chat(tmp_path) -> None:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, text
    from avalon.backend.persistence.migrations import migration_script_location

    path = tmp_path / "old.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(config, "0028")
    engine = create_database_engine(path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO chats (id, title, agent_id, title_is_manual, auto_title_attempted) VALUES (10, 'Mein Titel', 1, 1, 1)"))
    engine.dispose()

    command.upgrade(config, "head")
    engine = create_database_engine(path)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT title FROM chats WHERE id = 10")).scalar_one() == "Mein Titel"
        columns = {column["name"] for column in inspect(connection).get_columns("chats")}
        assert "title_is_manual" not in columns
        assert "auto_title_attempted" not in columns
    engine.dispose()


def test_delete_chat_physically_removes_chat_and_messages(repository) -> None:
    repo, session_factory = repository
    chat = repo.create_chat("Chat")
    repo.add_message(chat.id, "user", "Hallo")
    repo.add_message(chat.id, "assistant", "Hallo Flo")

    assert repo.delete_chat(chat.id) is True
    assert repo.get_chat(chat.id) is None

    with session_factory() as session:
        message_count = session.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.chat_id == chat.id)
        )

    assert message_count == 0


def test_delete_unknown_chat_returns_false(repository) -> None:
    repo, _ = repository

    assert repo.delete_chat(999) is False


def test_list_chats_excludes_unpersisted_empty_chat_concept(repository) -> None:
    repo, session_factory = repository
    chat = repo.create_chat("Empty")

    assert repo.list_chats() == []

    with session_factory() as session:
        persisted = session.get(Chat, chat.id)

    assert persisted is not None


def test_get_chat_and_list_chats_eagerly_load_agent_key(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        agent = Agent(key="hedwig", name="Hedwig", icon="🦉")
        session.add(agent)
        session.commit()
        session.refresh(agent)
        agent_id = agent.id

    chat = repo.create_chat("Hedwig Chat", agent_id=agent_id)
    repo.add_message(chat.id, "user", "Hello Hedwig")

    loaded = repo.get_chat(chat.id)
    assert loaded is not None
    assert loaded.agent is not None
    assert loaded.agent.key == "hedwig"
    assert loaded.agent.name == "Hedwig"

    chats = repo.list_chats()
    assert len(chats) >= 1
    hedwig_chat = next(c for c in chats if c.id == chat.id)
    assert hedwig_chat.agent is not None
    assert hedwig_chat.agent.key == "hedwig"


def test_add_message_supports_agent_id(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        agent = Agent(key="researcher", name="Researcher", icon="🔍")
        session.add(agent)
        session.commit()
        session.refresh(agent)
        agent_id = agent.id

    chat = repo.create_chat("Research Chat")
    user_msg = repo.add_message(chat.id, "user", "Bitte recherchieren.")
    assistant_msg = repo.add_message(
        chat.id, "assistant", "Hier ist das Ergebnis.", agent_id=agent_id
    )

    assert user_msg.agent_id is None
    assert assistant_msg.agent_id == agent_id

    messages = repo.get_messages(chat.id)
    assert len(messages) == 2
    assert messages[0].agent_id is None
    assert messages[0].agent is None
    assert messages[1].agent_id == agent_id
    assert messages[1].agent is not None
    assert messages[1].agent.key == "researcher"


def test_create_chat_with_message_supports_message_agent_id(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        agent = Agent(key="coder", name="Coder", icon="💻")
        session.add(agent)
        session.commit()
        session.refresh(agent)
        agent_id = agent.id

    chat_default = repo.create_chat_with_message(
        "Chat Default", "user", "Start", message_agent_id=None
    )
    first_msg = repo.get_messages(chat_default.id)[0]
    assert first_msg.agent_id is None

    chat_agent_msg = repo.create_chat_with_message(
        "Chat with Agent Message",
        "assistant",
        "Ready",
        message_agent_id=agent_id,
    )
    second_msg = repo.get_messages(chat_agent_msg.id)[0]
    assert second_msg.agent_id == agent_id
    assert second_msg.agent is not None
    assert second_msg.agent.key == "coder"


def test_list_agents_returns_all_agents_ordered_by_id(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        session.add_all(
            [
                Agent(key="zeta", name="Zeta Agent", icon="⚡"),
                Agent(key="alpha", name="Alpha Agent", icon="🅰️"),
            ]
        )
        session.commit()

    agents = repo.list_agents()
    assert len(agents) >= 3  # default agent + zeta + alpha
    keys = [a.key for a in agents]
    assert "default" in keys
    assert "zeta" in keys
    assert "alpha" in keys
    ids = [a.id for a in agents]
    assert ids == sorted(ids)


def test_add_message_defaults_assistant_agent_id_to_chat_agent(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        agent = Agent(key="expert", name="Expert", icon="🎓")
        session.add(agent)
        session.commit()
        session.refresh(agent)
        agent_id = agent.id

    chat = repo.create_chat("Expert Chat", agent_id=agent_id)
    user_msg = repo.add_message(chat.id, "user", "Question")
    assistant_msg = repo.add_message(chat.id, "assistant", "Answer without explicit agent_id")

    assert user_msg.agent_id is None
    assert assistant_msg.agent_id == agent_id


def test_create_chat_with_message_defaults_assistant_to_chat_agent(repository) -> None:
    repo, session_factory = repository
    with session_factory() as session:
        agent = Agent(key="greeter", name="Greeter", icon="👋")
        session.add(agent)
        session.commit()
        session.refresh(agent)
        agent_id = agent.id

    chat = repo.create_chat_with_message(
        "Welcome Chat", "assistant", "Welcome!", agent_id=agent_id
    )
    msg = repo.get_messages(chat.id)[0]
    assert msg.agent_id == agent_id




def test_task_response_does_not_overwrite_unread_error(repository):
    repo, factory = repository
    chat = repo.create_chat("Task")
    task = ScheduledTaskRepository(factory).create_task(
        name="Report", task_type="prompt", agent_id=chat.agent_id, prompt="Report",
        schedule_type="daily", schedule_time="09:00",
    )
    repo.mark_task_error_unread(chat.id)
    repo.add_message(chat.id, "assistant", "completed", source_task_id=task.id, source_task_name="Report")
    assert repo.get_chat(chat.id).task_unread_status == "error"


def test_model_settings_survive_other_messages(repository) -> None:
    repo, _ = repository
    chat = repo.create_chat("Chat")
    repo.add_message(chat.id, "assistant", "Antwort", model_key="qwen", think_mode=True)
    repo.add_message(chat.id, "user", "Weiter")
    loaded = repo.get_chat(chat.id)
    assert (loaded.model_key, loaded.think_mode) == ("qwen", True)
    repo.add_message(chat.id, "assistant", "Antwort", model_key="default", think_mode=None)
    loaded = repo.get_chat(chat.id)
    assert (loaded.model_key, loaded.think_mode) == ("default", None)
