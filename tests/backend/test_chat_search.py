"""Tests for SQLite-backed chat full-text search."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
import avalon.backend.user_config as user_config_mod


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ChatRepository:
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    config = MagicMock(chat=MagicMock(agent_key="default"))
    monkeypatch.setattr(user_config_mod, "_user_config", config)
    engine = create_database_engine(path)
    try:
        yield ChatRepository(create_session_factory(engine))
    finally:
        engine.dispose()


def test_search_finds_titles_messages_prefixes_and_terms_across_messages(repository: ChatRepository) -> None:
    chat = repository.create_chat_with_message("SQLite Architektur", "user", "Die Persistenz verwendet FTS5.")
    repository.add_message(chat.id, "assistant", "Eine Präfixsuche ist möglich.")

    assert [result["chat_id"] for result in repository.search_chats("sqlite")] == [chat.id]
    assert [result["chat_id"] for result in repository.search_chats("präfix")] == [chat.id]
    result = repository.search_chats("möglich")[0]
    assert result["chat_id"] == chat.id
    assert result["snippet"] == "Eine Präfixsuche ist möglich."


def test_search_returns_one_result_and_tracks_changes_and_deletions(repository: ChatRepository) -> None:
    chat = repository.create_chat_with_message("Titel", "user", "gesuchter Inhalt")
    repository.add_message(chat.id, "assistant", "gesuchter Inhalt erneut")

    assert len(repository.search_chats("gesuchter")) == 1
    message = repository.get_text_messages(chat.id)[0]
    assert repository.update_message_content(message.id, "ersetzt")
    assert repository.search_chats("Inhalt")
    repository.delete_messages_from(chat.id, repository.get_text_messages(chat.id)[1].id, 0, 3, '{"summaries":[],"stars":[]}', 0)
    assert repository.search_chats("erneut") == []
    assert repository.delete_chat(chat.id)
    assert repository.search_chats("ersetzt") == []


def test_search_ignores_empty_and_fts_syntax(repository: ChatRepository) -> None:
    repository.create_chat_with_message("Titel", "user", "sicherer Inhalt")

    assert repository.search_chats("") == []
    assert repository.search_chats('" OR * :') == []


def test_search_snippet_matches_unicode_normalized_term_and_returns_plain_text(repository: ChatRepository) -> None:
    content = "Anfang " + ("x" * 220) + " café am Ende"
    chat = repository.create_chat_with_message("Titel", "user", content)

    result = repository.search_chats("cafe")[0]

    assert result["chat_id"] == chat.id
    assert "café" in result["snippet"]
    assert repository.search_chats("caf")[0]["snippet"].endswith("café am Ende")
    assert ChatRepository._search_snippet("<b>café</b>", ["cafe"]) == "café"


def test_search_ands_terms_across_messages_and_excludes_partial_chats(repository: ChatRepository) -> None:
    matching = repository.create_chat_with_message("Vollständig", "user", "alpha steht hier")
    repository.add_message(matching.id, "assistant", "beta steht nur hier")
    partial = repository.create_chat_with_message("Unvollständig", "user", "alpha ohne zweiten Begriff")

    results = repository.search_chats("alpha beta")

    assert [result["chat_id"] for result in results] == [matching.id]
    assert "alpha" in results[0]["snippet"] or "beta" in results[0]["snippet"]
    assert partial.id not in [result["chat_id"] for result in results]


def test_search_sorts_title_matches_by_relevance_and_last_message_time(repository: ChatRepository) -> None:
    title_match = repository.create_chat_with_message("Avalon Suche", "user", "anderer Text")
    message_match = repository.create_chat_with_message("Anderer Titel", "user", "Avalon in Nachricht")
    older = repository.create_chat_with_message("Älter", "user", "Avalon alt")

    with repository.session_factory() as session:
        from datetime import datetime, timezone
        from sqlalchemy import update
        from avalon.backend.persistence.models import Message

        session.execute(update(Message).where(Message.chat_id == title_match.id).values(created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
        session.execute(update(Message).where(Message.chat_id == message_match.id).values(created_at=datetime(2026, 2, 1, tzinfo=timezone.utc)))
        session.execute(update(Message).where(Message.chat_id == older.id).values(created_at=datetime(2025, 1, 1, tzinfo=timezone.utc)))
        session.commit()

    assert repository.search_chats("avalon")[0]["chat_id"] == title_match.id
    newest = repository.search_chats("avalon", "newest")
    assert [result["chat_id"] for result in newest] == [message_match.id, title_match.id, older.id]
    assert newest[0]["last_message_at"].year == 2026


def test_migration_indexes_chats_that_existed_before_fts_migration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from alembic import command
    from alembic.config import Config
    from avalon.backend.persistence.migrations import migration_script_location

    path = tmp_path / "preexisting.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(config, "0019")
    engine = create_database_engine(path)
    try:
        from sqlalchemy import text

        with engine.begin() as connection:
            connection.execute(text("INSERT INTO chats (id, title, agent_id) VALUES (1, 'Vorhandener Chat', (SELECT id FROM agents WHERE key = 'default'))"))
            connection.execute(text("INSERT INTO messages (id, chat_id, kind, seq) VALUES (1, 1, 'text', 1)"))
            connection.execute(text("INSERT INTO text_messages (message_id, role, content) VALUES (1, 'user', 'bereits gespeichert')"))
    finally:
        engine.dispose()

    command.upgrade(config, "head")
    engine = create_database_engine(path)
    try:
        repository = ChatRepository(create_session_factory(engine))
        assert [result["title"] for result in repository.search_chats("gespeichert")] == ["Vorhandener Chat"]
        assert repository.get_chat(1).is_summary_dirty is True
        assert repository.get_chat(1).summary == ""
    finally:
        engine.dispose()


def test_search_updates_and_removes_title_index_entries(repository: ChatRepository) -> None:
    chat = repository.create_chat_with_message("Alter Titel", "user", "unveränderter Inhalt")

    assert repository.rename_chat(chat.id, "Neuer Titel") is not None
    assert repository.search_chats("alter") == []
    assert [result["chat_id"] for result in repository.search_chats("neu")] == [chat.id]
    assert repository.delete_chat(chat.id)
    assert repository.search_chats("neu") == []
