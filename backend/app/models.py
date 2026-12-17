from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("url_key", name="uq_sources_url_key"),)

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    source_number: Mapped[int | None]
    url: Mapped[str] = mapped_column(Text)
    url_key: Mapped[str] = mapped_column(String(64))


class SourceSchedule(Base):
    __tablename__ = "source_schedules"
    __table_args__ = (
        CheckConstraint(
            "started_at IS NULL OR due_at IS NOT NULL",
            name="ck_source_schedule_started",
        ),
        Index(
            "ix_source_schedules_due",
            "due_at",
            postgresql_where=text("due_at IS NOT NULL"),
        ),
        Index(
            "ix_source_schedules_next",
            "next_at",
            postgresql_where=text("due_at IS NULL"),
        ),
    )

    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    next_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppAccount(Base):
    __tablename__ = "app_account"
    __table_args__ = (CheckConstraint("id = 1", name="ck_app_account_single"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    password_hash: Mapped[str] = mapped_column(Text)


class AppSession(Base):
    __tablename__ = "app_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PortalSession(Base):
    __tablename__ = "portal_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('connected', 'expired', 'verification_required')",
            name="ck_portal_sessions_status",
        ),
        CheckConstraint(
            "(status = 'connected') = (secret IS NOT NULL)",
            name="ck_portal_sessions_secret",
        ),
    )

    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    secret: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24))
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Tender(Base):
    __tablename__ = "tenders"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "is_sample", "identity_key", name="uq_tenders_identity"
        ),
        Index("ix_tenders_url_key", "source_id", "is_sample", "url_key"),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    is_sample: Mapped[bool]
    identity_key: Mapped[str] = mapped_column(String(64))
    url_key: Mapped[str] = mapped_column(String(64))


class TenderCheck(Base):
    __tablename__ = "tender_checks"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "is_sample", "checked_at", name="uq_tender_checks_time"
        ),
        CheckConstraint(
            "status IN ('complete', 'partial', 'failed', 'access_required')",
            name="ck_tender_checks_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    is_sample: Mapped[bool]
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(Text)
    pages: Mapped[int] = mapped_column(server_default="0")
    locked_count: Mapped[int] = mapped_column(server_default="0")
    list_url: Mapped[str | None] = mapped_column(Text)
    resume_url: Mapped[str | None] = mapped_column(Text)


class TenderVersion(Base):
    __tablename__ = "tender_versions"
    __table_args__ = (Index("ix_tender_versions_time", "tender_id", "observed_at"),)

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    tender_id: Mapped[str] = mapped_column(ForeignKey("tenders.id", ondelete="CASCADE"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fingerprint: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)


class TenderObservation(Base):
    __tablename__ = "tender_observations"
    __table_args__ = (Index("ix_tender_observations_check", "check_id"),)

    tender_id: Mapped[str] = mapped_column(
        ForeignKey("tenders.id", ondelete="CASCADE"), primary_key=True
    )
    check_id: Mapped[str] = mapped_column(
        ForeignKey("tender_checks.id", ondelete="CASCADE"), primary_key=True
    )
