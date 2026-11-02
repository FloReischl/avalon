"""Add the SQLite FTS5 index for chat search.

Revision ID: 0020
Revises: 0019
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE VIRTUAL TABLE chat_search USING fts5(
            chat_id UNINDEXED,
            message_id UNINDEXED,
            document_type UNINDEXED,
            title,
            content,
            tokenize='unicode61'
        )
    """)
    op.execute("""
        INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
        SELECT id, NULL, 'title', title, '' FROM chats
    """)
    op.execute("""
        INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
        SELECT messages.chat_id, messages.id, 'message', '', text_messages.content
        FROM messages JOIN text_messages ON text_messages.message_id = messages.id
    """)
    op.execute("""
        CREATE TRIGGER chat_search_chats_ai AFTER INSERT ON chats BEGIN
          INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
          VALUES (new.id, NULL, 'title', new.title, '');
        END
    """)
    op.execute("""
        CREATE TRIGGER chat_search_chats_au AFTER UPDATE OF title ON chats BEGIN
          DELETE FROM chat_search WHERE chat_id = old.id AND document_type = 'title';
          INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
          VALUES (new.id, NULL, 'title', new.title, '');
        END
    """)
    op.execute("""
        CREATE TRIGGER chat_search_chats_ad AFTER DELETE ON chats BEGIN
          DELETE FROM chat_search WHERE chat_id = old.id;
        END
    """)
    op.execute("""
        CREATE TRIGGER chat_search_text_messages_ai AFTER INSERT ON text_messages BEGIN
          INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
          SELECT chat_id, id, 'message', '', new.content FROM messages WHERE id = new.message_id;
        END
    """)
    op.execute("""
        CREATE TRIGGER chat_search_text_messages_au AFTER UPDATE OF content ON text_messages BEGIN
          DELETE FROM chat_search WHERE message_id = old.message_id AND document_type = 'message';
          INSERT INTO chat_search (chat_id, message_id, document_type, title, content)
          SELECT chat_id, id, 'message', '', new.content FROM messages WHERE id = new.message_id;
        END
    """)
    op.execute("""
        CREATE TRIGGER chat_search_text_messages_ad AFTER DELETE ON text_messages BEGIN
          DELETE FROM chat_search WHERE message_id = old.message_id AND document_type = 'message';
        END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER chat_search_text_messages_ad")
    op.execute("DROP TRIGGER chat_search_text_messages_au")
    op.execute("DROP TRIGGER chat_search_text_messages_ai")
    op.execute("DROP TRIGGER chat_search_chats_ad")
    op.execute("DROP TRIGGER chat_search_chats_au")
    op.execute("DROP TRIGGER chat_search_chats_ai")
    op.execute("DROP TABLE chat_search")
