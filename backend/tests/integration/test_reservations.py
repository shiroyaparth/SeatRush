from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.models import Concert, Reservation, User

pytestmark = pytest.mark.usefixtures("seeded")

def test_database_rejects_second_active_reservation_for_same_user():
    with Session() as s:
        concert = s.scalar(
            select(Concert).where(Concert.name == "SeatRush Live")
        )
        assert concert is not None

        u = User(email="t@example.com", password_hash="x")
        s.add(u)
        s.flush()

        row = dict(
            user_id=u.id,
            concert_id=concert.id,
            quantity=10,
            expires_at=datetime.now(timezone.utc),
        )

        s.add(Reservation(**row))
        s.flush()

        s.add(Reservation(**row))

        with pytest.raises(IntegrityError):
            s.flush()
