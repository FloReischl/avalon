"""Add scheduled-task provenance to persisted chat messages.

Revision ID: 0018
Revises: 0017
"""

from alembic import op
import sqlalchemy as sa


revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("source_task_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("source_task_name", sa.String(200), nullable=True))
        batch.create_foreign_key(
            "fk_messages_source_task_id", "scheduled_tasks", ["source_task_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("messages") as batch:
        batch.drop_constraint("fk_messages_source_task_id", type_="foreignkey")
        batch.drop_column("source_task_name")
        batch.drop_column("source_task_id")
