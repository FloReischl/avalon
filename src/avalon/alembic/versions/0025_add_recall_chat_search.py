"""Index chat titles and summaries together for recall.

Revision ID: 0025
Revises: 0024
"""

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE VIRTUAL TABLE recall_chat_search USING fts5(
            title, summary, tokenize='unicode61'
        )
    """)
    op.execute("""
        INSERT INTO recall_chat_search(rowid, title, summary)
        SELECT id, title, summary FROM chats
    """)
    op.execute("""
        CREATE TRIGGER recall_chat_search_ai AFTER INSERT ON chats BEGIN
          INSERT INTO recall_chat_search(rowid, title, summary)
          VALUES (new.id, new.title, new.summary);
        END
    """)
    op.execute("""
        CREATE TRIGGER recall_chat_search_au AFTER UPDATE OF title, summary ON chats BEGIN
          DELETE FROM recall_chat_search WHERE rowid = old.id;
          INSERT INTO recall_chat_search(rowid, title, summary)
          VALUES (new.id, new.title, new.summary);
        END
    """)
    op.execute("""
        CREATE TRIGGER recall_chat_search_ad AFTER DELETE ON chats BEGIN
          DELETE FROM recall_chat_search WHERE rowid = old.id;
        END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER recall_chat_search_ad")
    op.execute("DROP TRIGGER recall_chat_search_au")
    op.execute("DROP TRIGGER recall_chat_search_ai")
    op.execute("DROP TABLE recall_chat_search")
