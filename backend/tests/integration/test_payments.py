from datetime import timedelta
from app import booking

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
