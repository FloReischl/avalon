"""Clear memories created with the previous embedding model.

Revision ID: 0026
Revises: 0025
"""

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM memory_embeddings")
    op.execute("DELETE FROM memories")
    op.execute("""
        CREATE TABLE chat_embedding_documents (
            id INTEGER PRIMARY KEY,
            chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
            document_type TEXT NOT NULL CHECK (document_type IN ('chat', 'turn')),
            agent_message_id INTEGER REFERENCES messages(id) ON DELETE CASCADE,
            user_message_id INTEGER REFERENCES messages(id) ON DELETE CASCADE,
            content_hash TEXT NOT NULL,
            CHECK ((document_type = 'chat' AND agent_message_id IS NULL AND user_message_id IS NULL)
                OR (document_type = 'turn' AND agent_message_id IS NOT NULL))
        )
    """)
    op.execute("CREATE UNIQUE INDEX ix_chat_embedding_chat ON chat_embedding_documents(chat_id) WHERE document_type = 'chat'")
    op.execute("CREATE UNIQUE INDEX ix_chat_embedding_turn ON chat_embedding_documents(agent_message_id) WHERE document_type = 'turn'")
    op.execute("CREATE VIRTUAL TABLE chat_embeddings USING vec0(embedding float[768])")
    op.execute("""
        CREATE TRIGGER delete_chat_embedding AFTER DELETE ON chat_embedding_documents
        BEGIN
            DELETE FROM chat_embeddings WHERE rowid = OLD.id;
        END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER delete_chat_embedding")
    op.execute("DROP TABLE chat_embeddings")
    op.execute("DROP TABLE chat_embedding_documents")
