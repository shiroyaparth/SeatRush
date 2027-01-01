from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import update
from app import booking
from app.db import Session
from app.models import Reservation

def test_expired_hold_cannot_be_paid_and_is_released_once(world, counts):
    section, users = world
    r = booking.hold(users[0], section, 3)
    with Session.begin() as s:
        s.execute(update(Reservation).where(Reservation.id == r)
                  .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    with pytest.raises(HTTPException):
        booking.pay(users[0], r, "key-12345", "success")
    booking.expire(); booking.expire()
    assert counts(section) == (10, 0, 0)

def test_one_expire_call_drains_a_backlog_larger_than_a_batch(world, counts, monkeypatch):
    section, users = world
    for user in users[:5]:
        booking.hold(user, section, 2)
    with Session.begin() as s:
        s.execute(update(Reservation)
                  .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    monkeypatch.setattr(booking, "BATCH", 2)
    assert booking.expire() == 5
    assert counts(section) == (10, 0, 0)

def make_overdue(reservation_id):
    with Session.begin() as s:
        s.execute(update(Reservation).where(Reservation.id == reservation_id)
                  .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))

def test_hold_with_tickets_available_does_not_run_expiry(world, monkeypatch):
    section, users = world

    def unexpected():
        raise AssertionError("expiry ran during an ordinary hold")

    monkeypatch.setattr(booking, "expire", unexpected)
    assert booking.hold(users[0], section, 2)

def test_overdue_tickets_can_be_bought_before_the_worker_runs(world, counts):
    section, users = world
    make_overdue(booking.hold(users[0], section, 10))
    assert booking.hold(users[1], section, 10)
    assert counts(section) == (0, 10, 0)

def test_own_overdue_hold_does_not_block_a_new_one(world, counts):
    section, users = world
    make_overdue(booking.hold(users[0], section, 2))
    assert booking.hold(users[0], section, 3)
    assert counts(section) == (7, 3, 0)