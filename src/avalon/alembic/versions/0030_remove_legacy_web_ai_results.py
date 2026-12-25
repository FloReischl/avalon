"""Remove persisted results of the retired web AI capabilities."""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    legacy = "'web.ai_search', 'web.ai_fetch'"
    result_ids = f"SELECT id FROM tool_call_results WHERE tool IN ({legacy})"
    op.execute(f"DELETE FROM chat_tool_call_results WHERE result_id IN ({result_ids})")
    op.execute(f"DELETE FROM tool_search_hits WHERE search_id IN ({result_ids}) OR result_id IN ({result_ids})")
    op.execute(f"DELETE FROM tool_call_results WHERE tool IN ({legacy})")
    op.execute(f"DELETE FROM messages WHERE id IN (SELECT message_id FROM technical_messages WHERE tool IN ({legacy}))")


def downgrade() -> None:
    pass
