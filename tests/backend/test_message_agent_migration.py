"""Migration and backfill test for message.agent_id (revision 0014)."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from avalon.backend.persistence.database import create_database_engine, database_url
from avalon.backend.persistence.migrations import migration_script_location


def test_0014_backfills_assistant_and_progress_messages_and_downgrades_cleanly(
    tmp_path: Path,
) -> None:
    database = tmp_path / "avalon.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", database_url(database))

    # 1. Upgrade to revision 0013
    command.upgrade(config, "0013")

    engine = create_database_engine(database)
    try:
        with engine.begin() as conn:
            # Insert second agent (default agent id=1 was already created by migration 0012)
            conn.execute(
                text(
                    "INSERT INTO agents (id, key, name, icon) VALUES "
                    "(2, 'coder', 'Coder Agent', '💻')"
                )
            )
            # Create chats
            conn.execute(
                text(
                    "INSERT INTO chats (id, agent_id, title, next_message_seq) VALUES "
                    "(1, 1, 'Chat 1', 4), "
                    "(2, 2, 'Chat 2', 3)"
                )
            )
            # Create messages in Chat 1:
            # seq 1: user text
            conn.execute(
                text(
                    "INSERT INTO messages (id, chat_id, kind, seq) VALUES (1, 1, 'text', 1)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO text_messages (message_id, role, content) "
                    "VALUES (1, 'user', 'Frage 1')"
                )
            )
            # seq 2: assistant text
            conn.execute(
                text(
                    "INSERT INTO messages (id, chat_id, kind, seq) VALUES (2, 1, 'text', 2)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO text_messages (message_id, role, content) "
                    "VALUES (2, 'assistant', 'Antwort 1')"
                )
            )
            # seq 3: progress
            conn.execute(
                text(
                    "INSERT INTO messages (id, chat_id, kind, seq) VALUES (3, 1, 'progress', 3)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO progress_messages (message_id, messages) "
                    "VALUES (3, '[\"step 1\"]')"
                )
            )

            # Create messages in Chat 2:
            # seq 1: user text
            conn.execute(
                text(
                    "INSERT INTO messages (id, chat_id, kind, seq) VALUES (4, 2, 'text', 1)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO text_messages (message_id, role, content) "
                    "VALUES (4, 'user', 'Frage 2')"
                )
            )
            # seq 2: assistant text
            conn.execute(
                text(
                    "INSERT INTO messages (id, chat_id, kind, seq) VALUES (5, 2, 'text', 2)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO text_messages (message_id, role, content) "
                    "VALUES (5, 'assistant', 'Antwort 2')"
                )
            )
    finally:
        engine.dispose()

    # 2. Upgrade to 0014 (head)
    command.upgrade(config, "0014")

    engine = create_database_engine(database)
    try:
        with engine.connect() as conn:
            rows = {
                row[0]: row[1]
                for row in conn.execute(
                    text("SELECT id, agent_id FROM messages ORDER BY id")
                )
            }
            # Message 1: user in Chat 1 -> agent_id must be None
            assert rows[1] is None
            # Message 2: assistant in Chat 1 -> agent_id must be 1 (Chat 1's agent)
            assert rows[2] == 1
            # Message 3: progress in Chat 1 -> agent_id must be 1 (Chat 1's agent)
            assert rows[3] == 1
            # Message 4: user in Chat 2 -> agent_id must be None
            assert rows[4] is None
            # Message 5: assistant in Chat 2 -> agent_id must be 2 (Chat 2's agent)
            assert rows[5] == 2
    finally:
        engine.dispose()

    # 3. Downgrade to 0013
    command.downgrade(config, "0013")

    engine = create_database_engine(database)
    try:
        with engine.connect() as conn:
            columns = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(messages)"))
            ]
            assert "agent_id" not in columns
    finally:
        engine.dispose()

    # 4. Upgrade back to 0014
    command.upgrade(config, "0014")

    engine = create_database_engine(database)
    try:
        with engine.connect() as conn:
            columns = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(messages)"))
            ]
            assert "agent_id" in columns
    finally:
        engine.dispose()
