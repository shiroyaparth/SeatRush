from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from app import booking, gateway

def test_charge_and_cancel_racing_always_agree_on_the_result():
    with ThreadPoolExecutor(2) as pool:
        for i in range(30):
            charged = pool.submit(gateway.charge, f"r{i}", 100)
            cancelled = pool.submit(gateway.cancel, f"r{i}")
            assert charged.result() == cancelled.result() == gateway.lookup(f"r{i}")

def test_two_workers_reconciling_at_once_sell_the_tickets_once(world, counts):
    section, users = world
    r = booking.hold(users[0], section, 2)
    booking.pay(users[0], r, "key-12345", "timeout")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(booking.reconcile, [timedelta(0)] * 2))
    assert counts(section) == (8, 0, 2)