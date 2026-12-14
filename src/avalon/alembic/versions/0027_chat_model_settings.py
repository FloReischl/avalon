"""Persist the last successful turn's model settings."""

from alembic import op
import sqlalchemy as sa

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("chats", sa.Column("model_key", sa.String(), nullable=True))
    op.add_column("chats", sa.Column("think_mode", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("chats", "think_mode")
    op.drop_column("chats", "model_key")
