"""Allow system tasks.

Revision ID: 0023
Revises: 0022
"""

from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("scheduled_tasks") as batch:
        batch.drop_constraint("ck_scheduled_tasks_task_type", type_="check")
        batch.create_check_constraint("ck_scheduled_tasks_task_type", "task_type IN ('prompt', 'workflow', 'system')")


def downgrade() -> None:
    op.execute("DELETE FROM scheduled_tasks WHERE task_type = 'system'")
    with op.batch_alter_table("scheduled_tasks") as batch:
        batch.drop_constraint("ck_scheduled_tasks_task_type", type_="check")
        batch.create_check_constraint("ck_scheduled_tasks_task_type", "task_type IN ('prompt', 'workflow')")
