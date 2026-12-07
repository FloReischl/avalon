"""Generalize persisted progress messages.

Revision ID: 0016
Revises: 0015
"""

from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.rename_table("progress_messages", "technical_messages")
    op.add_column("technical_messages", sa.Column("type", sa.String(32), nullable=False, server_default="progress"))
    op.add_column("technical_messages", sa.Column("tool", sa.String(100), nullable=True))
    op.add_column("technical_messages", sa.Column("display", sa.Boolean(), nullable=False, server_default="1"))
    op.add_column("technical_messages", sa.Column("context", sa.Boolean(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("technical_messages") as batch:
        batch.drop_column("context")
        batch.drop_column("display")
        batch.drop_column("tool")
        batch.drop_column("type")
    op.rename_table("technical_messages", "progress_messages")
