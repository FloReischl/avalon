"""Add persistent scheduled task configuration.

Revision ID: 0017
Revises: 0016
"""

from alembic import op
import sqlalchemy as sa


revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scheduled_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("task_type", sa.String(16), nullable=False),
        sa.Column("agent_id", sa.Integer(), sa.ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("workflow_key", sa.String(100), nullable=True),
        sa.Column("workflow_payload", sa.Text(), nullable=True),
        sa.Column("use_context", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("schedule_type", sa.String(16), nullable=False),
        sa.Column("schedule_time", sa.String(5), nullable=False),
        sa.Column("weekdays", sa.Text(), nullable=True),
        sa.Column("month_day", sa.Integer(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="SET NULL"), nullable=True),
        sa.Column("last_execution_at", sa.DateTime(), nullable=True),
        sa.Column("last_execution_status", sa.String(16), nullable=True),
        sa.Column("next_execution_at", sa.DateTime(), nullable=False),
        sa.Column("execution_started_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("task_type IN ('prompt', 'workflow')", name="ck_scheduled_tasks_task_type"),
        sa.CheckConstraint("schedule_type IN ('daily', 'weekly', 'monthly')", name="ck_scheduled_tasks_schedule_type"),
        sa.CheckConstraint("last_execution_status IN ('completed', 'failed', 'interrupted') OR last_execution_status IS NULL", name="ck_scheduled_tasks_execution_status"),
    )
    op.create_index("ix_scheduled_tasks_enabled_next_execution", "scheduled_tasks", ["enabled", "next_execution_at"])


def downgrade() -> None:
    op.drop_index("ix_scheduled_tasks_enabled_next_execution", table_name="scheduled_tasks")
    op.drop_table("scheduled_tasks")
