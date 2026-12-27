"""Shared fixtures. All tests run against a real PostgreSQL database."""
import uuid
from datetime import datetime, timezone
import pytest
from sqlalchemy import delete, select
from app.db import Session
from app.models import Concert, Payment, Reservation, ReservationItem, TicketSection, User
from app.seed import seed

@pytest.fixture
def seeded():
    seed()

@pytest.fixture
def world():
    """A private concert with 10 tickets and 100 users, removed afterwards."""
    tag = uuid.uuid4().hex
    with Session.begin() as s:
        c = Concert(name=tag, venue="test", starts_at=datetime.now(timezone.utc))
        users = [User(email=f"{i}-{tag}@test", password_hash="x") for i in range(100)]
        s.add_all([c, *users]); s.flush()
        sec = TicketSection(concert_id=c.id, code="t", name="t", price_inr=100, total=10, available=10)
        s.add(sec)
    ids = [u.id for u in users]
    yield sec.id, ids
    with Session.begin() as s:
        res = select(Reservation.id).where(Reservation.concert_id == c.id)
        for model in (Payment, ReservationItem):
            s.execute(delete(model).where(model.reservation_id.in_(res)))
        for model in (Reservation, TicketSection):
            s.execute(delete(model).where(model.concert_id == c.id))
        s.execute(delete(Concert).where(Concert.id == c.id))
        s.execute(delete(User).where(User.id.in_(ids)))

@pytest.fixture
def counts():
    """Return a function giving (available, held, sold) for a section."""
    def read(section_id):
        with Session() as s:
            x = s.get(TicketSection, section_id)
            return x.available, x.held, x.sold
    return read
