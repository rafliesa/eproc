"""Add the internal user's password and browser sessions."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    String,
    Text,
)

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_account",
        Column("id", Integer(), primary_key=True, autoincrement=False),
        Column("password_hash", Text(), nullable=False),
        CheckConstraint("id = 1", name="ck_app_account_single"),
    )
    op.create_table(
        "app_sessions",
        Column("token_hash", String(64), primary_key=True),
        Column("expires_at", DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("app_sessions")
    op.drop_table("app_account")
