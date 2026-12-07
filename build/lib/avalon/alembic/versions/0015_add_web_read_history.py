"""Add persistent web read history.

Revision ID: 0015
Revises: 0014
"""

from alembic import op
import sqlalchemy as sa

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "web_read_history",
        sa.Column("url", sa.Text(), primary_key=True),
        sa.Column("read_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
    )


def downgrade() -> None:
    op.drop_table("web_read_history")
