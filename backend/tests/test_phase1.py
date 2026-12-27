from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.main import app
from app.models import Reservation, TicketSection, User
from app.seed import seed

@pytest.fixture(autouse=True)
def seeded():
    seed()

def test_inventory_is_50000():
    rows = TestClient(app).get("/concerts/1/sections").json()
    assert len(rows) == 24
    assert sum(r["total"] for r in rows) == 50_000

def test_database_rejects_oversell():
    with pytest.raises(IntegrityError), Session.begin() as s:
        s.execute(update(TicketSection).values(available=TicketSection.available - 1))

def test_one_active_reservation_per_user():
    with Session() as s:  # never committed
        u = User(email="t@example.com", password_hash="x")
        s.add(u); s.flush()
        row = dict(user_id=u.id, concert_id=1, quantity=10, expires_at=datetime.now(timezone.utc))
        s.add(Reservation(**row)); s.flush()
        s.add(Reservation(**row))
        with pytest.raises(IntegrityError):
            s.flush()
