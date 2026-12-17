"""Create sources."""

from alembic import op
from sqlalchemy import Column, Integer, String, Text, UniqueConstraint, Uuid

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        Column("id", Uuid(), primary_key=True),
        Column("source_number", Integer(), nullable=True),
        Column("url", Text(), nullable=False),
        Column("url_key", String(64), nullable=False),
        UniqueConstraint("url_key", name="uq_sources_url_key"),
    )


def downgrade() -> None:
    op.drop_table("sources")
