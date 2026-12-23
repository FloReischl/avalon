"""Remove obsolete automatic-title flags."""

from alembic import op
import sqlalchemy as sa

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("chats", "title_is_manual")
    op.drop_column("chats", "auto_title_attempted")


def downgrade() -> None:
    op.add_column("chats", sa.Column("title_is_manual", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column("chats", sa.Column("auto_title_attempted", sa.Boolean(), nullable=False, server_default="0"))
