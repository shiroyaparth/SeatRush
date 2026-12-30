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