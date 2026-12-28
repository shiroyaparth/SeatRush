from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.models import Concert, Reservation, User
from app import auth
from datetime import datetime, timedelta, timezone
from app import auth, booking
from sqlalchemy import update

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

def bearer(user_id):
    return {"Authorization": f"Bearer {auth.make_token(user_id)}"}

def reserve(client, user_id, section_id):
    body = {"section_id": section_id, "quantity": 1}
    return client.post("/reservations", json=body, headers=bearer(user_id))

def test_holding_a_missing_section_returns_404(client, world):
    _, users = world
    assert reserve(client, users[0], 999_999).status_code == 404

def test_token_for_a_user_that_does_not_exist_returns_401(client, world):
    section, _ = world
    assert reserve(client, 999_999, section).status_code == 401

def test_ids_too_large_for_the_database_return_422(client, world):
    section, users = world
    headers = {**bearer(users[0]), "Idempotency-Key": "key-12345"}
    assert reserve(client, users[0], 2**40).status_code == 422
    assert client.post(f"/reservations/{2**40}/pay", json={}, headers=headers).status_code == 422
    assert client.get(f"/concerts/{2**40}/sections").status_code == 422

def test_owner_can_read_booking_and_payment_status(client, world):
    section, users = world
    r = booking.hold(users[0], section, 2)
    url, headers = f"/reservations/{r}", bearer(users[0])
    body = client.get(url, headers=headers).json()
    assert (body["status"], body["payment"]) == ("HELD", None)
    assert body["items"] == [{"section_id": section, "quantity": 2}]
    booking.pay(users[0], r, "key-12345", "success")
    body = client.get(url, headers=headers).json()
    assert (body["status"], body["payment"]) == ("CONFIRMED", "SUCCEEDED")

def test_another_user_cannot_see_or_pay_a_booking(client, world):
    section, users = world
    r = booking.hold(users[0], section, 1)
    intruder = {**bearer(users[1]), "Idempotency-Key": "key-12345"}
    assert client.get(f"/reservations/{r}", headers=intruder).status_code == 404
    assert client.post(f"/reservations/{r}/pay", json={}, headers=intruder).status_code == 404
    assert client.get("/reservations", headers=intruder).json() == []
    assert client.get(f"/reservations/{r}").status_code == 401

def test_overdue_hold_reads_as_expired_without_changing_inventory(client, world, counts):
    section, users = world
    r = booking.hold(users[0], section, 2)
    with Session.begin() as s:
        s.execute(update(Reservation).where(Reservation.id == r)
                  .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    assert client.get(f"/reservations/{r}", headers=bearer(users[0])).json()["status"] == "EXPIRED"
    assert counts(section) == (8, 2, 0)