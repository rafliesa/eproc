from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo import replay
from app.models import Tender, TenderCheck, TenderObservation, TenderVersion


def test_replay_preserves_identity_and_versions(database):
    with Session(database) as session, session.begin():
        replay(session, datetime(2026, 12, 17, 4, tzinfo=UTC))
        assert len(session.scalars(select(Tender)).all()) == 18
        assert len(session.scalars(select(TenderCheck)).all()) == 6
        versions = session.scalars(
            select(TenderVersion)
            .where(TenderVersion.payload["code"].astext == "DEMO-UB-01")
            .order_by(TenderVersion.observed_at)
        ).all()
        assert len(versions) == 2
        first, latest = versions
        assert first.tender_id == latest.tender_id
        assert first.payload["registration_end"] != latest.payload["registration_end"]
        assert latest.payload["hps"] == 285_000_000
        assert latest.payload["official_url"] == "https://silapetro.ub.ac.id/"
        assert (
            len(
                session.scalars(
                    select(TenderObservation).where(
                        TenderObservation.tender_id == first.tender_id
                    )
                ).all()
            )
            == 3
        )
