from datetime import timedelta

from sqlalchemy import update

from app import booking, gateway
from app.db import Session
from app.models import TicketSection
from loadtest.check import find_problems

def book(world, user_index, outcome):
    section, users = world
    reservation = booking.hold(users[user_index], section, 2)
    booking.pay(users[user_index], reservation, "key-12345", outcome)
    return reservation

def test_normal_bookings_have_no_problems(world):
    book(world, 0, "success")
    book(world, 1, "fail")
    book(world, 2, "timeout")  # unresolved is allowed
    assert find_problems() == []

def test_tickets_sold_without_a_booking_are_reported(world):
    section, _ = world
    with Session.begin() as s:
        s.execute(update(TicketSection).where(TicketSection.id == section)
                  .values(available=TicketSection.available - 1, sold=TicketSection.sold + 1))
    assert any("sold" in problem for problem in find_problems())

def test_charge_without_tickets_is_reported(world):
    reservation = book(world, 0, "timeout_lost")
    booking.reconcile(timedelta(0))  # releases the tickets
    with Session.begin() as s:
        s.execute(update(gateway.Charge)
                  .where(gateway.Charge.reference == f"{reservation}:key-12345")
                  .values(status="SUCCEEDED"))
    assert any("charged" in problem for problem in find_problems())