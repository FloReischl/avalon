"""Add message agent_id and backfill assistant and progress messages.

Revision ID: 0014
Revises: 0013
"""

from alembic import op
import sqlalchemy as sa


revision: str = "0014"
down_revision: str | None = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add agent_id to messages and backfill historic assistant and progress messages."""
    with op.batch_alter_table("messages") as batch:
        batch.add_column(
            sa.Column(
                "agent_id",
                sa.Integer(),
                sa.ForeignKey("agents.id", name="fk_messages_agent_id", ondelete="SET NULL"),
                nullable=True,
            )
        )

    op.execute(
        """
        UPDATE messages
        SET agent_id = (
            SELECT chats.agent_id
            FROM chats
            WHERE chats.id = messages.chat_id
        )
        WHERE (
            id IN (SELECT message_id FROM text_messages WHERE role = 'assistant')
            OR kind = 'progress'
        )
        """
    )


def downgrade() -> None:
    """Remove agent_id from messages."""
    with op.batch_alter_table("messages") as batch:
        batch.drop_column("agent_id")
