"""Add encrypted vendor portal sessions and count locked packages per check."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "portal_sessions",
        Column(
            "source_id",
            Uuid(),
            ForeignKey("sources.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        Column("id", Uuid(), nullable=False),
        Column("secret", Text()),
        Column("status", String(24), nullable=False),
        Column("connected_at", DateTime(timezone=True), nullable=False),
        Column("expires_at", DateTime(timezone=True), nullable=False),
        CheckConstraint(
            "status IN ('connected', 'expired', 'verification_required')",
            name="ck_portal_sessions_status",
        ),
        CheckConstraint(
            "(status = 'connected') = (secret IS NOT NULL)",
            name="ck_portal_sessions_secret",
        ),
    )
    op.add_column(
        "tender_checks",
        Column("locked_count", Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("tender_checks", "locked_count")
    op.drop_table("portal_sessions")
