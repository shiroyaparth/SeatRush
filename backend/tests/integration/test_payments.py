from datetime import timedelta
from app import booking
import pytest
from app import auth, booking, gateway
from app.db import Session
from app.models import Reservation

def test_failed_payment_returns_tickets_to_available(world, counts):
    section, users = world
    r = booking.hold(users[0], section, 2)
    booking.pay(users[0], r, "key-12345", "fail")
    assert counts(section) == (10, 0, 0)


def test_timed_out_payment_is_reconciled_and_repeat_does_not_charge_again(world, counts):
    section, users = world
    r = booking.hold(users[0], section, 2)
    assert booking.pay(users[0], r, "key-12345", "timeout")["booking"] == "CONFIRMING"
    booking.reconcile(timedelta(0))
    assert booking.pay(users[0], r, "key-12345", "success")["booking"] == "CONFIRMED"
    assert counts(section) == (8, 0, 2)

def hold_two(world):
    section, users = world
    return users[0], booking.hold(users[0], section, 2)

def booking_status(reservation_id):
    with Session() as s:
        return s.get(Reservation, reservation_id).status

def test_charge_arriving_after_reconciliation_is_refused(world, counts, monkeypatch):
    user, r = hold_two(world)
    real_charge = gateway.charge

    def slow_charge(*args):
        booking.reconcile(timedelta(0))  # runs while the charge is still on its way
        return real_charge(*args)

    monkeypatch.setattr(gateway, "charge", slow_charge)
    assert booking.pay(user, r, "key-12345", "success")["booking"] == "FAILED"
    assert gateway.lookup(f"{r}:key-12345") == "CANCELLED"
    assert counts(world[0]) == (10, 0, 0)

def test_timeout_without_a_charge_releases_the_tickets(world, counts):
    user, r = hold_two(world)
    booking.pay(user, r, "key-12345", "timeout_lost")
    booking.reconcile(timedelta(0))
    assert booking_status(r) == "FAILED"
    assert counts(world[0]) == (10, 0, 0)

def test_unreachable_gateway_keeps_the_tickets_locked(world, counts, monkeypatch):
    user, r = hold_two(world)
    booking.pay(user, r, "key-12345", "timeout")

    def unreachable(reference):
        raise ConnectionError

    monkeypatch.setattr(gateway, "cancel", unreachable)
    booking.reconcile(timedelta(0))
    assert booking_status(r) == "CONFIRMING"
    assert counts(world[0]) == (8, 2, 0)

def test_charge_is_recovered_after_a_crash_before_saving(world, counts, monkeypatch):
    user, r = hold_two(world)

    def crash(*args):
        raise RuntimeError("process died")

    with monkeypatch.context() as patch:
        patch.setattr(booking, "settle", crash)
        with pytest.raises(RuntimeError):
            booking.pay(user, r, "key-12345", "success")
    booking.reconcile(timedelta(0))
    assert booking_status(r) == "CONFIRMED"
    assert counts(world[0]) == (8, 0, 2)

def test_unresolved_payment_returns_202(client, world):
    user, r = hold_two(world)
    headers = {"Authorization": f"Bearer {auth.make_token(user)}", "Idempotency-Key": "key-12345"}
    response = client.post(f"/reservations/{r}/pay", json={"outcome": "timeout"}, headers=headers)
    assert response.status_code == 202