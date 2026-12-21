"""Persist web tool results, search hits and chat associations."""

from alembic import op
import sqlalchemy as sa

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tool_call_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ext_id", sa.String(), nullable=False, unique=True),
        sa.Column("tool", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("cache_key", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("length", sa.Integer(), nullable=True),
        sa.Column("content_file", sa.Text(), nullable=True),
        sa.Column("markdown_file", sa.Text(), nullable=True),
        sa.Column("summary_file", sa.Text(), nullable=True),
        sa.Column("lead_file", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
    )
    op.create_index("ix_tool_call_results_tool", "tool_call_results", ["tool"])
    op.create_index("ix_tool_call_results_cache_key", "tool_call_results", ["cache_key"])
    op.create_table(
        "tool_search_hits",
        sa.Column("search_id", sa.Integer(), sa.ForeignKey("tool_call_results.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("result_id", sa.Integer(), sa.ForeignKey("tool_call_results.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
    )
    op.create_table(
        "chat_tool_call_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("result_id", sa.Integer(), sa.ForeignKey("tool_call_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invocation_id", sa.String(), nullable=False),
        sa.Column("turn_seq", sa.Integer(), nullable=False),
    )
    op.create_index("ix_chat_tool_call_results_chat_id", "chat_tool_call_results", ["chat_id"])


def downgrade() -> None:
    op.drop_table("chat_tool_call_results")
    op.drop_table("tool_search_hits")
    op.drop_table("tool_call_results")
