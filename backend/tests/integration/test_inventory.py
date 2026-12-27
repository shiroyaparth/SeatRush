import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.main import app
from app.models import TicketSection
from app.models import Concert, TicketSection
from sqlalchemy import select, update

pytestmark = pytest.mark.usefixtures("seeded")

def test_seeded_concert_has_24_sections_totalling_50000_tickets():
    with Session() as s:
        concert = s.scalar(
            select(Concert).where(Concert.name == "SeatRush Live")
        )
        assert concert is not None
        concert_id = concert.id

    rows = TestClient(app).get(
        f"/concerts/{concert_id}/sections"
    ).json()

    assert len(rows) == 24
    assert sum(r["total"] for r in rows) == 50_000


def test_database_rejects_counts_that_do_not_add_up_to_capacity():
    with pytest.raises(IntegrityError), Session.begin() as s:
        s.execute(update(TicketSection).values(available=TicketSection.available - 1))
