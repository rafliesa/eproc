"""Add versioned source reading rules."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_rules",
        Column("id", Uuid(), primary_key=True),
        Column(
            "source_id",
            Uuid(),
            ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("version", Integer(), nullable=False),
        Column("status", String(9), nullable=False),
        Column("rule", JSONB(), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("checked_at", DateTime(timezone=True)),
        UniqueConstraint("source_id", "version", name="uq_source_rules_version"),
        CheckConstraint(
            "status IN ('candidate', 'active', 'rejected', 'retired')",
            name="ck_source_rules_status",
        ),
    )
    for status in ("active", "candidate"):
        op.create_index(
            f"uq_source_rules_{status}",
            "source_rules",
            ["source_id"],
            unique=True,
            postgresql_where=text(f"status = '{status}'"),
        )


def downgrade() -> None:
    op.drop_table("source_rules")
