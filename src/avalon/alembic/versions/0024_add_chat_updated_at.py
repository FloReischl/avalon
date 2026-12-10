"""Add a revision timestamp for chat summaries.

Revision ID: 0024
Revises: 0023
"""

from alembic import op
import sqlalchemy as sa

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("chats", sa.Column(
        "updated_at", sa.DateTime(), nullable=False,
        server_default="1970-01-01 00:00:00.000000",
    ))
    op.execute("UPDATE chats SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now') || '000'")


def downgrade() -> None:
    op.drop_column("chats", "updated_at")
