"""Persist the per-source check queue and coverage metadata."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    Uuid,
    text,
)

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_schedules",
        Column(
            "source_id",
            Uuid(),
            ForeignKey("sources.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        Column("next_at", DateTime(timezone=True), nullable=False),
        Column("due_at", DateTime(timezone=True)),
        Column("started_at", DateTime(timezone=True)),
        CheckConstraint(
            "started_at IS NULL OR due_at IS NOT NULL",
            name="ck_source_schedule_started",
        ),
    )
    op.create_index(
        "ix_source_schedules_due",
        "source_schedules",
        ["due_at"],
        postgresql_where=text("due_at IS NOT NULL"),
    )
    op.create_index(
        "ix_source_schedules_next",
        "source_schedules",
        ["next_at"],
        postgresql_where=text("due_at IS NULL"),
    )
    op.add_column(
        "tender_checks", Column("pages", Integer(), nullable=False, server_default="0")
    )
    op.add_column("tender_checks", Column("list_url", Text()))
    op.add_column("tender_checks", Column("resume_url", Text()))
    op.execute(
        """
        WITH slots AS (
            SELECT id, now() + make_interval(
                secs => (('x' || left(url_key, 6))::bit(24)::integer % 900)
            ) AS first_at
            FROM sources
        )
        INSERT INTO source_schedules (source_id, due_at, next_at)
        SELECT id, first_at, first_at + interval '6 hours' FROM slots
        """
    )


def downgrade() -> None:
    op.drop_column("tender_checks", "resume_url")
    op.drop_column("tender_checks", "list_url")
    op.drop_column("tender_checks", "pages")
    op.drop_table("source_schedules")
