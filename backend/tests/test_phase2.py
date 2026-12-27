import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select, update
from app import booking
from app.db import Session
from app.models import Concert, Payment, Reservation, ReservationItem, TicketSection, User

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

def counts(section_id):
    with Session() as s:
        x = s.get(TicketSection, section_id)
        return x.available, x.held, x.sold

def attempt(user, section, quantity):
    try:
        return booking.hold(user, section, quantity)
    except HTTPException:
        return None

def test_100_users_cannot_oversell(world):
    section, users = world
    with ThreadPoolExecutor(30) as pool:
        won = list(pool.map(lambda u: attempt(u, section, 5), users))
    assert sum(r is not None for r in won) == 2
    assert counts(section) == (0, 10, 0)

def test_same_user_gets_one_hold(world):
    section, users = world
    with ThreadPoolExecutor(10) as pool:
        won = list(pool.map(lambda _: attempt(users[0], section, 1), range(10)))
    assert sum(r is not None for r in won) == 1
    assert counts(section) == (9, 1, 0)

def test_expired_hold_cannot_be_paid(world):
    section, users = world
    r = booking.hold(users[0], section, 3)
    with Session.begin() as s:
        s.execute(update(Reservation).where(Reservation.id == r)
                  .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    with pytest.raises(HTTPException):
        booking.pay(users[0], r, "key-12345", "success")
    booking.expire(); booking.expire()
    assert counts(section) == (10, 0, 0)

def test_failed_payment_releases(world):
    section, users = world
    r = booking.hold(users[0], section, 2)
    booking.pay(users[0], r, "key-12345", "fail")
    assert counts(section) == (10, 0, 0)

def test_timeout_then_reconcile_and_repeat(world):
    section, users = world
    r = booking.hold(users[0], section, 2)
    assert booking.pay(users[0], r, "key-12345", "timeout")["booking"] == "CONFIRMING"
    booking.reconcile(timedelta(0))
    assert booking.pay(users[0], r, "key-12345", "success")["booking"] == "CONFIRMED"
    assert counts(section) == (8, 0, 2)
