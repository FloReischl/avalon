"""Add agent long-term memories and their sqlite-vec index.

Revision ID: 0021
Revises: 0020
"""

from alembic import op
import sqlalchemy as sa

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agent_id", sa.Integer(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_memories_agent_id", "memories", ["agent_id"])
    op.execute("CREATE VIRTUAL TABLE memory_embeddings USING vec0(embedding float[768])")


def downgrade() -> None:
    op.execute("DROP TABLE memory_embeddings")
    op.drop_index("ix_memories_agent_id", table_name="memories")
    op.drop_table("memories")
