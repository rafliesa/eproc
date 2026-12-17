"""Create tender packages, checks and versions."""

from alembic import op
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenders",
        Column("id", Uuid(), primary_key=True),
        Column(
            "source_id",
            Uuid(),
            ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("is_sample", Boolean(), nullable=False),
        Column("identity_key", String(64), nullable=False),
        Column("url_key", String(64), nullable=False),
        UniqueConstraint(
            "source_id", "is_sample", "identity_key", name="uq_tenders_identity"
        ),
    )
    op.create_index(
        "ix_tenders_url_key", "tenders", ["source_id", "is_sample", "url_key"]
    )
    op.create_table(
        "tender_checks",
        Column("id", Uuid(), primary_key=True),
        Column(
            "source_id",
            Uuid(),
            ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("is_sample", Boolean(), nullable=False),
        Column("checked_at", DateTime(timezone=True), nullable=False),
        Column("status", String(16), nullable=False),
        Column("reason", Text()),
        UniqueConstraint(
            "source_id", "is_sample", "checked_at", name="uq_tender_checks_time"
        ),
        CheckConstraint(
            "status IN ('complete', 'partial', 'failed', 'access_required')",
            name="ck_tender_checks_status",
        ),
    )
    op.create_table(
        "tender_versions",
        Column("id", Uuid(), primary_key=True),
        Column(
            "tender_id",
            Uuid(),
            ForeignKey("tenders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("observed_at", DateTime(timezone=True), nullable=False),
        Column("fingerprint", String(64), nullable=False),
        Column("payload", JSONB(), nullable=False),
    )
    op.create_index(
        "ix_tender_versions_time", "tender_versions", ["tender_id", "observed_at"]
    )
    op.create_table(
        "tender_observations",
        Column(
            "tender_id",
            Uuid(),
            ForeignKey("tenders.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        Column(
            "check_id",
            Uuid(),
            ForeignKey("tender_checks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_tender_observations_check", "tender_observations", ["check_id"])


def downgrade() -> None:
    op.drop_table("tender_observations")
    op.drop_table("tender_versions")
    op.drop_table("tender_checks")
    op.drop_table("tenders")
