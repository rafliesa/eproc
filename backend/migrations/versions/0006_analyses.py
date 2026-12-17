"""Add queued analyses, their links to tenders and recorded AI usage."""

from alembic import op
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analyses",
        Column("key", String(64), primary_key=True),
        Column("task", String(16), nullable=False),
        Column("source_id", Uuid(), ForeignKey("sources.id", ondelete="CASCADE")),
        Column("input", JSONB(), nullable=False),
        Column("context", JSONB()),
        Column("local_only", Boolean(), nullable=False),
        Column("status", String(8), nullable=False),
        Column("reason", String(32)),
        Column("result", JSONB()),
        Column("provider", Text()),
        Column("model", Text()),
        Column("attempts", Integer(), nullable=False, server_default="0"),
        Column("rejections", Integer(), nullable=False, server_default="0"),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("next_at", DateTime(timezone=True), nullable=False),
        Column("completed_at", DateTime(timezone=True)),
        CheckConstraint(
            "status IN ('pending', 'done', 'failed')", name="ck_analyses_status"
        ),
        CheckConstraint(
            "(status = 'done') = (result IS NOT NULL)", name="ck_analyses_result"
        ),
    )
    op.create_index(
        "ix_analyses_pending",
        "analyses",
        ["next_at"],
        postgresql_where=text("status = 'pending'"),
    )
    op.create_table(
        "tender_analyses",
        Column(
            "tender_id",
            Uuid(),
            ForeignKey("tenders.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        Column("version_id", Uuid(), nullable=False),
        Column(
            "key",
            String(64),
            ForeignKey("analyses.key", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_table(
        "ai_usage",
        Column("id", Uuid(), primary_key=True),
        Column("analysis_key", String(64), nullable=False),
        Column("started_at", DateTime(timezone=True), nullable=False),
        Column("provider", Text(), nullable=False),
        Column("model", Text(), nullable=False),
        Column("outcome", String(16), nullable=False),
        Column("input_tokens", Integer()),
        Column("cached_tokens", Integer()),
        Column("output_tokens", Integer()),
        Column("cost_idr", Numeric(14, 4), nullable=False),
        Column("estimated", Boolean(), nullable=False),
    )
    op.create_index("ix_ai_usage_started", "ai_usage", ["started_at"])


def downgrade() -> None:
    op.drop_table("ai_usage")
    op.drop_table("tender_analyses")
    op.drop_table("analyses")
